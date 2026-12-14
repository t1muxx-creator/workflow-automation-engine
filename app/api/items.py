import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.ingest import get_delivery
from app.core.security import require_api_key
from app.db.session import get_session
from app.models import ItemStatus
from app.schemas.item import DeliveryLogRead, ItemDetail, ItemRead, ProcessingResultRead
from app.services.delivery import DeliveryService
from app.services.items import ItemService

router = APIRouter(prefix="/items", tags=["items"], dependencies=[Depends(require_api_key)])


def get_service(session: AsyncSession = Depends(get_session)) -> ItemService:
    return ItemService(session)


@router.get("", response_model=list[ItemRead])
async def list_items(
    slug: str | None = Query(None, description="Фильтр по workflow"),
    status: ItemStatus | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    svc: ItemService = Depends(get_service),
):
    return await svc.list_items(slug, status, limit, offset)


@router.get("/{item_id}", response_model=ItemDetail)
async def get_item(item_id: uuid.UUID, svc: ItemService = Depends(get_service)) -> ItemDetail:
    item, results, deliveries = await svc.get_detail(item_id)
    return ItemDetail(
        item=ItemRead.model_validate(item),
        raw_content=item.raw_content,
        results=[ProcessingResultRead.model_validate(r) for r in results],
        deliveries=[DeliveryLogRead.model_validate(d) for d in deliveries],
    )


@router.post("/{item_id}/retry", response_model=ItemRead, status_code=status.HTTP_202_ACCEPTED)
async def retry_item(
    item_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    svc: ItemService = Depends(get_service),
    delivery: DeliveryService = Depends(get_delivery),
):
    item = await svc.retry(item_id)
    background_tasks.add_task(delivery.deliver, item.id)
    return item