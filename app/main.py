import asyncio
import contextlib

from app.integrations.telegram.handlers import build_dispatcher, start_polling_task
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import health, ingest, items, stats, workflows
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers

from app.db.session import SessionFactory, engine
from app.integrations.webhook import WebhookClient
from app.services.delivery import DeliveryService
from app.services.maintenance import sweep_stuck_items
from app.integrations.llm.factory import build_llm_client
from app.integrations.telegram.notifier import build_notifier
from app.services.approval import ApprovalService

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    app.state.llm = build_llm_client(settings)
    app.state.webhook = WebhookClient(
        timeout=settings.WEBHOOK_TIMEOUT_SECONDS,
        max_attempts=settings.WEBHOOK_MAX_ATTEMPTS,
        backoff_base=settings.WEBHOOK_BACKOFF_BASE_SECONDS,
        allow_private=settings.ALLOW_PRIVATE_WEBHOOKS,
    )
    app.state.delivery = DeliveryService(SessionFactory, app.state.webhook)
    app.state.notifier = build_notifier(settings)
    app.state.approval = ApprovalService(SessionFactory, app.state.notifier)
    await sweep_stuck_items(SessionFactory, settings.STUCK_ITEM_TIMEOUT_MINUTES)

    polling_task = None
    if app.state.notifier.enabled:
        dispatcher = build_dispatcher(
            settings.TELEGRAM_MANAGER_CHAT_ID, app.state.approval, app.state.delivery
        )
        polling_task = start_polling_task(dispatcher, app.state.notifier.bot)

    yield

    if polling_task is not None:
        polling_task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await polling_task
    for client in (app.state.llm, app.state.webhook, app.state.notifier):
        aclose = getattr(client, "aclose", None)
        if aclose:
            await aclose()
    await engine.dispose()

def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.APP_NAME, version="0.1.0", lifespan=lifespan)
    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(workflows.router)
    app.include_router(ingest.router)
    app.include_router(items.router)
    app.include_router(stats.router)
    return app


app = create_app()