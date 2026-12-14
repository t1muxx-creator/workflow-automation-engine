from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import ConflictError, NotFoundError
from app.integrations.llm.base import LLMClient, LLMError, LLMResponse
from app.models import IncomingItem, ItemStatus, ProcessingResult
from app.repositories.item import ItemRepository, ResultRepository
from app.repositories.workflow import WorkflowRepository
from app.schemas.item import IngestRequest
from app.services.extraction import build_request, validate_extraction
from app.services.hashing import content_hash


@dataclass
class IngestOutcome:
    item: IncomingItem
    result: ProcessingResult | None
    duplicate: bool


class IngestService:
    def __init__(self, session: AsyncSession, llm: LLMClient, settings: Settings) -> None:
        self._session = session
        self._llm = llm
        self._settings = settings
        self._workflows = WorkflowRepository(session)
        self._items = ItemRepository(session)
        self._results = ResultRepository(session)

    async def ingest(self, slug: str, payload: IngestRequest) -> IngestOutcome:
        workflow = await self._workflows.get_by_slug(slug)
        if workflow is None:
            raise NotFoundError(f"Workflow '{slug}' not found")
        if not workflow.is_active:
            raise ConflictError(f"Workflow '{slug}' is inactive")

        # Локальные копии: после rollback ORM-объекты протухают (в async это MissingGreenlet)
        workflow_id = workflow.id
        digest = content_hash(payload.content)
        schema = workflow.extraction_schema
        system_prompt = workflow.system_prompt
        model_name = workflow.llm_model
        require_approval = workflow.require_approval

        item = IncomingItem(
            workflow_id=workflow_id,
            content_hash=digest,
            raw_content=payload.content,
            source=payload.source,
            metadata_=payload.metadata,
            status=ItemStatus.PROCESSING.value,
        )
        try:
            await self._items.add(item)
            await self._session.commit()  # заявка зафиксирована ДО вызова LLM
        except IntegrityError:
            await self._session.rollback()
            existing = await self._items.get_by_hash(workflow_id, digest)
            if existing is None:
                raise ConflictError("Concurrent ingest conflict, retry")
            last = await self._results.latest_for_item(existing.id)
            return IngestOutcome(item=existing, result=last, duplicate=True)

        request = build_request(system_prompt, schema, payload.content, model_name)
        response: LLMResponse | None = None
        data: dict | None = None
        error: str | None = None
        try:
            response = await self._llm.extract(request)
            data = validate_extraction(schema, response.data)
        except LLMError as exc:
            error = f"{type(exc).__name__}: {exc}"

        result = ProcessingResult(
            item_id=item.id,
            extracted_data=data,
            error=error,
            llm_provider=response.provider if response else self._provider_name(),
            llm_model=response.model if response else (model_name or self._settings.LLM_DEFAULT_MODEL),
            is_mock=response.is_mock if response else self._settings.MOCK_LLM,
            prompt_tokens=response.prompt_tokens if response else 0,
            completion_tokens=response.completion_tokens if response else 0,
            latency_ms=response.latency_ms if response else None,
            attempts=response.attempts if response else 1,
        )
        await self._results.add(result)

        if error:
            item.status = ItemStatus.FAILED.value
        elif require_approval:
            item.status = ItemStatus.PENDING_APPROVAL.value
        else:
            item.status = ItemStatus.APPROVED.value  # готово к доставке (Этап 4)
        await self._items.refresh(item)
        await self._session.commit()
        return IngestOutcome(item=item, result=result, duplicate=False)

    def _provider_name(self) -> str:
        return "mock" if self._settings.MOCK_LLM else self._settings.LLM_PROVIDER