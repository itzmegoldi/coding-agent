from langchain_core.language_models import BaseChatModel
from langchain_ollama import ChatOllama


class OllamaChatProvider:

    @staticmethod
    def create(config: dict) -> BaseChatModel:
        model = config.get("model")

        if not model:
            raise ValueError("Ollama model is required")

        return ChatOllama(
            model=model,
            base_url=config.get(
                "base_url",
                "http://localhost:11434",
            ),
            temperature=config.get("temperature", 0),
            reasoning=config.get("reasoning"),
        )
