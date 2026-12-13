import time

from app.integrations.llm.base import LLMRequest, LLMResponse

_DEFAULTS = {
    "string": "mock-value",
    "number": 0,
    "integer": 0,
    "boolean": False,
}


class MockLLMClient:
    """Детерминированный клиент без сети: поля из схемы заполняются заглушками."""

    async def extract(self, request: LLMRequest) -> LLMResponse:
        started = time.perf_counter()
        data = {
            field: _DEFAULTS.get(kind, "mock-value") if isinstance(kind, str) else "mock-value"
            for field, kind in request.response_schema.items()
        }
        return LLMResponse(
            data=data,
            provider="mock",
            model=request.model or "mock-1",
            prompt_tokens=len(request.system_prompt.split()) + len(request.user_content.split()),
            completion_tokens=len(data),
            latency_ms=int((time.perf_counter() - started) * 1000),
            is_mock=True,
        )