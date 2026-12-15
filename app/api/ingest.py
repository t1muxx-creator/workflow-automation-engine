from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.security import require_api_key
from app.db.session import get_session
from app.integrations.llm.base import LLMClient
from app.models import ItemStatus
from app.schemas.item import IngestRequest, IngestResponse, ItemRead, ProcessingResultRead
from app.services.delivery import DeliveryService
from app.services.ingest import IngestService
from app.services.approval import ApprovalService

router = APIRouter(tags=["ingest"], dependencies=[Depends(require_api_key)])


def get_llm(request: Request) -> LLMClient:
    return request.app.state.llm


def get_delivery(request: Request) -> DeliveryService:
    return request.app.state.delivery


def get_approval(request: Request) -> ApprovalService:
    return request.app.state.approval


@router.post("/ingest/{slug}", response_model=IngestResponse, status_code=status.HTTP_201_CREATED)
async def ingest(
    slug: str,
    payload: IngestRequest,
    response: Response,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
    llm: LLMClient = Depends(get_llm),
    delivery: DeliveryService = Depends(get_delivery),
    approval: ApprovalService = Depends(get_approval),
    settings: Settings = Depends(get_settings),
) -> IngestResponse:
    outcome = await IngestService(session, llm, settings).ingest(slug, payload)
    if outcome.duplicate:
        response.status_code = status.HTTP_200_OK
    elif outcome.item.status == ItemStatus.APPROVED.value:
        background_tasks.add_task(delivery.deliver, outcome.item.id)
    elif outcome.item.status == ItemStatus.PENDING_APPROVAL.value:
        background_tasks.add_task(approval.request_approval, outcome.item.id)
    return IngestResponse(
        item=ItemRead.model_validate(outcome.item),
        result=ProcessingResultRead.model_validate(outcome.result) if outcome.result else None,
        duplicate=outcome.duplicate,
    )