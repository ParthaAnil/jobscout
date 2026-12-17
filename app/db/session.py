"""Database engine creation. Models and sessions come in Step 2."""

from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.config import Settings


def create_engine(settings: Settings) -> AsyncEngine:
    """One connection pool per process.

    pool_pre_ping tests a pooled connection before handing it out, so a Postgres
    restart doesn't surface as a failed request.
    """
    return create_async_engine(settings.database_url, pool_pre_ping=True, pool_size=5)
