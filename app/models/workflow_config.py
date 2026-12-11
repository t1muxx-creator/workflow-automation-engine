import uuid
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, Float, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin


class WorkflowConfig(TimestampMixin, Base):
    __tablename__ = "workflow_configs"
    __table_args__ = (
        CheckConstraint(
            "hitl_threshold IS NULL OR (hitl_threshold >= 0 AND hitl_threshold <= 1)",
            name="hitl_threshold_range",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)

    # LLM-экстракция
    system_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    extraction_schema: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    llm_model: Mapped[str | None] = mapped_column(String(128))

    # Доставка
    webhook_url: Mapped[str | None] = mapped_column(String(2048))
    webhook_secret: Mapped[str | None] = mapped_column(String(255))
    webhook_headers: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )

    # Human-in-the-Loop
    require_approval: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    hitl_threshold: Mapped[float | None] = mapped_column(Float)

    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )