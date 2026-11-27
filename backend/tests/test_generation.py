import asyncio

import httpx

from backend import generation
from backend.main import app
from backend.storage import make_storage


def test_mock_generation_history_and_image(tmp_path, monkeypatch):
    monkeypatch.setattr(generation.config, "ACCOUNT_ID", "")
    monkeypatch.setattr(generation, "DATA_DIR", tmp_path)
    monkeypatch.setattr(generation, "sessions", make_storage(tmp_path))

    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/api/generate", json={"prompt": "City at night", "aspect": "16:9", "seed": 0, "model": "mock"})
            assert response.status_code == 200
            result = response.json()
            assert result["prompt_used"] == "City at night"
            assert result["seed"] == 0
            image = await client.get(result["image_url"])
            assert image.headers["content-type"] == "image/png"
            assert image.content.startswith(b"\x89PNG\r\n\x1a\n")
            assert (await client.get("/api/history")).json() == {"items": [result], "has_more": False}
            assert (await client.delete(f"/api/history/{result['id']}")).status_code == 204
            assert not list((tmp_path / "images").iterdir())
            assert (await client.get(result["image_url"])).status_code == 404
            assert (await client.get("/api/history")).json() == {"items": [], "has_more": False}

    asyncio.run(run())


def test_validation_and_rate_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(generation.config, "ACCOUNT_ID", "")
    monkeypatch.setattr(generation.config, "GENERATIONS_PER_HOUR", 1)
    monkeypatch.setattr(generation, "DATA_DIR", tmp_path)
    monkeypatch.setattr(generation, "sessions", make_storage(tmp_path))

    async def run():
        transport = httpx.ASGITransport(app=app, client=("192.0.2.10", 1010))
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            payload = {"prompt": "Gradient", "model": "mock"}
            for invalid in [
                {"prompt": " "}, {"prompt": "x" * 501}, {"aspect": "4:3"},
                {"seed": -1}, {"model": "unknown"}, {"steps": 9},
            ]:
                assert (await client.post("/api/generate", json={**payload, **invalid})).status_code == 422
            response = await client.post("/api/generate", json=payload)
            assert response.status_code == 200
            assert response.headers["x-content-type-options"] == "nosniff"
            limited = await client.post("/api/generate", json=payload)
            assert limited.status_code == 429
            assert int(limited.headers["retry-after"]) > 0

        other = httpx.ASGITransport(app=app, client=("192.0.2.11", 1010))
        async with httpx.AsyncClient(transport=other, base_url="http://test") as client:
            assert (await client.post("/api/generate", json=payload)).status_code == 200

    asyncio.run(run())
