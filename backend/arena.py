import asyncio
import base64
import secrets
from pathlib import Path
from time import perf_counter
from typing import Awaitable, Literal
from uuid import uuid4

import yaml
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from typing_extensions import Annotated

from .providers import CaptionResult, ImageResult
from .providers.mock import MockProvider

router = APIRouter(prefix="/api")
contestants = yaml.safe_load(Path(__file__).with_name("providers.yaml").read_text())["contestants"]
adapters = {"mock": MockProvider}
bakers = {
    entry["id"]: adapters[entry["adapter"]](entry["id"], entry["model"])
    for entry in contestants
}


class GenerateRequest(BaseModel):
    prompt: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    size: Literal["1024x1024", "1024x768", "768x1024"] = "1024x1024"
    providers: list[str] = Field(min_length=2, max_length=3)
    seed: int | None = None


class Result(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex)
    baker: str
    contestant_id: str
    model: str
    output: str | None
    latency_ms: int
    est_cost_usd: float
    error: str | None


class Round(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex)
    mode: Literal["generate", "caption"]
    input_text: str | None
    results: list[Result]


def select_bakers(ids: list[str], mode: str) -> list[dict]:
    eligible = {entry["id"]: entry for entry in contestants if mode in entry["modes"]}
    if not 2 <= len(ids) <= 3 or len(set(ids)) != len(ids) or not set(ids) <= eligible.keys():
        raise HTTPException(422, "Pick two or three different bakers available in this mode.")
    selected = [eligible[id] for id in ids]
    secrets.SystemRandom().shuffle(selected)
    return selected


async def collect(entry: dict, label: str, task: Awaitable[ImageResult | CaptionResult]) -> Result:
    started = perf_counter()
    try:
        result = await asyncio.wait_for(task, timeout=60)
        output = result.output
        if isinstance(result, ImageResult) and isinstance(output, bytes):
            output = f"data:{result.mime};base64,{base64.b64encode(output).decode()}"
        return Result(
            baker=label, contestant_id=entry["id"], model=result.model, output=output,
            latency_ms=result.latency_ms, est_cost_usd=result.est_cost_usd, error=result.error,
        )
    except Exception:
        return Result(
            baker=label, contestant_id=entry["id"], model=entry["model"], output=None,
            latency_ms=round((perf_counter() - started) * 1000), est_cost_usd=0,
            error="This baker burnt the cake. Try another round.",
        )


@router.get("/providers")
async def providers():
    return contestants


@router.post("/rounds/generate")
async def generate(data: GenerateRequest) -> Round:
    selected = select_bakers(data.providers, "generate")
    results = await asyncio.gather(*(
        collect(entry, f"Baker {letter}", bakers[entry["id"]].generate(data.prompt, data.size, data.seed))
        for letter, entry in zip("ABC", selected)
    ))
    return Round(mode="generate", input_text=data.prompt, results=results)
