import uuid
from datetime import datetime
from typing import Any

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

class IngestRequest(BaseModel):
    content: str = Field(min_length=1, max_length=20000)
    source: str | None = Field(default=None, max_length=128)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workflow_id: uuid.UUID
    content_hash: str
    source: str | None
    metadata: dict[str, Any] = Field(validation_alias=AliasChoices("metadata_", "metadata"))
    status: str
    created_at: datetime
    updated_at: datetime


class ProcessingResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    extracted_data: dict[str, Any] | None
    confidence: float | None
    error: str | None
    llm_provider: str
    llm_model: str
    is_mock: bool
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int | None
    attempts: int
    created_at: datetime


class IngestResponse(BaseModel):
    item: ItemRead
    result: ProcessingResultRead | None
    duplicate: bool


class DeliveryLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    target_url: str
    attempt_no: int
    status: str
    http_status: int | None
    response_body: str | None
    error: str | None
    duration_ms: int | None
    created_at: datetime


class ItemDetail(BaseModel):
    item: ItemRead
    raw_content: str
    results: list[ProcessingResultRead]
    deliveries: list[DeliveryLogRead]