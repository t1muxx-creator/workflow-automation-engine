from dataclasses import dataclass
from typing import Protocol


class LLMError(Exception):
    """Базовая ошибка LLM-слоя."""


class LLMTransientError(LLMError):
    """429/5xx/таймаут: имеет смысл повторить."""


class LLMInvalidResponseError(LLMError):
    """Ответ получен, но не является валидным JSON."""


@dataclass(frozen=True, slots=True)
class LLMRequest:
    system_prompt: str
    user_content: str
    response_schema: dict
    model: str | None = None


@dataclass(frozen=True, slots=True)
class LLMResponse:
    data: dict
    provider: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int
    attempts: int = 1
    is_mock: bool = False


class LLMClient(Protocol):
    async def extract(self, request: LLMRequest) -> LLMResponse: ...