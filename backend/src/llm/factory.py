from src.llm.providers.ollama import OllamaProvider


class LLMProviderFactory:

    @staticmethod
    def create(provider: str, config: dict):

        if provider == "ollama":
            return OllamaProvider(base_url=config["base_url"])

        raise ValueError(f"Unsupported provider: {provider}")
