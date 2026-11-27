import asyncio
import json
from base64 import b64encode
from io import BytesIO

import httpx
import pytest
from PIL import Image

from backend import config, generation
from backend.main import app
from backend.providers import ProviderError
from backend.providers.hugging_face import HuggingFaceProvider
from backend.storage import make_storage


@pytest.mark.parametrize(("model_id", "path", "steps", "price", "inline"), [
    ("z-image-turbo", "/fal-ai/fal-ai/z-image/turbo", 8, .00524288, True),
    ("qwen-image", "/fal-ai/fal-ai/qwen-image", 30, .04, False),
])
def test_hugging_face_request_and_result(model_id, path, steps, price, inline):
    stream = BytesIO()
    Image.new("RGB", (1024, 1024)).save(stream, "PNG")
    image = stream.getvalue()
    fixture_token = "hf_fixture"

    def respond(request):
        if request.method == "GET":
            assert request.url.host == "v3.fal.media"
            assert "authorization" not in request.headers
            return httpx.Response(200, content=image, headers={"Content-Type": "image/png"})
        assert request.url.host == "router.huggingface.co"
        assert request.url.path == path
        assert request.headers["authorization"] == f"Bearer {fixture_token}"
        assert json.loads(request.content) == {
            "prompt": "Blue mug", "image_size": {"width": 1024, "height": 1024},
            "seed": 123, "num_inference_steps": steps, "num_images": 1, "sync_mode": True,
        }
        url = f"data:image/png;base64,{b64encode(image).decode()}" if inline else "https://v3.fal.media/files/example.png"
        return httpx.Response(200, json={"images": [{"url": url}]})

    provider = HuggingFaceProvider(fixture_token, config.CONFIG.hugging_face[model_id], httpx.MockTransport(respond))
    result = asyncio.run(provider.generate("Blue mug", (1024, 1024), 123, steps))
    assert result.output == image
    assert result.mime == "image/png"
    assert result.est_cost_usd == pytest.approx(price)
    assert result.neurons == 0


def test_billing_error_and_untrusted_image_location():
    requests = []

    def respond(request):
        requests.append(request.method)
        if len(requests) == 1:
            return httpx.Response(402)
        return httpx.Response(200, json={"images": [{"url": "https://example.com/image.png"}]})

    provider = HuggingFaceProvider("hf_fixture", config.CONFIG.hugging_face["z-image-turbo"], httpx.MockTransport(respond))
    with pytest.raises(ProviderError, match="inference credits"):
        asyncio.run(provider.generate("Blue mug", (1024, 1024), 123, 8))
    with pytest.raises(ProviderError, match="usable image"):
        asyncio.run(provider.generate("Blue mug", (1024, 1024), 123, 8))
    assert requests == ["POST", "POST"]


def test_hugging_face_models_and_generation(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ACCOUNT_ID", "")
    monkeypatch.setattr(config, "HF_TOKEN", "")
    monkeypatch.setattr(generation, "DATA_DIR", tmp_path)
    monkeypatch.setattr(generation, "sessions", make_storage(tmp_path))
    output = BytesIO()
    Image.new("RGB", config.ASPECTS["16:9"]).save(output, "PNG")

    def respond(request):
        assert request.headers["authorization"] == "Bearer hf_fixture"
        return httpx.Response(200, content=output.getvalue(), headers={"Content-Type": "image/png"})

    def provider(token, spec):
        return HuggingFaceProvider(token, spec, httpx.MockTransport(respond))

    monkeypatch.setattr(generation, "HuggingFaceProvider", provider)

    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            assert [model["id"] for model in (await client.get("/api/models")).json()] == ["mock"]
            monkeypatch.setattr(config, "HF_TOKEN", "hf_fixture")
            models = {model["id"]: model for model in (await client.get("/api/models?aspect=16:9")).json()}
            assert set(models) == {"mock", "z-image-turbo", "qwen-image"}
            assert models["qwen-image"]["est_paid_cost_usd"] == .02
            assert models["qwen-image"]["free_runs_left"] is None
            assert "hf_fixture" not in json.dumps(models)
            generated = await client.post("/api/generate", json={
                "model": "qwen-image", "prompt": "Blue mug", "aspect": "16:9", "enhance": False,
            })
            assert generated.status_code == 200
            assert generated.json()["est_cost_usd"] == .02
            assert (await client.get(generated.json()["image_url"])).content == output.getvalue()
            assert generation.quota().remaining(generation.utc_now().date()) == config.CONFIG.cloudflare.daily_neurons

    asyncio.run(run())
