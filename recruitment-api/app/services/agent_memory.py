from contextlib import asynccontextmanager, contextmanager
from typing import AsyncIterator, Iterator
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from app.core.config import settings


def _normalize_postgres_url(url: str) -> str:
    """Normalize PostgreSQL connection string for psycopg v3 and LangGraph savers."""
    cleaned = url.strip().strip('"').strip("'")
    if cleaned.startswith("postgresql+psycopg://"):
        return cleaned.replace("postgresql+psycopg://", "postgresql://", 1)
    if cleaned.startswith("postgres://"):
        return cleaned.replace("postgres://", "postgresql://", 1)
    return cleaned


def _require_supabase_url() -> str:
    if not settings.SUPABASE_DB_URL:
        raise ValueError(
            "SUPABASE_DB_URL is missing. Add it to .env and Settings in app/core/config.py."
        )
    return _normalize_postgres_url(settings.SUPABASE_DB_URL)


@contextmanager
def get_postgres_checkpointer() -> Iterator[PostgresSaver]:
    """Sync checkpointer for CLI scripts/tests."""
    conn_string = _require_supabase_url()
    with PostgresSaver.from_conn_string(conn_string) as checkpointer:
        checkpointer.setup()
        yield checkpointer


@asynccontextmanager
async def get_async_postgres_checkpointer() -> AsyncIterator[AsyncPostgresSaver]:
    """Async checkpointer for FastAPI / LangGraph ainvoke."""
    conn_string = _require_supabase_url()
    async with AsyncPostgresSaver.from_conn_string(conn_string) as checkpointer:
        await checkpointer.setup()
        yield checkpointer