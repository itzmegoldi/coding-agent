import httpx

from src.llm.providers.base import BaseLLMProvider


class OllamaProvider(BaseLLMProvider):

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        timeout: float = 120.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    async def generate(self, messages: list[dict], model: str, **kwargs):
        payload = {
            "model": model,
            "messages": messages,
            "stream": False,
            **kwargs,
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:

            response = await client.post(
                f"{self.base_url}/api/chat",
                json=payload,
            )

            response.raise_for_status()

            result = response.json()

            return {
                "content": result["message"]["content"],
                "model": result["model"],
                "provider": "ollama",
                "usage": {
                    "prompt_tokens": result.get("prompt_eval_count", 0),
                    "completion_tokens": result.get("eval_count", 0),
                },
            }

    async def stream(self, messages: list[dict], model: str, **kwargs):
        payload = {
            "model": model,
            "messages": messages,
            "stream": True,
            **kwargs,
            "stop": ["\n"],
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/api/chat",
                json=payload,
                headers={"Content-Type": "application/json"},
            )

            response.raise_for_status()
            yield response.json()
