"""FastAPI application factory.

Run with `uvicorn app.main:create_app --factory`. A factory, rather than a module-level
`app`, means importing this file never reads the environment, so tests can build an app
with their own settings.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import structlog
from fastapi import APIRouter, Depends, FastAPI

from app import __version__
from app.config import Settings, get_settings, load_search_config
from app.db.session import create_engine
from app.health import router as health_router
from app.observability.logging import configure_logging
from app.security import require_api_key

log = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Create shared resources once at startup and close them cleanly at shutdown."""
    settings: Settings = app.state.settings
    configure_logging(settings.log_level)
    app.state.search_config = load_search_config(settings.search_config_path)
    app.state.engine = create_engine(settings)
    app.state.http = httpx.AsyncClient(timeout=settings.health_timeout_s)
    log.info("api_started", environment=settings.environment, version=__version__)
    try:
        yield
    finally:
        await app.state.http.aclose()
        await app.state.engine.dispose()
        log.info("api_stopped")


v1 = APIRouter(prefix="/v1", dependencies=[Depends(require_api_key)])


@v1.get("/version")
async def version() -> dict[str, str]:
    """A protected route that proves the API-key check works. Real routes arrive in Step 10."""
    return {"name": "jobscout", "version": __version__}


def create_app(settings: Settings | None = None) -> FastAPI:
    app = FastAPI(title="JobScout API", version=__version__, lifespan=lifespan)
    app.state.settings = settings or get_settings()
    app.include_router(health_router)
    app.include_router(v1)
    return app
