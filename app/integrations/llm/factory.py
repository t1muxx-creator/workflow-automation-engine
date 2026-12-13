from app.core.config import Settings
from app.integrations.llm.base import LLMClient
from app.integrations.llm.gemini import GeminiClient
from app.integrations.llm.mock import MockLLMClient


def build_llm_client(settings: Settings) -> LLMClient:
    if settings.MOCK_LLM:
        return MockLLMClient()
    if settings.LLM_PROVIDER == "gemini":
        return GeminiClient(
            api_key=settings.LLM_API_KEY.get_secret_value(),  # type: ignore[union-attr]
            default_model=settings.LLM_DEFAULT_MODEL,
            timeout=settings.LLM_TIMEOUT_SECONDS,
            max_retries=settings.LLM_MAX_RETRIES,
            backoff_base=settings.LLM_BACKOFF_BASE_SECONDS,
        )
    raise NotImplementedError(f"Provider '{settings.LLM_PROVIDER}' is not implemented")