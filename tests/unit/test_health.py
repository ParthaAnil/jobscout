"""Health checks, tested without a real Ollama or Postgres."""

import asyncio
from collections.abc import Awaitable, Callable
from types import TracebackType
from typing import Any, cast

import httpx
import pytest
import respx
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncEngine

from app import health
from app.health import CheckResult, check_ollama, check_postgres

OLLAMA = "http://ollama.test"
MODELS = ["qwen2.5:7b", "llama3.2:3b"]

# ---- /health route: replace both checks, test only the route's own logic ----


def fake_check(ok: bool, detail: str | None = None) -> Callable[..., Awaitable[CheckResult]]:
    async def _check(*_args: object) -> CheckResult:
        return CheckResult(ok=ok, latency_ms=1.0, detail=detail)

    return _check


def test_health_ok_when_all_checks_pass(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(health, "check_postgres", fake_check(ok=True))
    monkeypatch.setattr(health, "check_ollama", fake_check(ok=True))

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_health_503_names_the_failing_check(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(health, "check_postgres", fake_check(ok=True))
    monkeypatch.setattr(health, "check_ollama", fake_check(ok=False, detail="ConnectError"))

    response = client.get("/health")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["checks"]["postgres"]["ok"] is True
    assert body["checks"]["ollama"] == {"ok": False, "latency_ms": 1.0, "detail": "ConnectError"}


# ---- Ollama check: the real function runs, respx fakes Ollama's replies ----


@respx.mock
async def test_ollama_ok_when_both_models_installed() -> None:
    respx.get(f"{OLLAMA}/api/tags").mock(
        return_value=httpx.Response(
            200, json={"models": [{"name": "qwen2.5:7b"}, {"name": "llama3.2:3b"}]}
        )
    )
    async with httpx.AsyncClient() as client:
        result = await check_ollama(client, OLLAMA, MODELS, timeout_s=1.0)
    assert result.ok


@respx.mock
async def test_ollama_reports_missing_model() -> None:
    respx.get(f"{OLLAMA}/api/tags").mock(
        return_value=httpx.Response(200, json={"models": [{"name": "qwen2.5:7b"}]})
    )
    async with httpx.AsyncClient() as client:
        result = await check_ollama(client, OLLAMA, MODELS, timeout_s=1.0)
    assert not result.ok
    assert result.detail == "missing models: llama3.2:3b"


@respx.mock
async def test_ollama_not_running() -> None:
    respx.get(f"{OLLAMA}/api/tags").mock(side_effect=httpx.ConnectError("refused"))
    async with httpx.AsyncClient() as client:
        result = await check_ollama(client, OLLAMA, MODELS, timeout_s=1.0)
    assert not result.ok
    assert result.detail == "ConnectError"


@respx.mock
async def test_ollama_server_error() -> None:
    respx.get(f"{OLLAMA}/api/tags").mock(return_value=httpx.Response(500))
    async with httpx.AsyncClient() as client:
        result = await check_ollama(client, OLLAMA, MODELS, timeout_s=1.0)
    assert not result.ok
    assert result.detail == "HTTPStatusError"


@pytest.mark.parametrize("payload", [["nonsense"], {"models": "not-a-list"}])
@respx.mock
async def test_ollama_unexpected_payload_means_no_models(payload: Any) -> None:
    respx.get(f"{OLLAMA}/api/tags").mock(return_value=httpx.Response(200, json=payload))
    async with httpx.AsyncClient() as client:
        result = await check_ollama(client, OLLAMA, MODELS, timeout_s=1.0)
    assert not result.ok


# ---- Postgres check: a fake engine that behaves like a real one ----


class FakeEngine:
    """Has just what check_postgres uses: connect(), async with, and execute()."""

    def __init__(self, error: Exception | None = None, delay_s: float = 0.0) -> None:
        self.error = error
        self.delay_s = delay_s

    def connect(self) -> "FakeEngine":
        return self

    async def __aenter__(self) -> "FakeEngine":
        await asyncio.sleep(self.delay_s)
        if self.error is not None:
            raise self.error
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        return None

    async def execute(self, _statement: object) -> None:
        return None


def fake_engine(error: Exception | None = None, delay_s: float = 0.0) -> AsyncEngine:
    return cast(AsyncEngine, FakeEngine(error, delay_s))


async def test_postgres_ok() -> None:
    result = await check_postgres(fake_engine(), timeout_s=1.0)
    assert result.ok


async def test_postgres_error_reports_type_only() -> None:
    error = ConnectionRefusedError("host=db.internal user=jobscout")
    result = await check_postgres(fake_engine(error=error), timeout_s=1.0)
    assert not result.ok
    assert result.detail == "ConnectionRefusedError"
    assert "db.internal" not in result.model_dump_json()


async def test_postgres_times_out_instead_of_hanging() -> None:
    result = await check_postgres(fake_engine(delay_s=5.0), timeout_s=0.05)
    assert not result.ok
    assert result.detail == "TimeoutError"
