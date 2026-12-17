"""Health endpoints.

- `/health/live`: is the process up? Used by Docker's healthcheck, so the container isn't
  restarted just because Ollama is closed.
- `/health`: are our dependencies (Postgres, Ollama and both models) ready? Returns 503
  with the failing check named when they're not.
"""

import asyncio
import time
from typing import Annotated, Any, Literal

import httpx
import structlog
from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from app.config import Settings
from app.dependencies import get_app_settings, get_engine, get_http_client

log = structlog.get_logger(__name__)

router = APIRouter(tags=["health"])


class CheckResult(BaseModel):
    ok: bool
    latency_ms: float
    detail: str | None = None


class HealthReport(BaseModel):
    status: Literal["ok", "degraded"]
    checks: dict[str, CheckResult]


def _elapsed_ms(start: float) -> float:
    return round((time.perf_counter() - start) * 1000, 1)


async def check_postgres(engine: AsyncEngine, timeout_s: float) -> CheckResult:
    """Run `SELECT 1`. Only the error type is reported, never connection details."""
    start = time.perf_counter()
    try:
        async with asyncio.timeout(timeout_s), engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except (TimeoutError, OSError, SQLAlchemyError) as exc:
        log.warning("health_check_failed", check="postgres", error=type(exc).__name__)
        return CheckResult(ok=False, latency_ms=_elapsed_ms(start), detail=type(exc).__name__)
    return CheckResult(ok=True, latency_ms=_elapsed_ms(start))


def _installed_models(payload: Any) -> set[str]:
    """Ollama's /api/tags returns {"models": [{"name": "qwen2.5:7b", ...}, ...]}."""
    if not isinstance(payload, dict):
        return set()
    models = payload.get("models", [])
    if not isinstance(models, list):
        return set()
    return {m["name"] for m in models if isinstance(m, dict) and isinstance(m.get("name"), str)}


async def check_ollama(
    client: httpx.AsyncClient, base_url: str, required_models: list[str], timeout_s: float
) -> CheckResult:
    """Ollama must be running *and* have both models pulled, or every agent call fails."""
    start = time.perf_counter()
    try:
        response = await client.get(f"{base_url.rstrip('/')}/api/tags", timeout=timeout_s)
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("health_check_failed", check="ollama", error=type(exc).__name__)
        return CheckResult(ok=False, latency_ms=_elapsed_ms(start), detail=type(exc).__name__)

    missing = sorted(set(required_models) - _installed_models(payload))
    if missing:
        detail = f"missing models: {', '.join(missing)}"
        log.warning("health_check_failed", check="ollama", error=detail)
        return CheckResult(ok=False, latency_ms=_elapsed_ms(start), detail=detail)
    return CheckResult(ok=True, latency_ms=_elapsed_ms(start))


@router.get("/health/live")
async def live() -> dict[str, str]:
    return {"status": "alive"}


@router.get(
    "/health",
    response_model=HealthReport,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": HealthReport}},
)
async def health(
    response: Response,
    settings: Annotated[Settings, Depends(get_app_settings)],
    engine: Annotated[AsyncEngine, Depends(get_engine)],
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
) -> HealthReport:
    timeout = settings.health_timeout_s
    postgres, ollama = await asyncio.gather(
        check_postgres(engine, timeout),
        check_ollama(client, settings.ollama_base_url, settings.required_models, timeout),
    )
    checks = {"postgres": postgres, "ollama": ollama}
    healthy = all(c.ok for c in checks.values())
    if not healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthReport(status="ok" if healthy else "degraded", checks=checks)
