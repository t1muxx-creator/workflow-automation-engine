
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import health, ingest, workflows
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers

from app.db.session import engine
from app.integrations.llm.factory import build_llm_client

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.llm = build_llm_client(get_settings())
    yield
    aclose = getattr(app.state.llm, "aclose", None)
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
    return app


app = create_app()