from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ImageResult:
    output: bytes | str | None
    latency_ms: int
    model: str
    est_cost_usd: float
    error: str | None = None
    mime: str = "image/png"


@dataclass(frozen=True)
class CaptionResult:
    output: str | None
    latency_ms: int
    model: str
    est_cost_usd: float
    error: str | None = None


class CaptionProvider(Protocol):
    id: str

    async def caption(self, image: bytes, mime: str, style: str) -> CaptionResult: ...


class ImageProvider(Protocol):
    id: str

    async def generate(self, prompt: str, size: str, seed: int | None) -> ImageResult: ...
