import asyncio
import json
from base64 import b64encode
from io import BytesIO

import httpx
from PIL import Image

from backend.config import ASPECTS, CONFIG
from backend.providers.cloudflare import CloudflareProvider


def test_fast_request_and_crop():
    stream = BytesIO()
    Image.new("RGB", (512, 512)).save(stream, "JPEG")
    image_data = b64encode(stream.getvalue()).decode()

    def respond(request):
        assert request.url.path.endswith(CONFIG.models["fast"].model)
        assert request.headers["Authorization"] == "Bearer fixture-token"
        assert json.loads(request.content) == {"prompt": "A blue cup", "seed": 13, "steps": 8}
        return httpx.Response(200, json={"success": True, "result": {"image": image_data}})

    provider = CloudflareProvider("fixture-account", "fixture-token", CONFIG.models["fast"], httpx.MockTransport(respond))
    result = asyncio.run(provider.generate("A blue cup", ASPECTS["16:9"], 13, 8))
    assert Image.open(BytesIO(result.output)).size == (512, 288)
    assert result.mime == "image/jpeg"


def test_flux_two_multipart_and_fixed_steps():
    stream = BytesIO()
    Image.new("RGB", (1024, 576)).save(stream, "JPEG")

    def respond(request):
        assert request.headers["content-type"].startswith("multipart/form-data;")
        body = request.read()
        assert b'name="width"\r\n\r\n1024' in body
        assert b'name="height"\r\n\r\n576' in body
        assert b'name="seed"\r\n\r\n5' in body
        assert b'name="steps"' not in body
        return httpx.Response(200, content=stream.getvalue(), headers={"content-type": "image/jpeg"})

    provider = CloudflareProvider("fixture-account", "fixture-token", CONFIG.models["best"], httpx.MockTransport(respond))
    result = asyncio.run(provider.generate("A blue cup", ASPECTS["16:9"], 5, 4))
    assert result.output == stream.getvalue()
    assert result.neurons == 1363.64


def test_cloudflare_retries_capacity_and_stops_on_quota(monkeypatch):
    import pytest

    from backend.providers import cloudflare

    statuses = iter([(503, None), (429, 3040), (429, 3036)])
    backoffs = []

    def respond(_):
        status, code = next(statuses)
        return httpx.Response(status, json={"errors": [{"code": code}]})

    async def record_delay(delay):
        backoffs.append(delay)

    monkeypatch.setattr(cloudflare.asyncio, "sleep", record_delay)
    provider = CloudflareProvider("fixture-account", "fixture-token", CONFIG.models["fast"], httpx.MockTransport(respond))
    with pytest.raises(cloudflare.ProviderError) as error:
        asyncio.run(provider.generate("Test", ASPECTS["1:1"], 1, 8))
    assert error.value.quota
    assert backoffs == [1, 2]
