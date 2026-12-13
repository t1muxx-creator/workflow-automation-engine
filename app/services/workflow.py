from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models import WorkflowConfig
from app.repositories.workflow import WorkflowRepository
from app.schemas.workflow import WorkflowCreate, WorkflowUpdate

# Поля, которым PATCH разрешено присваивать null
_NULLABLE = {"description", "llm_model", "webhook_url", "webhook_secret", "hitl_threshold"}


def _normalize(data: dict) -> dict:
    if data.get("webhook_url") is not None:
        data["webhook_url"] = str(data["webhook_url"])
    return data


class WorkflowService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = WorkflowRepository(session)

    async def create(self, payload: WorkflowCreate) -> WorkflowConfig:
        workflow = WorkflowConfig(**_normalize(payload.model_dump()))
        try:
            await self._repo.add(workflow)
            await self._session.commit()
        except IntegrityError:
            await self._session.rollback()
            raise ConflictError(f"Workflow with slug '{payload.slug}' already exists")
        return workflow

    async def get(self, slug: str) -> WorkflowConfig:
        workflow = await self._repo.get_by_slug(slug)
        if workflow is None:
            raise NotFoundError(f"Workflow '{slug}' not found")
        return workflow

    async def list(self, limit: int, offset: int) -> list[WorkflowConfig]:
        return await self._repo.list(limit, offset)

    async def update(self, slug: str, payload: WorkflowUpdate) -> WorkflowConfig:
        workflow = await self.get(slug)
        data = _normalize(payload.model_dump(exclude_unset=True))
        for key, value in data.items():
            if value is None and key not in _NULLABLE:
                continue
            setattr(workflow, key, value)
        await self._repo.refresh(workflow)
        await self._session.commit()
        return workflow