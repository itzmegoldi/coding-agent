import pytest
from pydantic import SecretStr, ValidationError

from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI

from src.config.config import LLMConfig
from src.llm.factory import LLMProviderFactory


def test_create_openai_chat_model():
    config = LLMConfig(
        provider="openai",
        model="gpt-4o-mini",
        api_key=SecretStr("test-key"),
    )

    model = LLMProviderFactory.create_chat_model(config)

    assert isinstance(model, ChatOpenAI)


def test_create_ollama_chat_model():
    config = LLMConfig(
        provider="ollama",
        base_url="http://localhost:11434",
        model="qwen2.5-coder:7b",
    )

    model = LLMProviderFactory.create_chat_model(config)

    assert isinstance(model, ChatOllama)


def test_openai_requires_api_key():
    config = LLMConfig(
        provider="openai",
        model="gpt-4o-mini",
    )

    with pytest.raises(ValueError, match="OpenAI API key"):
        LLMProviderFactory.create_chat_model(config)


def test_provider_must_be_supported():
    with pytest.raises(ValidationError):
        LLMConfig(
            provider="unsupported",
            model="test-model",
        )
