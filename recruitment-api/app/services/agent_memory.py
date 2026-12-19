from contextlib import contextmanager
from typing import Iterator
from langgraph.checkpoint.postgres import PostgresSaver
from app.core.config import settings


def _normalize_postgres_url(url: str) -> str:
    """Normalize PostgreSQL connection string for psycopg v3 and PostgresSaver."""
    cleaned = url.strip().strip('"').strip("'")
    if cleaned.startswith("postgresql+psycopg://"):
        return cleaned.replace("postgresql+psycopg://", "postgresql://", 1)
    if cleaned.startswith("postgres://"):
        return cleaned.replace("postgres://", "postgresql://", 1)
    return cleaned


@contextmanager
def get_postgres_checkpointer() -> Iterator[PostgresSaver]:
    """Yield an initialized LangGraph PostgresSaver backed by Supabase PostgreSQL."""
    if not settings.SUPABASE_DB_URL:
        raise ValueError(
            "SUPABASE_DB_URL is missing. Add it to .env and Settings in app/core/config.py."
        )

    conn_string = _normalize_postgres_url(settings.SUPABASE_DB_URL)
    with PostgresSaver.from_conn_string(conn_string) as checkpointer:
        checkpointer.setup()
        yield checkpointer