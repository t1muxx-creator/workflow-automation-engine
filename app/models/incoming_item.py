import uuid
from typing import Any

from sqlalchemy import ForeignKey, Index, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import ItemStatus
from app.models.mixins import TimestampMixin


class IncomingItem(TimestampMixin, Base):
    __tablename__ = "incoming_items"
    __table_args__ = (
        UniqueConstraint("workflow_id", "content_hash", name="uq_incoming_items_workflow_hash"),
        Index("ix_incoming_items_workflow_status", "workflow_id", "status"),
        Index("ix_incoming_items_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    workflow_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workflow_configs.id", ondelete="RESTRICT"), nullable=False
    )
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_content: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str | None] = mapped_column(String(128))
    metadata_: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    status: Mapped[ItemStatus] = mapped_column(
        String(32),
        nullable=False,
        default=ItemStatus.RECEIVED,
        server_default=ItemStatus.RECEIVED.value,
    )