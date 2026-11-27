import asyncio

import httpx

from backend.main import app

BAKERS = ["mock-strawberry", "mock-matcha"]


def test_generate_with_mock_bakers():
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            invalid = await client.post("/api/rounds/generate", json={"prompt": "Cake", "providers": BAKERS[:1] * 2})
            assert invalid.status_code == 422
            response = await client.post("/api/rounds/generate", json={"prompt": "Cake", "providers": BAKERS})
            assert response.status_code == 200
            results = response.json()["results"]
            assert [result["baker"] for result in results] == ["Baker A", "Baker B"]
            assert all(result["output"].startswith("data:image/png;base64,") for result in results)

    asyncio.run(run())
