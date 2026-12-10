from langchain_openai import ChatOpenAI
from langchain_core.language_models import BaseChatModel


class OpenAIChatProvider:

    @staticmethod
    def create(config: dict) -> BaseChatModel:
        api_key = config.get("api_key")
        model = config.get("model")

        if not api_key:
            raise ValueError("OpenAI API key is required")

        if not model:
            raise ValueError("OpenAI model is required")

        return ChatOpenAI(
            model=model,
            api_key=api_key,
            base_url=config.get("base_url"),
            temperature=config.get("temperature", 0),
            timeout=config.get("timeout", 120),
        )
