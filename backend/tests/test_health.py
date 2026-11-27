import asyncio

import httpx

from backend.main import app


def test_health():
    async def request():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            return await client.get("/api/health", headers={"Origin": "http://localhost:5173"})

    response = asyncio.run(request())
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["Access-Control-Allow-Origin"] == "http://localhost:5173"
