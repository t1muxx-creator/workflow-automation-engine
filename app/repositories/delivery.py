import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import DeliveryLog


class DeliveryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, log: DeliveryLog) -> DeliveryLog:
        self._session.add(log)
        await self._session.flush()
        return log

    async def list_for_item(self, item_id: uuid.UUID) -> list[DeliveryLog]:
        result = await self._session.execute(
            select(DeliveryLog)
            .where(DeliveryLog.item_id == item_id)
            .order_by(DeliveryLog.created_at, DeliveryLog.attempt_no)
        )
        return list(result.scalars().all())