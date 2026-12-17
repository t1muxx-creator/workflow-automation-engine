import uuid
from datetime import datetime
from typing import Any

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, field_validator

from app.core.config import get_settings
from app.core.url_guard import UnsafeURLError, check_url_syntax

def _validate_webhook_url(value: AnyHttpUrl | None) -> AnyHttpUrl | None:
    if value is not None:
        try:
            check_url_syntax(str(value), get_settings().ALLOW_PRIVATE_WEBHOOKS)
        except UnsafeURLError as exc:
            raise ValueError(str(exc)) from exc
    return value

class WorkflowBase(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    system_prompt: str = Field(min_length=1)
    extraction_schema: dict[str, Any]
    llm_model: str | None = Field(default=None, max_length=128)
    webhook_url: AnyHttpUrl | None = None
    webhook_secret: str | None = Field(default=None, max_length=255)
    webhook_headers: dict[str, str] = Field(default_factory=dict)
    require_approval: bool = False
    hitl_threshold: float | None = Field(default=None, ge=0, le=1)
    is_active: bool = True
    @field_validator("webhook_url")
    @classmethod
    def _check_webhook_url(cls, value):
        return _validate_webhook_url(value)

class WorkflowCreate(WorkflowBase):
    slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,62}$")


class WorkflowUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    system_prompt: str | None = Field(default=None, min_length=1)
    extraction_schema: dict[str, Any] | None = None
    llm_model: str | None = Field(default=None, max_length=128)
    webhook_url: AnyHttpUrl | None = None
    webhook_secret: str | None = Field(default=None, max_length=255)
    webhook_headers: dict[str, str] | None = None
    require_approval: bool | None = None
    hitl_threshold: float | None = Field(default=None, ge=0, le=1)
    is_active: bool | None = None
    @field_validator("webhook_url")
    @classmethod
    def _check_webhook_url(cls, value):
        return _validate_webhook_url(value)

class WorkflowRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    name: str
    description: str | None
    system_prompt: str
    extraction_schema: dict[str, Any]
    llm_model: str | None
    webhook_url: str | None
    webhook_headers: dict[str, str]
    require_approval: bool
    hitl_threshold: float | None
    is_active: bool
    created_at: datetime
    updated_at: datetime