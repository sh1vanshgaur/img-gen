from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ImageResult:
    output: bytes | None
    latency_ms: int
    model: str
    est_cost_usd: float
    error: str | None = None
    mime: str = "image/png"
    neurons: float = 0


class ProviderError(Exception):
    def __init__(self, message: str, status: int = 502, *, quota: bool = False):
        super().__init__(message)
        self.status = status
        self.quota = quota


class ImageProvider(Protocol):
    async def generate(self, prompt: str, size: tuple[int, int], seed: int, steps: int) -> ImageResult: ...


class PromptEnhancer(Protocol):
    async def enhance(self, prompt: str) -> str: ...
