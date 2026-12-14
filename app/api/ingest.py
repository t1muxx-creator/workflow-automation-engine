from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.security import require_api_key
from app.db.session import get_session
from app.integrations.llm.base import LLMClient
from app.schemas.item import IngestRequest, IngestResponse, ItemRead, ProcessingResultRead
from app.services.ingest import IngestService

router = APIRouter(tags=["ingest"], dependencies=[Depends(require_api_key)])


def get_llm(request: Request) -> LLMClient:
    return request.app.state.llm


@router.post("/ingest/{slug}", response_model=IngestResponse, status_code=status.HTTP_201_CREATED)
async def ingest(
    slug: str,
    payload: IngestRequest,
    response: Response,
    session: AsyncSession = Depends(get_session),
    llm: LLMClient = Depends(get_llm),
    settings: Settings = Depends(get_settings),
) -> IngestResponse:
    outcome = await IngestService(session, llm, settings).ingest(slug, payload)
    if outcome.duplicate:
        response.status_code = status.HTTP_200_OK
    return IngestResponse(
        item=ItemRead.model_validate(outcome.item),
        result=ProcessingResultRead.model_validate(outcome.result) if outcome.result else None,
        duplicate=outcome.duplicate,
    )