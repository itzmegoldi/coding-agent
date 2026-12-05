from abc import ABC, abstractmethod


class BaseLLMProvider(ABC):

    @abstractmethod
    async def generate(self, messages: list[dict], model: str, **kwargs):
        pass

    @abstractmethod
    async def stream(self, messages: list[dict], model: str, **kwargs):
        pass
