import asyncio
from base64 import b64decode
from io import BytesIO
from math import ceil
from time import perf_counter
from urllib.parse import urlsplit

import httpx
from PIL import Image

from ..config import HuggingFaceModelSpec
from . import ImageResult, ProviderError


def estimate_hf_cost(model: HuggingFaceModelSpec, size: tuple[int, int]) -> float:
    megapixels = size[0] * size[1] / 1_000_000
    billed_units = ceil(megapixels) if model.round_megapixels_up else megapixels
    return billed_units * model.usd_per_megapixel


def check_status(response: httpx.Response) -> None:
    status = response.status_code
    if response.is_success:
        return
    if status == 402:
        raise ProviderError("Hugging Face needs inference credits. Check your billing settings.", 402)
    if status in (401, 403):
        raise ProviderError("Hugging Face denied the request. Check that HF_TOKEN can make Inference Providers calls.")
    if status == 429:
        raise ProviderError("Hugging Face is rate limited. Try again later.", 429)
    if status == 422:
        raise ProviderError("The model could not generate this image. Try another prompt or size.", 422)
    raise ProviderError("Hugging Face could not complete the generation. Try again later.")


class HuggingFaceProvider:
    def __init__(self, token: str, spec: HuggingFaceModelSpec, transport: httpx.AsyncBaseTransport | None = None):
        # https://github.com/huggingface/huggingface_hub/blob/main/src/huggingface_hub/inference/_providers/fal_ai.py
        self.url = f"https://router.huggingface.co/fal-ai/{spec.fal_route}"
        self.token = token
        self.spec = spec
        self.transport = transport

    async def generate(self, prompt: str, size: tuple[int, int], seed: int, steps: int) -> ImageResult:
        started = perf_counter()
        body = {
            "prompt": prompt,
            "image_size": {"width": size[0], "height": size[1]},
            "seed": seed,
            "num_inference_steps": steps,
            "num_images": 1,
            "sync_mode": True,
        }
        try:
            async with asyncio.timeout(60):
                async with httpx.AsyncClient(transport=self.transport, timeout=60) as client:
                    # A failed or timed-out paid POST may already have been billed.
                    response = await client.post(self.url, headers={"Authorization": f"Bearer {self.token}"}, json=body)
                    check_status(response)
                    output = await self._image(client, response)
                with Image.open(BytesIO(output), formats=["PNG", "JPEG", "WEBP"]) as image:
                    mime = Image.MIME[image.format]
                    output_size = image.size
                    image.verify()
        except (TimeoutError, httpx.TimeoutException):
            raise ProviderError("Hugging Face took too long. Check your usage before retrying.", 504) from None
        except (httpx.HTTPError, ValueError, KeyError, IndexError, OSError, TypeError, Image.DecompressionBombError):
            raise ProviderError("Hugging Face did not return a usable image.") from None
        return ImageResult(
            output, round((perf_counter() - started) * 1000), self.spec.model,
            estimate_hf_cost(self.spec, output_size), mime=mime,
        )

    async def _image(self, client: httpx.AsyncClient, response: httpx.Response) -> bytes:
        if response.headers.get("content-type", "").startswith("image/"):
            return response.content

        location = response.json()["images"][0]["url"]
        if not isinstance(location, str):
            raise ValueError("Missing image location")
        if location.startswith("data:image/"):
            header, data = location.split(",", 1)
            if not header.endswith(";base64"):
                raise ValueError("Unsupported image encoding")
            return b64decode(data, validate=True)

        # fal may return a CDN URL. Fetch from its documented media hosts without the HF token.
        url = urlsplit(location)
        host = url.hostname or ""
        fal_media = host == "fal.media" or host.endswith(".fal.media")
        example_bucket = host == "storage.googleapis.com" and url.path.startswith("/falserverless/")
        if url.scheme != "https" or url.port not in (None, 443) or url.username or not (fal_media or example_bucket):
            raise ValueError("Unexpected image location")
        download = await client.get(location)
        download.raise_for_status()
        return download.content
