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
