"""PostgreSQL connection and tenant-scoped transaction helpers."""
from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from .config import settings


def build_engine(database_url: str | None = None) -> Engine:
    url = database_url or settings.database_url
    if not url:
        raise RuntimeError("DATABASE_URL is required; configure the non-owner app_runtime role")
    return create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=10, future=True)


engine = build_engine() if settings.database_url else None


@contextmanager
def tenant_transaction(tenant_id: str, db_engine: Engine | None = None) -> Iterator:
    """Set tenant context transaction-locally; it resets automatically on commit/rollback."""
    if not tenant_id:
        raise ValueError("tenant_id is required")
    active_engine = db_engine or engine
    if active_engine is None:
        raise RuntimeError("PostgreSQL is not configured")
    with active_engine.begin() as connection:
        connection.execute(text("SELECT set_config('app.tenant_id', :tenant_id, true)"),
                           {"tenant_id": tenant_id})
        yield connection


def database_ready(db_engine: Engine | None = None) -> bool:
    active_engine = db_engine or engine
    if active_engine is None:
        return False
    with active_engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return True
