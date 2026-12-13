from app.core.config import Settings
from app.integrations.llm.base import LLMClient
from app.integrations.llm.mock import MockLLMClient


def build_llm_client(settings: Settings) -> LLMClient:
    if settings.MOCK_LLM:
        return MockLLMClient()
    raise NotImplementedError("Gemini client is added in the next step")