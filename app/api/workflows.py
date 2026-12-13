from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import require_api_key
from app.db.session import get_session
from app.schemas.workflow import WorkflowCreate, WorkflowRead, WorkflowUpdate
from app.services.workflow import WorkflowService

router = APIRouter(
    prefix="/workflows",
    tags=["workflows"],
    dependencies=[Depends(require_api_key)],
)


def get_service(session: AsyncSession = Depends(get_session)) -> WorkflowService:
    return WorkflowService(session)


@router.post("", response_model=WorkflowRead, status_code=status.HTTP_201_CREATED)
async def create_workflow(payload: WorkflowCreate, svc: WorkflowService = Depends(get_service)):
    return await svc.create(payload)


@router.get("", response_model=list[WorkflowRead])
async def list_workflows(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    svc: WorkflowService = Depends(get_service),
):
    return await svc.list(limit, offset)


@router.get("/{slug}", response_model=WorkflowRead)
async def get_workflow(slug: str, svc: WorkflowService = Depends(get_service)):
    return await svc.get(slug)


@router.patch("/{slug}", response_model=WorkflowRead)
async def update_workflow(
    slug: str, payload: WorkflowUpdate, svc: WorkflowService = Depends(get_service)
):
    return await svc.update(slug, payload)