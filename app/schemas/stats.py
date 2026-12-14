from pydantic import BaseModel


class TokenUsage(BaseModel):
    requests: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0


class StatsRead(BaseModel):
    items_by_status: dict[str, int]
    tokens: dict[str, TokenUsage]  # ключи: "real" и "mock"
    deliveries: dict[str, int]