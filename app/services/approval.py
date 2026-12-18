import html
import logging
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.integrations.telegram.notifier import TelegramNotifier
from app.models import ItemStatus
from app.repositories.item import ItemRepository, ResultRepository
from app.repositories.workflow import WorkflowRepository

logger = logging.getLogger(__name__)

_MAX_RAW = 700
_MAX_VALUE = 200


def _esc(value: Any) -> str:
    return html.escape(str(value))


def build_card_text(
    workflow_name: str, slug: str, source: str | None, extracted: dict[str, Any], raw: str
) -> str:
    lines = [
        "<b>New request awaiting approval</b>",
        f"Workflow: {_esc(workflow_name)} (<code>{_esc(slug)}</code>)",
    ]
    if source:
        lines.append(f"Source: {_esc(source)}")
    lines += ["", "<b>Extracted:</b>"]
    for key, value in extracted.items():
        shown = "—" if value is None else str(value)[:_MAX_VALUE]
        lines.append(f"• {_esc(key)}: {_esc(shown)}")
    snippet = raw if len(raw) <= _MAX_RAW else raw[:_MAX_RAW] + "…"
    lines += ["", "<b>Original text:</b>", _esc(snippet)]
    return "\n".join(lines)


class ApprovalService:
    """Фоновая отправка карточки менеджеру. Своя сессия: сессия запроса уже закрыта."""

    def __init__(
        self, session_factory: async_sessionmaker[AsyncSession], notifier: TelegramNotifier
    ) -> None:
        self._session_factory = session_factory
        self._notifier = notifier

    async def request_approval(self, item_id: uuid.UUID) -> None:
        try:
            async with self._session_factory() as session:
                item = await ItemRepository(session).get(item_id)
                if item is None or item.status != ItemStatus.PENDING_APPROVAL.value:
                    return
                workflow = await WorkflowRepository(session).get_by_id(item.workflow_id)
                result = await ResultRepository(session).latest_for_item(item_id)
                if result is None or result.extracted_data is None:
                    return
                text = build_card_text(
                    workflow.name, workflow.slug, item.source, result.extracted_data, item.raw_content
                )
            await self._notifier.send_approval_card(item_id, text)
        except Exception:
            logger.exception("approval card failed item=%s", item_id)
            
    async def decide(self, item_id: uuid.UUID, approve: bool) -> str:
        """Возвращает: 'approved' | 'rejected' | 'already_processed' | 'not_found'."""
        target = ItemStatus.APPROVED if approve else ItemStatus.REJECTED
        async with self._session_factory() as session:
            items = ItemRepository(session)
            if await items.decide_pending(item_id, target):
                await session.commit()
                return target.value
            existing = await items.get(item_id)
            await session.rollback()
            return "not_found" if existing is None else "already_processed"