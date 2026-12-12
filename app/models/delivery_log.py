import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import DeliveryStatus
from app.models.mixins import TimestampMixin


class DeliveryLog(TimestampMixin, Base):
    __tablename__ = "delivery_logs"
    __table_args__ = (
        CheckConstraint("attempt_no >= 1", name="attempt_no_positive"),
        Index("ix_delivery_logs_item_id", "item_id"),
        Index("ix_delivery_logs_status_created", "status", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("incoming_items.id", ondelete="CASCADE"), nullable=False
    )

    # Снимок цели на момент отправки (конфиг может измениться позже)
    target_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    attempt_no: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    status: Mapped[DeliveryStatus] = mapped_column(String(16), nullable=False)
    http_status: Mapped[int | None] = mapped_column(Integer)
    response_body: Mapped[str | None] = mapped_column(Text)  # усекать до ~2 КБ в коде
    error: Mapped[str | None] = mapped_column(Text)
    duration_ms: Mapped[int | None] = mapped_column(Integer)