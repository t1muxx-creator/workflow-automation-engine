from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import DeliveryLog, IncomingItem, ProcessingResult, WorkflowConfig


class StatsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _by_slug(stmt: Select, slug: str | None) -> Select:
        """stmt уже содержит IncomingItem; добавляем фильтр по workflow."""
        if slug:
            stmt = stmt.join(WorkflowConfig, WorkflowConfig.id == IncomingItem.workflow_id).where(
                WorkflowConfig.slug == slug
            )
        return stmt

    async def items_by_status(self, slug: str | None) -> dict[str, int]:
        stmt = select(IncomingItem.status, func.count()).select_from(IncomingItem)
        stmt = self._by_slug(stmt, slug).group_by(IncomingItem.status)
        rows = (await self._session.execute(stmt)).all()
        return {status: int(count) for status, count in rows}

    async def token_usage(self, slug: str | None) -> dict[bool, tuple[int, int, int]]:
        stmt = (
            select(
                ProcessingResult.is_mock,
                func.count(),
                func.coalesce(func.sum(ProcessingResult.prompt_tokens), 0),
                func.coalesce(func.sum(ProcessingResult.completion_tokens), 0),
            )
            .select_from(ProcessingResult)
            .join(IncomingItem, IncomingItem.id == ProcessingResult.item_id)
        )
        stmt = self._by_slug(stmt, slug).group_by(ProcessingResult.is_mock)
        rows = (await self._session.execute(stmt)).all()
        return {is_mock: (int(n), int(p), int(c)) for is_mock, n, p, c in rows}

    async def deliveries_by_status(self, slug: str | None) -> dict[str, int]:
        stmt = (
            select(DeliveryLog.status, func.count())
            .select_from(DeliveryLog)
            .join(IncomingItem, IncomingItem.id == DeliveryLog.item_id)
        )
        stmt = self._by_slug(stmt, slug).group_by(DeliveryLog.status)
        rows = (await self._session.execute(stmt)).all()
        return {status: int(count) for status, count in rows}