import asyncio
import json

import httpx

from backend.config import CONFIG
from backend.providers.gemini import GeminiEnhancer


def test_enhancement_falls_back_on_rate_limit():
    def respond(request):
        assert request.url.path.endswith(f"/{CONFIG.gemini.model}:generateContent")
        assert request.headers["x-goog-api-key"] == "fixture-key"
        assert json.loads(request.content)["contents"][0]["parts"][0]["text"] == "Ceramic cup"
        return httpx.Response(429)

    enhancer = GeminiEnhancer("fixture-key", CONFIG.gemini.model, httpx.MockTransport(respond))
    assert asyncio.run(enhancer.enhance("Ceramic cup")) == "Ceramic cup"
