from datetime import datetime, timezone
from pathlib import Path
from secrets import randbelow
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import delete, select

from . import config
from .config import ASPECTS, DATA_DIR, MAX_SEED, Aspect
from .providers import ImageProvider, ImageResult, PromptEnhancer, ProviderError
from .providers.cloudflare import CloudflareProvider, estimate_neurons
from .providers.gemini import GeminiEnhancer
from .providers.hugging_face import HuggingFaceProvider, estimate_hf_cost
from .providers.mock import MockProvider, NoOpEnhancer
from .quota import Quota, estimate_runs
from .rate_limit import admit
from .storage import GenerationRow, make_storage, utc_now

router = APIRouter(prefix="/api")
sessions = make_storage(DATA_DIR)
EXTENSIONS = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}


class GenerateRequest(BaseModel):
    prompt: Annotated[str, StringConstraints(min_length=1, max_length=500, strip_whitespace=True)]
    aspect: Aspect = "1:1"
    model: Annotated[str, StringConstraints(max_length=32)]
    seed: Annotated[int, Field(ge=0, le=MAX_SEED)] | None = None
    steps: Annotated[int, Field(ge=1)] | None = None
    enhance: bool = True


class Generation(BaseModel):
    id: UUID
    image_url: str
    prompt: str
    prompt_used: str
    aspect: Aspect
    model: str
    seed: int | None
    steps: int
    enhance: bool
    latency_ms: int
    est_cost_usd: float
    created_at: datetime


def public_result(row: GenerationRow) -> Generation:
    spec = config.CONFIG.models.get(row.model)
    return Generation(
        id=UUID(row.id), image_url=f"/api/images/{row.id}", prompt=row.prompt,
        prompt_used=row.prompt_used, aspect=row.aspect, model=row.model, seed=None if spec and not spec.supports_seed else row.seed,
        steps=row.steps, enhance=row.enhance, latency_ms=row.latency_ms,
        est_cost_usd=row.est_cost_usd, created_at=row.created_at.replace(tzinfo=timezone.utc),
    )


def save_image(data: GenerateRequest, prompt_used: str, seed: int, steps: int, result: ImageResult) -> Generation:
    if not result.output:
        raise HTTPException(502, "Generation failed. Try again.")
    id = uuid4()
    filename = f"{id}.{EXTENSIONS[result.mime]}"
    image_dir = DATA_DIR / "images"
    image_dir.mkdir(exist_ok=True)
    file = image_dir / filename
    row = GenerationRow(
        id=str(id), image_name=filename, mime=result.mime, prompt=data.prompt, prompt_used=prompt_used,
        aspect=data.aspect, model=data.model, seed=seed, steps=steps, enhance=data.enhance,
        latency_ms=result.latency_ms, est_cost_usd=result.est_cost_usd, created_at=utc_now(),
    )
    try:
        file.write_bytes(result.output)
        with sessions.begin() as session:
            session.add(row)
    except Exception:
        file.unlink(missing_ok=True)
        raise
    return public_result(row)


def quota() -> Quota:
    return Quota(sessions, config.CONFIG.cloudflare.daily_neurons)


@router.get("/models")
async def models(aspect: Aspect = "1:1", steps: Annotated[int | None, Query(ge=1, le=1000)] = None):
    remaining = quota().remaining(utc_now().date())
    return [
        {
            "id": id, "label": spec.label, "default_steps": spec.default_steps, "min_steps": spec.min_steps,
            "max_steps": spec.max_steps, "supports_seed": spec.supports_seed, "is_default": id == config.DEFAULT_MODEL,
            "est_paid_cost_usd": (
                estimate_hf_cost(spec, ASPECTS[aspect]) if isinstance(spec, config.HuggingFaceModelSpec) else None
            ),
            "free_runs_left": estimate_runs(remaining, estimate_neurons(
                spec, ASPECTS[aspect], steps if steps is not None and spec.min_steps <= steps <= spec.max_steps
                else spec.default_steps,
            )),
        }
        for id, spec in config.available_models().items()
    ]


