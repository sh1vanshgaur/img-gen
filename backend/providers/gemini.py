import asyncio

import httpx


class GeminiEnhancer:
    def __init__(self, key: str, model: str, transport: httpx.AsyncBaseTransport | None = None):
        # https://aistudio.google.com/api-reference/generate-content
        self.url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        self.key = key
        self.transport = transport

    async def enhance(self, prompt: str) -> str:
        body = {
            "systemInstruction": {"parts": [{"text": (
                "Rewrite the user text as a single image prompt. Preserve the subject, intent, style, "
                "composition constraints, and exact text the image should contain. Add concrete details "
                "about lighting, materials, and composition only where they fit. Return the image prompt alone."
            )}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"maxOutputTokens": 384, "thinkingConfig": {"thinkingLevel": "MINIMAL"}},
        }
        try:
            async with asyncio.timeout(8):
                async with httpx.AsyncClient(transport=self.transport) as client:
                    response = await client.post(self.url, headers={"x-goog-api-key": self.key}, json=body)
                    response.raise_for_status()
                    candidate = response.json()["candidates"][0]
                    if candidate.get("finishReason") != "STOP":
                        return prompt
                    parts = candidate["content"]["parts"]
                    text = "".join(part.get("text", "") for part in parts if not part.get("thought")).strip()
                    return text if 0 < len(text) <= 2048 else prompt
        except (TimeoutError, httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, AttributeError):
            return prompt
