from sqlalchemy.ext.asyncio import AsyncSession

from app.models import DeliveryLog


class DeliveryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, log: DeliveryLog) -> DeliveryLog:
        self._session.add(log)
        await self._session.flush()
        return log