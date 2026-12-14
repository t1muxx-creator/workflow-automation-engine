from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import require_api_key
from app.db.session import get_session
from app.schemas.stats import StatsRead
from app.services.stats import StatsService

router = APIRouter(prefix="/stats", tags=["stats"], dependencies=[Depends(require_api_key)])


@router.get("", response_model=StatsRead)
async def get_stats(
    slug: str | None = Query(None, description="Фильтр по workflow"),
    session: AsyncSession = Depends(get_session),
) -> StatsRead:
    return await StatsService(session).get(slug)