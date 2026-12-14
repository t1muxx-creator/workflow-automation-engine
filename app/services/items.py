import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models import DeliveryLog, IncomingItem, ItemStatus, ProcessingResult
from app.repositories.delivery import DeliveryRepository
from app.repositories.item import ItemRepository, ResultRepository


class ItemService:
    def __init__(self, session: AsyncSession) -> None:
        self._items = ItemRepository(session)
        self._results = ResultRepository(session)
        self._deliveries = DeliveryRepository(session)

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