import uuid

from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.models import IncomingItem, ItemStatus, ProcessingResult, WorkflowConfig

class ItemRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, item: IncomingItem) -> IncomingItem:
        self._session.add(item)
        await self._session.flush()
        return item

    async def get_by_hash(self, workflow_id: uuid.UUID, content_hash: str) -> IncomingItem | None:
        result = await self._session.execute(
            select(IncomingItem).where(
                IncomingItem.workflow_id == workflow_id,
                IncomingItem.content_hash == content_hash,
            )
        )
        return result.scalar_one_or_none()

    async def refresh(self, item: IncomingItem) -> IncomingItem:
        await self._session.flush()
        await self._session.refresh(item)
        return item
    
    async def get(self, item_id: uuid.UUID) -> IncomingItem | None:
        return await self._session.get(IncomingItem, item_id)

    async def claim_for_delivery(self, item_id: uuid.UUID) -> bool:
        """Атомарно: approved -> delivering. True только для одного победителя."""
        result = await self._session.execute(
            update(IncomingItem)
            .where(IncomingItem.id == item_id, IncomingItem.status == ItemStatus.APPROVED.value)
            .values(status=ItemStatus.DELIVERING.value)
            .returning(IncomingItem.id)
        )
        return result.scalar_one_or_none() is not None

    async def set_status(self, item_id: uuid.UUID, status: ItemStatus) -> None:
        await self._session.execute(
            update(IncomingItem).where(IncomingItem.id == item_id).values(status=status.value)
        )

    async def list_items(
        self, slug: str | None, status: str | None, limit: int, offset: int
    ) -> list[IncomingItem]:
        stmt = select(IncomingItem).order_by(IncomingItem.created_at.desc()).limit(limit).offset(offset)
        if slug:
            stmt = stmt.join(WorkflowConfig, WorkflowConfig.id == IncomingItem.workflow_id).where(
                WorkflowConfig.slug == slug
            )
        if status:
            stmt = stmt.where(IncomingItem.status == status)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())     

    async def reset_failed_to_approved(self, item_id: uuid.UUID) -> bool:
        """Атомарно: failed -> approved. True только для одного победителя."""
        result = await self._session.execute(
            update(IncomingItem)
            .where(IncomingItem.id == item_id, IncomingItem.status == ItemStatus.FAILED.value)
            .values(status=ItemStatus.APPROVED.value)
            .returning(IncomingItem.id)
        )
        return result.scalar_one_or_none() is not None   

    async def fail_stuck(self, older_than: timedelta) -> int:
        """processing/delivering, не менявшиеся дольше older_than -> failed. Возвращает число заявок."""
        cutoff = datetime.now(timezone.utc) - older_than
        result = await self._session.execute(
            update(IncomingItem)
            .where(
                IncomingItem.status.in_(
                    [ItemStatus.PROCESSING.value, ItemStatus.DELIVERING.value]
                ),
                IncomingItem.updated_at < cutoff,
            )
            .values(status=ItemStatus.FAILED.value)
            .returning(IncomingItem.id)
        )
        return len(result.all())

    async def decide_pending(self, item_id: uuid.UUID, new_status: ItemStatus) -> bool:
        """Атомарно: pending_approval -> approved/rejected. True только для первого нажатия."""
        result = await self._session.execute(
            update(IncomingItem)
            .where(
                IncomingItem.id == item_id,
                IncomingItem.status == ItemStatus.PENDING_APPROVAL.value,
            )
            .values(status=new_status.value)
            .returning(IncomingItem.id)
        )
        return result.scalar_one_or_none() is not None

class ResultRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, result: ProcessingResult) -> ProcessingResult:
        self._session.add(result)
        await self._session.flush()
        await self._session.refresh(result)
        return result

    async def latest_for_item(self, item_id: uuid.UUID) -> ProcessingResult | None:
        result = await self._session.execute(
            select(ProcessingResult)
            .where(ProcessingResult.item_id == item_id)
            .order_by(ProcessingResult.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()
    
    async def list_for_item(self, item_id: uuid.UUID) -> list[ProcessingResult]:
        result = await self._session.execute(
            select(ProcessingResult)
            .where(ProcessingResult.item_id == item_id)
            .order_by(ProcessingResult.created_at)
        )
        return list(result.scalars().all())