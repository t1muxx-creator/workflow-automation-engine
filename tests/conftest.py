import os

# До любых импортов приложения: тесты работают только с тестовой БД
os.environ["POSTGRES_DB"] = "workflow_engine_test"
os.environ["MOCK_LLM"] = "true"
os.environ["APP_ENV"] = "test"
os.environ["ALLOW_PRIVATE_WEBHOOKS"] = "false"

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.db.session import get_session
from app.integrations.llm.mock import MockLLMClient
from app.integrations.telegram.notifier import TelegramNotifier
from app.integrations.webhook import WebhookClient
from app.main import create_app
from app.services.approval import ApprovalService
from app.services.delivery import DeliveryService

settings = get_settings()
assert settings.POSTGRES_DB.endswith("_test"), "Refusing to run tests on a non-test database"


@pytest_asyncio.fixture
async def engine():
    eng = create_async_engine(settings.database_url, poolclass=NullPool)
    async with eng.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE delivery_logs, processing_results, incoming_items, "
                "workflow_configs CASCADE"
            )
        )
    yield eng
    await eng.dispose()


@pytest.fixture
def session_factory(engine):
    return async_sessionmaker(engine, expire_on_commit=False, autoflush=False)


@pytest.fixture
def auth() -> dict[str, str]:
    return {"X-API-Key": settings.API_KEY.get_secret_value()}


@pytest.fixture
def webhook_requests() -> list[httpx.Request]:
    """Все исходящие вебхуки, которые «получила CRM»."""
    return []


@pytest.fixture
def webhook_status() -> dict[str, int]:
    """Код ответа «CRM»; тест может менять его на лету."""
    return {"code": 200}


@pytest_asyncio.fixture
async def app(session_factory, webhook_requests, webhook_status):
    application = create_app()

    async def override_session():
        async with session_factory() as session:
            yield session

    def crm_handler(request: httpx.Request) -> httpx.Response:
        webhook_requests.append(request)
        return httpx.Response(webhook_status["code"], json={"ok": True})

    application.dependency_overrides[get_session] = override_session
    # lifespan в тестах не запускается: зависимости собираем вручную, сеть и Telegram выключены
    application.state.llm = MockLLMClient()
    application.state.webhook = WebhookClient(
        timeout=5,
        max_attempts=2,
        backoff_base=0.01,
        allow_private=True,
        http=httpx.AsyncClient(transport=httpx.MockTransport(crm_handler)),
    )
    application.state.delivery = DeliveryService(session_factory, application.state.webhook)
    application.state.notifier = TelegramNotifier(None, None)
    application.state.approval = ApprovalService(session_factory, application.state.notifier)
    yield application
    await application.state.webhook.aclose()


@pytest_asyncio.fixture
async def client(app):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest_asyncio.fixture
async def make_workflow(client, auth):
    async def _make(**overrides):
        payload = {
            "slug": "leads-test",
            "name": "Тестовые заявки",
            "system_prompt": "Извлеки данные из заявки.",
            "extraction_schema": {"name": "string", "contact": "string"},
            **overrides,
        }
        r = await client.post("/workflows", json=payload, headers=auth)
        assert r.status_code == 201, r.text
        return r.json()

    return _make