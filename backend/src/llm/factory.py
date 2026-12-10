from langchain_core.language_models import BaseChatModel

from src.llm.providers.openai import OpenAIChatProvider
from src.llm.providers.ollama_langchain import OllamaChatProvider
from src.config.config import LLMConfig


class LLMProviderFactory:

    @staticmethod
    def create_chat_model(config: LLMConfig) -> BaseChatModel:
        """Creates a LangChain-compatible chat model."""

        provider_config = {
            "model": config.model,
            "base_url": config.base_url,
            "temperature": config.temperature,
            "timeout": config.timeout,
        }

        if config.provider == "openai":
            if config.api_key is None:
                raise ValueError("OpenAI API key is required")

            provider_config["api_key"] = config.api_key.get_secret_value()
            return OpenAIChatProvider.create(provider_config)

        if config.provider == "ollama":
            return OllamaChatProvider.create(provider_config)

        raise ValueError(f"Unsupported LLM provider: {config.provider}")
