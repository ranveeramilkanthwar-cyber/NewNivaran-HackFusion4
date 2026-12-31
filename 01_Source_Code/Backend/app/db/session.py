"""Async SQLAlchemy/SQLModel engine, SQLite WAL pragmas, and session dependency."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import weakref

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session as SyncSession
from sqlalchemy.pool import NullPool
from sqlmodel import SQLModel
from sqlmodel.ext.asyncio.session import AsyncSession
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from app.config import settings
from app.db import models as _models  # noqa: F401  Ensure all SQLModel tables register metadata.


def _normalize_db_url(raw_url: str) -> tuple[str, dict]:
    """Normalize SQLite/Postgres URLs (including Railway postgres:// & Supabase pooler) cleanly."""
    url = (raw_url or "").strip()
    if url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://") :]

    if url.startswith("sqlite"):
        return url, {"check_same_thread": False}

    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    query_pairs = parse_qsl(parsed.query, keep_blank_values=True)
    sslmode = ""
    filtered_pairs = []
    for k, v in query_pairs:
        if k.lower() == "sslmode":
            sslmode = v.lower()
            continue
        filtered_pairs.append((k, v))
    clean_url = urlunparse(parsed._replace(query=urlencode(filtered_pairs)))

    connect_args: dict = {}
    is_internal = host.endswith(".railway.internal") or host in {"localhost", "127.0.0.1", "postgres"}
    if sslmode in {"disable", "allow"}:
        pass
    elif sslmode in {"require", "verify-ca", "verify-full"} or not is_internal:
        connect_args["ssl"] = "require"

    if "asyncpg" in clean_url:
        # Supavisor / PgBouncer transaction & session pooler safe defaults
        connect_args["statement_cache_size"] = 0
    return clean_url, connect_args


_db_url, _connect_args = _normalize_db_url(settings.DATABASE_URL)
_is_sqlite = _db_url.startswith("sqlite")
if _is_sqlite:
    _pool_kwargs: dict = {} if ":memory:" in _db_url else {"poolclass": NullPool}
else:
    _pool_kwargs = {
        "pool_pre_ping": True,
        "pool_size": settings.DB_POOL_SIZE,
        "max_overflow": settings.DB_MAX_OVERFLOW,
        "pool_timeout": 15,
        "pool_recycle": 1800,
    }

engine = create_async_engine(
    _db_url,
    echo=False,
    future=True,
    connect_args=_connect_args,
    **_pool_kwargs,
)

if _is_sqlite:

    @event.listens_for(engine.sync_engine, "connect")
    def _configure_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA synchronous=NORMAL;")
        cursor.execute("PRAGMA busy_timeout=30000;")
        cursor.execute("PRAGMA temp_store=MEMORY;")
        cursor.execute("PRAGMA cache_size=-32000;")
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()


_SQLITE_WRITE_LOCKS: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Lock] = weakref.WeakKeyDictionary()


@asynccontextmanager
async def sqlite_write_lock() -> AsyncIterator[None]:
    """Serialize concurrent write transactions on SQLite (no-op on PostgreSQL)."""
    if not _is_sqlite:
        yield
        return
    loop = asyncio.get_running_loop()
    lock = _SQLITE_WRITE_LOCKS.get(loop)
    if lock is None:
        lock = asyncio.Lock()
        _SQLITE_WRITE_LOCKS[loop] = lock
    async with lock:
        yield


async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


@event.listens_for(SyncSession, "before_flush")
def _ensure_utc_datetimes(session, _flush_context, _instances) -> None:
    """Attach UTC tzinfo to naive datetimes (e.g., models.utcnow) required by SQLModel UTCDateTime."""
    for obj in (*session.new, *session.dirty):
        if not isinstance(obj, SQLModel):
            continue
        for field_name in type(obj).model_fields:
            val = getattr(obj, field_name, None)
            if isinstance(val, datetime) and val.utcoffset() is None:
                setattr(obj, field_name, val.replace(tzinfo=timezone.utc))


def _pg_table_columns(sync_conn, table_name: str) -> dict[str, int | None]:
    """Read existing PostgreSQL columns via read-only information_schema (zero table locks)."""
    rows = sync_conn.execute(
        text(
            "SELECT column_name, character_maximum_length "
            "FROM information_schema.columns "
            "WHERE table_schema = current_schema() AND table_name = :tbl"
        ),
        {"tbl": table_name},
    ).fetchall()
    return {str(r[0]): (int(r[1]) if r[1] is not None else None) for r in rows}


def _ensure_work_order_columns(sync_conn) -> None:
    """Safely add Field Worker sync columns to existing work_orders tables (SQLite & Postgres)."""
    cols_to_add = [
        ("assigned_worker_id", "VARCHAR(64)", "TEXT"),
        ("assigned_worker_name", "VARCHAR(160)", "TEXT"),
        ("work_status", "VARCHAR(32) DEFAULT 'ASSIGNED'", "TEXT DEFAULT 'ASSIGNED'"),
        ("field_notes", "TEXT", "TEXT"),
        ("updated_at", "TIMESTAMPTZ", "TIMESTAMP"),
    ]
    if _is_sqlite:
        existing = {
            row[1]
            for row in sync_conn.execute(text("PRAGMA table_info(work_orders)")).fetchall()
        }
        for col, _, sqlite_type in cols_to_add:
            if col not in existing:
                sync_conn.execute(text(f"ALTER TABLE work_orders ADD COLUMN {col} {sqlite_type}"))
    else:
        existing_pg = _pg_table_columns(sync_conn, "work_orders")
        for col, pg_type, _ in cols_to_add:
            if col not in existing_pg:
                sync_conn.execute(text(f"ALTER TABLE work_orders ADD COLUMN IF NOT EXISTS {col} {pg_type}"))


