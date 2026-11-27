import asyncio
from hashlib import sha256
from io import BytesIO
from random import Random
from time import perf_counter

from PIL import Image, ImageDraw

from . import ImageResult


class MockProvider:
    async def generate(self, prompt: str, size: tuple[int, int], seed: int, steps: int) -> ImageResult:
        started = perf_counter()
        await asyncio.sleep(.45)
        width, height = size
        rng = Random(sha256(f"{prompt}:{seed}".encode()).digest())
        image = Image.new("RGB", size, "#e7e7e4")
        draw = ImageDraw.Draw(image)
        for index in range(22):
            x, y = rng.randrange(width), rng.randrange(height)
            radius = rng.randint(min(size) // 30, min(size) // 5)
            gray = rng.randrange(72, 195)
            draw.rectangle((x-radius, y-radius, x+radius, y+radius), fill=(gray, gray, gray))
        draw.text((24, height - 36), "MOCK IMAGE", fill="#111111", stroke_width=1, stroke_fill="#fafaf9")
        output = BytesIO()
        image.save(output, "PNG")
        return ImageResult(output.getvalue(), round((perf_counter() - started) * 1000), "mock", 0)


class NoOpEnhancer:
    async def enhance(self, prompt: str) -> str:
        return prompt
