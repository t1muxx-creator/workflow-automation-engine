import logging
from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.repositories.item import ItemRepository

logger = logging.getLogger(__name__)


async def sweep_stuck_items(
    session_factory: async_sessionmaker[AsyncSession], timeout_minutes: int
) -> int:
    async with session_factory() as session:
        count = await ItemRepository(session).fail_stuck(timedelta(minutes=timeout_minutes))
        await session.commit()
    if count:
        logger.warning("swept %d stuck item(s) to failed (timeout=%d min)", count, timeout_minutes)
    return count