def _ensure_v4_extension_columns(sync_conn) -> None:
    """Safely add NewNivaran v4.0 columns to existing categories & grievances tables (lock-free when up to date)."""
    table_cols = {
        "categories": [
            ("required_fields", "TEXT DEFAULT ''", "TEXT DEFAULT ''"),
            ("evidence_mode", "VARCHAR(32) DEFAULT 'standard'", "TEXT DEFAULT 'standard'"),
            ("escalation_hours", "VARCHAR(32) DEFAULT '24|12'", "TEXT DEFAULT '24|12'"),
        ],
        "grievances": [
            ("policy_version", "VARCHAR(16) DEFAULT 'V1'", "TEXT DEFAULT 'V1'"),
            ("original_sla_due_at", "TIMESTAMPTZ", "TIMESTAMP"),
            ("field_answers_json", "TEXT DEFAULT '{}'", "TEXT DEFAULT '{}'"),
            ("missing_fields_json", "TEXT DEFAULT '[]'", "TEXT DEFAULT '[]'"),
            ("evidence_mode", "VARCHAR(32) DEFAULT 'standard'", "TEXT DEFAULT 'standard'"),
            ("escalation_level", "VARCHAR(36) DEFAULT 'L1_DUTY_OFFICER'", "TEXT DEFAULT 'L1_DUTY_OFFICER'"),
            ("active_level_due_at", "TIMESTAMPTZ", "TIMESTAMP"),
            ("human_intervention_flagged", "BOOLEAN DEFAULT FALSE", "INTEGER DEFAULT 0"),
            ("adversarial_events_json", "TEXT DEFAULT '[]'", "TEXT DEFAULT '[]'"),
            ("forensic_report_json", "TEXT", "TEXT"),
        ],
    }
    for tbl, cols in table_cols.items():
        if _is_sqlite:
            existing = {row[1] for row in sync_conn.execute(text(f"PRAGMA table_info({tbl})")).fetchall()}
            for col, _, sqlite_type in cols:
                if col not in existing:
                    sync_conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN {col} {sqlite_type}"))
        else:
            existing_pg = _pg_table_columns(sync_conn, tbl)
            for col, pg_type, _ in cols:
                if col not in existing_pg:
                    sync_conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN IF NOT EXISTS {col} {pg_type}"))
    if not _is_sqlite:
        pvl_cols = _pg_table_columns(sync_conn, "policy_version_logs")
        ver_len = pvl_cols.get("version")
        if ver_len is not None and ver_len < 64:
            try:
                with sync_conn.begin_nested():
                    sync_conn.execute(text("ALTER TABLE policy_version_logs ALTER COLUMN version TYPE VARCHAR(64)"))
            except Exception:
                pass


def _ensure_scalability_indexes(sync_conn) -> None:
    """Create non-destructive composite/filter indexes on existing tables (skips existing PG indexes lock-free)."""
    named_statements = [
        ("ix_grievances_data_origin", "CREATE INDEX IF NOT EXISTS ix_grievances_data_origin ON grievances (data_origin)"),
        ("ix_grievances_ai_auto_closed", "CREATE INDEX IF NOT EXISTS ix_grievances_ai_auto_closed ON grievances (ai_auto_closed)"),
        ("ix_grievances_escalation_level", "CREATE INDEX IF NOT EXISTS ix_grievances_escalation_level ON grievances (escalation_level)"),
        ("ix_media_assets_grievance_id", "CREATE INDEX IF NOT EXISTS ix_media_assets_grievance_id ON media_assets (grievance_id)"),
        ("ix_grievance_tasks_gid", "CREATE INDEX IF NOT EXISTS ix_grievance_tasks_gid ON grievance_tasks (grievance_id)"),
        ("ix_local_rules_lookup", "CREATE INDEX IF NOT EXISTS ix_local_rules_lookup ON local_rules (version, category_id, taluka)"),
    ]
    existing_pg_idx: set[str] = set()
    if not _is_sqlite:
        rows = sync_conn.execute(
            text("SELECT indexname FROM pg_indexes WHERE schemaname = current_schema()")
        ).fetchall()
        existing_pg_idx = {str(r[0]) for r in rows}
    for idx_name, sql in named_statements:
        if not _is_sqlite and idx_name in existing_pg_idx:
            continue
        sync_conn.execute(text(sql))


async def init_db() -> None:
    """Create database tables and ensure forward-compatible columns/indexes exist."""
    async with engine.begin() as conn:
        if not _is_sqlite:
            await conn.execute(text("SET LOCAL lock_timeout = '5s'"))
        await conn.run_sync(SQLModel.metadata.create_all)
        await conn.run_sync(_ensure_work_order_columns)
        await conn.run_sync(_ensure_v4_extension_columns)
        await conn.run_sync(_ensure_scalability_indexes)


async def get_session() -> AsyncIterator[AsyncSession]:
    """Yield an async database session for FastAPI dependency injection."""
    async with async_session_factory() as session:
        yield session
