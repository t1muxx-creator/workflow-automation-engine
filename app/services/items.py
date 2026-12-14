import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models import DeliveryLog, IncomingItem, ItemStatus, ProcessingResult
from app.repositories.delivery import DeliveryRepository
from app.repositories.item import ItemRepository, ResultRepository
from app.repositories.workflow import WorkflowRepository


class ItemService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._items = ItemRepository(session)
        self._results = ResultRepository(session)
        self._deliveries = DeliveryRepository(session)
        self._workflows = WorkflowRepository(session)

    async def list_items(
        self, slug: str | None, status: ItemStatus | None, limit: int, offset: int
    ) -> list[IncomingItem]:
        return await self._items.list_items(slug, status.value if status else None, limit, offset)

    async def get_detail(
        self, item_id: uuid.UUID
    ) -> tuple[IncomingItem, list[ProcessingResult], list[DeliveryLog]]:
        item = await self._items.get(item_id)
        if item is None:
            raise NotFoundError(f"Item '{item_id}' not found")
        results = await self._results.list_for_item(item_id)
        deliveries = await self._deliveries.list_for_item(item_id)
        return item, results, deliveries

    async def retry(self, item_id: uuid.UUID) -> IncomingItem:
        item = await self._items.get(item_id)
        if item is None:
            raise NotFoundError(f"Item '{item_id}' not found")
        if item.status != ItemStatus.FAILED.value:
            raise ConflictError(f"Only failed items can be retried, current status: {item.status}")

        result = await self._results.latest_for_item(item_id)
        if result is None or result.extracted_data is None:
            raise ConflictError("Item has no extracted data (LLM stage failed); re-extraction is not supported yet")

        workflow = await self._workflows.get_by_id(item.workflow_id)
        if not workflow.webhook_url:
            raise ConflictError("Workflow has no webhook_url configured")

        if not await self._items.reset_failed_to_approved(item_id):
            await self._session.rollback()
            raise ConflictError("Item status changed concurrently")
        await self._session.commit()
        await self._session.refresh(item)
        return item