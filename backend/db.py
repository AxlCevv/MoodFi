from typing import Any
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from config import get_settings


_pool: ConnectionPool | None = None


def get_pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        settings = get_settings()
        if not settings.database_url:
            raise RuntimeError("DATABASE_URL no está configurada.")
        _pool = ConnectionPool(
            conninfo=settings.psycopg_database_url,
            min_size=1,
            max_size=10,
            kwargs={
                "autocommit": True,
                "row_factory": dict_row,
                "prepare_threshold": 0,
            },
        )
    return _pool


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


def ensure_app_tables() -> None:
    pool = get_pool()
    with pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS moodify_threads (
                    thread_id TEXT PRIMARY KEY,
                    user_id UUID NOT NULL,
                    title TEXT NOT NULL DEFAULT 'Nueva conversación',
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_moodify_threads_user_updated
                    ON moodify_threads (user_id, updated_at DESC);
                """
            )


def build_thread_title(message: str) -> str:
    cleaned = " ".join(message.strip().split())
    if not cleaned:
        return "Nueva conversación"
    if len(cleaned) <= 60:
        return cleaned
    return cleaned[:57].rstrip() + "..."


def list_user_threads(user_id: str) -> list[dict[str, Any]]:
    pool = get_pool()
    with pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT thread_id, title, created_at, updated_at
                FROM moodify_threads
                WHERE user_id = %s::uuid
                ORDER BY updated_at DESC;
                """,
                (user_id,),
            )
            rows = cur.fetchall()
    return [
        {
            "thread_id": row["thread_id"],
            "title": row["title"],
            "created_at": row["created_at"].isoformat(),
            "updated_at": row["updated_at"].isoformat(),
        }
        for row in rows
    ]


def get_thread_owner(thread_id: str) -> str | None:
    pool = get_pool()
    with pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT user_id::text AS user_id
                FROM moodify_threads
                WHERE thread_id = %s;
                """,
                (thread_id,),
            )
            row = cur.fetchone()
    if row is None:
        return None
    return str(row["user_id"])


def ensure_user_thread(thread_id: str, user_id: str, first_message: str) -> dict[str, Any]:
    pool = get_pool()
    with pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT thread_id, user_id::text AS user_id, title, created_at, updated_at
                FROM moodify_threads
                WHERE thread_id = %s;
                """,
                (thread_id,),
            )
            existing = cur.fetchone()

            if existing is not None:
                if existing["user_id"] != user_id:
                    raise PermissionError("No tienes permiso para acceder a esta conversación.")
                cur.execute(
                    """
                    UPDATE moodify_threads
                    SET updated_at = NOW()
                    WHERE thread_id = %s
                    RETURNING thread_id, title, created_at, updated_at;
                    """,
                    (thread_id,),
                )
                updated = cur.fetchone()
                return {
                    "thread_id": updated["thread_id"],
                    "title": updated["title"],
                    "created_at": updated["created_at"].isoformat(),
                    "updated_at": updated["updated_at"].isoformat(),
                }

            title = build_thread_title(first_message)
            cur.execute(
                """
                INSERT INTO moodify_threads (thread_id, user_id, title)
                VALUES (%s, %s::uuid, %s)
                RETURNING thread_id, title, created_at, updated_at;
                """,
                (thread_id, user_id, title),
            )
            created = cur.fetchone()
            return {
                "thread_id": created["thread_id"],
                "title": created["title"],
                "created_at": created["created_at"].isoformat(),
                "updated_at": created["updated_at"].isoformat(),
            }
