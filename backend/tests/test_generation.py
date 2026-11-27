import asyncio
from base64 import b64decode

import httpx

from backend.main import app


def test_mock_generation():
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/api/generate", json={"prompt": "City at night", "aspect": "16:9", "seed": 0})
            assert response.status_code == 200
            image = response.json()
            assert image["prompt_used"] == "City at night"
            assert image["seed"] == 0
            assert b64decode(image["image_url"].split(",", 1)[1]).startswith(b"\x89PNG\r\n\x1a\n")

    asyncio.run(run())
