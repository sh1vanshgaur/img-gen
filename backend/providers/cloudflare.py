import asyncio
from base64 import b64decode
from io import BytesIO
from math import ceil
from time import perf_counter

import httpx
from PIL import Image

from ..config import CONFIG, ModelSpec
from . import ImageResult


class ProviderError(Exception):
    def __init__(self, message: str, status: int = 502, *, quota: bool = False):
        super().__init__(message)
        self.status = status
        self.quota = quota


def estimate_neurons(model: ModelSpec, size: tuple[int, int], steps: int) -> float:
    width, height = model.native_size or size
    if model.first_megapixel:
        additional = ceil(max(0, width * height / 1024**2 - 1))
        return model.first_megapixel + additional * model.additional_megapixel
    tiles = ceil(width / 512) * ceil(height / 512)
    return tiles * model.per_tile + steps * model.per_step


def decode_image(response: httpx.Response, size: tuple[int, int], crop: bool) -> tuple[bytes, str]:
    if response.headers.get("content-type", "").startswith("image/"):
        raw = response.content
    else:
        raw = b64decode(response.json()["result"]["image"], validate=True)
    with Image.open(BytesIO(raw), formats=["JPEG", "PNG", "WEBP"]) as image:
        mime = Image.MIME[image.format]
        if not crop or image.width * size[1] == image.height * size[0]:
            image.verify()
            return raw, mime
        width = min(image.width, round(image.height * size[0] / size[1]))
        height = min(image.height, round(image.width * size[1] / size[0]))
        left, top = (image.width - width) // 2, (image.height - height) // 2
        output = BytesIO()
        image.crop((left, top, left + width, top + height)).save(output, format=image.format)
        return output.getvalue(), mime


class CloudflareProvider:
    def __init__(self, account: str, token: str, spec: ModelSpec, transport: httpx.AsyncBaseTransport | None = None):
        self.url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{spec.model}"
        self.token = token
        self.spec = spec
        self.transport = transport

    async def generate(self, prompt: str, size: tuple[int, int], seed: int, steps: int) -> ImageResult:
        started = perf_counter()
        # https://developers.cloudflare.com/workers-ai/models/flux-1-schnell/
        fields = {"prompt": prompt, "seed": seed}
        if self.spec.request_format == "multipart":
            # FLUX.2 klein is fixed at four steps.
            # https://developers.cloudflare.com/changelog/post/2026-01-15-flux-2-klein-4b-workers-ai/
            # https://developers.cloudflare.com/changelog/post/2026-01-28-flux-2-klein-9b-workers-ai/
            width, height = size
            fields.update(width=width, height=height)
            body = {"files": {name: (None, str(value)) for name, value in fields.items()}}
        else:
            body = {"json": {**fields, "steps": steps}}
        try:
            async with asyncio.timeout(60):
                async with httpx.AsyncClient(timeout=22, transport=self.transport) as client:
                    response = await self._request(client, body)
                image, mime = decode_image(response, size, crop=self.spec.native_size is not None)
        except (TimeoutError, httpx.TimeoutException):
            raise ProviderError("The model took too long. Try again or choose another model.", 504) from None
        except (httpx.RequestError, ValueError, OSError, KeyError, TypeError):
            raise ProviderError("The model did not return a usable image. Try again or choose another model.") from None
        neurons = estimate_neurons(self.spec, size, steps)
        return ImageResult(
            image, round((perf_counter() - started) * 1000), self.spec.model,
            neurons * CONFIG.cloudflare.usd_per_neuron, mime=mime, neurons=neurons,
        )

    async def _request(self, client: httpx.AsyncClient, body: dict) -> httpx.Response:
        for attempt in range(3):
            response = await client.post(self.url, headers={"Authorization": f"Bearer {self.token}"}, **body)
            if response.is_success:
                return response
            if response.status_code == 429:
                try:
                    payload = response.json()
                    errors = payload.get("errors", []) if isinstance(payload, dict) else []
                except ValueError:
                    errors = []
                # https://developers.cloudflare.com/workers-ai/platform/errors/
                if any(isinstance(error, dict) and error.get("code") == 3036 for error in (errors or [])):
                    raise ProviderError("The Cloudflare free allowance is used up today. Try again after 00:00 UTC.", 429, quota=True)
            elif response.status_code < 500:
                raise ProviderError("Cloudflare rejected this generation. Check the account and API token.")
            if attempt < 2:
                await asyncio.sleep(2**attempt)
        if response.status_code == 429:
            raise ProviderError("This model is busy. Try again or choose another model.", 429)
        raise ProviderError("Cloudflare is temporarily unavailable. Try again or choose another model.")