@router.post("/generate")
async def generate(data: GenerateRequest, request: Request) -> Generation:
    spec = config.available_models().get(data.model)
    if not spec:
        raise HTTPException(422, "Choose an available model.")
    seed = data.seed if data.seed is not None else randbelow(MAX_SEED + 1)
    steps = data.steps if data.steps is not None else spec.default_steps
    if not spec.min_steps <= steps <= spec.max_steps:
        if spec.min_steps == spec.max_steps:
            raise HTTPException(422, f"{spec.label} uses a fixed {spec.default_steps} steps.")
        raise HTTPException(422, f"{spec.label} accepts {spec.min_steps}–{spec.max_steps} steps.")

    is_mock = spec.request_format == "mock"
    provider: ImageProvider
    if isinstance(spec, config.HuggingFaceModelSpec):
        provider = HuggingFaceProvider(config.HF_TOKEN, spec)
    elif is_mock:
        provider = MockProvider()
    else:
        provider = CloudflareProvider(config.ACCOUNT_ID, config.API_TOKEN, spec)
    enhancer: PromptEnhancer = NoOpEnhancer()
    if not is_mock and data.enhance and config.GEMINI_KEY:
        enhancer = GeminiEnhancer(config.GEMINI_KEY, config.CONFIG.gemini.model)

    size = ASPECTS[data.aspect]
    now = utc_now().replace(tzinfo=timezone.utc)
    client = request.client.host if request.client else "unknown"
    retry_after = admit(sessions, client, int(now.timestamp()), config.GENERATIONS_PER_HOUR)
    if retry_after:
        raise HTTPException(
            429, "Too many generations from this connection. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )
    day = now.date()
    neurons = 0 if isinstance(spec, config.HuggingFaceModelSpec) else estimate_neurons(spec, size, steps)
    usage = quota()
    if neurons and not usage.reserve(day, neurons):
        raise HTTPException(429, "Today's free allowance cannot cover this model. Try a cheaper tier or wait until 00:00 UTC.")

    try:
        prompt_used = await enhancer.enhance(data.prompt)
        result = await provider.generate(prompt_used, size, seed, steps)
    except ProviderError as error:
        if neurons and error.quota:
            usage.mark_exhausted(day)
        elif neurons:
            usage.release(day, neurons)
        raise HTTPException(error.status, str(error)) from None
    except Exception:
        if neurons:
            usage.release(day, neurons)
        raise HTTPException(502, "Generation failed. Try again.") from None
    try:
        return save_image(data, prompt_used, seed, steps, result)
    except OSError:
        raise HTTPException(500, "The image could not be saved. Try again.") from None


@router.get("/images/{id}")
async def image(id: UUID):
    with sessions() as session:
        row = session.get(GenerationRow, str(id))
        if not row:
            raise HTTPException(404, "Image not found.")
        try:
            image_bytes = (DATA_DIR / "images" / row.image_name).read_bytes()
        except FileNotFoundError:
            raise HTTPException(404, "Image not found.") from None
        return Response(image_bytes, media_type=row.mime, headers={
            "Content-Disposition": f'inline; filename="{row.image_name}"',
            "Cache-Control": "no-store",
        })


@router.get("/history")
async def history(page: Annotated[int, Query(ge=1, le=10000)] = 1, limit: Annotated[int, Query(ge=1, le=36)] = 12):
    with sessions() as session:
        rows = session.scalars(select(GenerationRow).order_by(GenerationRow.created_at.desc(), GenerationRow.id.desc())
                               .offset((page - 1) * limit).limit(limit + 1)).all()
        return {"items": [public_result(row) for row in rows[:limit]], "has_more": len(rows) > limit}


@router.delete("/history/{id}", status_code=204)
async def delete_history(id: UUID) -> Response:
    moved: tuple[Path, Path] | None = None
    try:
        with sessions.begin() as session:
            name = session.scalar(
                delete(GenerationRow).where(GenerationRow.id == str(id)).returning(GenerationRow.image_name)
            )
            if name is None:
                raise HTTPException(404, "Image not found.")
            file = DATA_DIR / "images" / name
            tomb = file.with_suffix(".deleted")
            try:
                file.rename(tomb)
                moved = (file, tomb)
            except FileNotFoundError:
                pass
    except Exception:
        if moved:
            moved[1].rename(moved[0])
        raise
    if moved:
        moved[1].unlink(missing_ok=True)
    return Response(status_code=204)
