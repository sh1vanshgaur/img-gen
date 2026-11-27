import asyncio
from hashlib import sha256
from io import BytesIO
from random import Random, uniform
from time import perf_counter

from PIL import Image, ImageDraw

from . import ImageResult


class MockProvider:
    def __init__(self, id: str, model: str):
        self.id = id
        self.model = model

    async def generate(self, prompt: str, size: str, seed: int | None) -> ImageResult:
        started = perf_counter()
        await asyncio.sleep(uniform(0.55, 1.4))
        width, height = (int(dimension) for dimension in size.split("x"))
        width, height = width // 2, height // 2
        rng = Random(sha256(f"{self.id}:{prompt}:{seed}".encode()).digest())
        hue = rng.randrange(360)
        image = Image.new("RGB", (width, height), f"hsl({hue}, 62%, 88%)")
        draw = ImageDraw.Draw(image)
        side = min(width, height)
        for index in range(22):
            x, y = rng.randrange(width), rng.randrange(height)
            radius = rng.randint(side // 25, side // 5)
            color = f"hsl({(hue + index * 14) % 360}, 55%, {rng.randint(38, 84)}%)"
            draw.rounded_rectangle((x-radius, y-radius, x+radius, y+radius), radius // 2, fill=color)
        draw.text((18, height - 32), "MOCK PREVIEW", fill="#281b16", stroke_width=1, stroke_fill="#fff8f0")
        output = BytesIO()
        image.save(output, "PNG")
        return ImageResult(output.getvalue(), round((perf_counter() - started) * 1000), self.model, 0)
