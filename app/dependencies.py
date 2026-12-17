"""Typed accessors for the shared objects the app creates at startup.

FastAPI keeps them on `app.state`, which is untyped; these functions give routes typed
handles and are the single place to swap in fakes for tests.
"""

from typing import cast

import httpx
from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncEngine

from app.config import SearchConfig, Settings


def get_app_settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


def get_search_config(request: Request) -> SearchConfig:
    return cast(SearchConfig, request.app.state.search_config)


def get_engine(request: Request) -> AsyncEngine:
    return cast(AsyncEngine, request.app.state.engine)


def get_http_client(request: Request) -> httpx.AsyncClient:
    return cast(httpx.AsyncClient, request.app.state.http)
