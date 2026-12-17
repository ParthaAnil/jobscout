"""Shared fixtures. pytest finds this file automatically."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.helpers import make_settings


@pytest.fixture
def settings() -> Settings:
    return make_settings()


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    """The real app, with fake settings, driven in-process: no server, no port."""
    with TestClient(create_app(settings)) as test_client:
        yield test_client
