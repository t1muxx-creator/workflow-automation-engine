import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import WorkflowConfig


class WorkflowRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, workflow: WorkflowConfig) -> WorkflowConfig:
        self._session.add(workflow)
        await self._session.flush()
        await self._session.refresh(workflow)  # подтянуть server-side поля (created_at)
        return workflow

    async def get_by_slug(self, slug: str) -> WorkflowConfig | None:
        result = await self._session.execute(
            select(WorkflowConfig).where(WorkflowConfig.slug == slug)
        )
        return result.scalar_one_or_none()

    async def list(self, limit: int, offset: int) -> list[WorkflowConfig]:
        result = await self._session.execute(
            select(WorkflowConfig)
            .order_by(WorkflowConfig.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def refresh(self, workflow: WorkflowConfig) -> WorkflowConfig:
        await self._session.flush()
        await self._session.refresh(workflow)  # updated_at после onupdate
        return workflow

    async def get_by_id(self, workflow_id: uuid.UUID) -> WorkflowConfig | None:
        return await self._session.get(WorkflowConfig, workflow_id)