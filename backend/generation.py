from base64 import b64encode
from secrets import randbelow
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StringConstraints

from .providers.mock import MockProvider

router = APIRouter(prefix="/api")
ASPECTS = {"1:1": (1024, 1024), "3:2": (1024, 683), "2:3": (683, 1024), "16:9": (1024, 576)}
MAX_SEED = 2**32 - 1


class GenerateRequest(BaseModel):
    prompt: Annotated[str, StringConstraints(min_length=1, max_length=500, strip_whitespace=True)]
    aspect: Literal["1:1", "3:2", "2:3", "16:9"] = "1:1"
    model: Literal["mock"] = "mock"
    seed: Annotated[int, Field(ge=0, le=MAX_SEED)] | None = None
    steps: Annotated[int, Field(ge=1, le=8)] | None = None
    enhance: bool = True


class Generation(BaseModel):
    image_url: str
    prompt: str
    prompt_used: str
    aspect: str
    model: str
    seed: int
    steps: int
    latency_ms: int
    est_cost_usd: float


@router.get("/models")
async def models():
    return [{"id": "mock", "label": "Mock", "default_steps": 8, "max_steps": 8, "free_runs_left": None}]


@router.post("/generate")
async def generate(data: GenerateRequest) -> Generation:
    seed = data.seed if data.seed is not None else randbelow(MAX_SEED + 1)
    steps = data.steps or 8
    try:
        result = await MockProvider().generate(data.prompt, ASPECTS[data.aspect], seed, steps)
    except Exception:
        raise HTTPException(502, "Generation failed. Try again.") from None
    if not result.output:
        raise HTTPException(502, "Generation failed. Try again.")
    return Generation(
        image_url=f"data:{result.mime};base64,{b64encode(result.output).decode()}",
        prompt=data.prompt, prompt_used=data.prompt, aspect=data.aspect, model=data.model,
        seed=seed, steps=steps, latency_ms=result.latency_ms, est_cost_usd=result.est_cost_usd,
    )
