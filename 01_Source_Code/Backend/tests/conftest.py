from __future__ import annotations

import asyncio
import gc
import os
from pathlib import Path
import shutil
import sys
import tempfile

import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlmodel import SQLModel
from sqlmodel.ext.asyncio.session import AsyncSession

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Configure deterministic offline test defaults BEFORE importing app modules.
_BOOTSTRAP_DIR = Path(tempfile.mkdtemp(prefix="nn_bootstrap_"))
os.environ.setdefault("APP_ENV", "demo")
os.environ.setdefault("SCALE_MODE", "demo")
os.environ["ALLOW_DEMO_LOGIN"] = "true"
os.environ["OFFICER_BOOTSTRAP_PASSWORD"] = "TestSuiteOfficerPass!2026"
os.environ["OFFICER_ACCOUNT_PASSWORDS_JSON"] = ""
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{(_BOOTSTRAP_DIR / 'bootstrap.db').as_posix()}"
os.environ["RATE_LIMIT_PER_MINUTE"] = "10000"
os.environ["GEMINI_API_KEY"] = ""
os.environ["GROQ_API_KEY"] = ""
os.environ["LANGFUSE_PUBLIC_KEY"] = ""
os.environ["LANGFUSE_SECRET_KEY"] = ""
os.environ["WEBHOOK_BASE_URL"] = ""

from app.config import settings  # noqa: E402
from app.db import models as _models  # noqa: E402, F401
from app.db import session as db_session  # noqa: E402
from app.db.cache import cache  # noqa: E402
from app.db.vector_store import vector_store  # noqa: E402
import app.main as app_main  # noqa: E402
import app.workers.tasks as worker_tasks  # noqa: E402
import scripts.seed_database as seed_mod  # noqa: E402


async def _create_and_seed_template(tmpl_db_path: Path) -> None:
    tmpl_url = f"sqlite+aiosqlite:///{tmpl_db_path.as_posix()}"
    tmpl_engine = create_async_engine(
        tmpl_url,
        echo=False,
        future=True,
        connect_args={"check_same_thread": False},
    )
    tmpl_factory = async_sessionmaker(
        tmpl_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    orig_url = settings.DATABASE_URL
    orig_engine = db_session.engine
    orig_factory = db_session.async_session_factory
    orig_seed_factory = seed_mod.async_session_factory

    settings.DATABASE_URL = tmpl_url
    db_session.engine = tmpl_engine
    db_session.async_session_factory = tmpl_factory
    seed_mod.async_session_factory = tmpl_factory

    try:
        async with tmpl_engine.begin() as conn:
            await conn.run_sync(SQLModel.metadata.create_all)
        await seed_mod.seed_all()
        vector_store.ensure_ready()
    finally:
        await tmpl_engine.dispose()
        settings.DATABASE_URL = orig_url
        db_session.engine = orig_engine
        db_session.async_session_factory = orig_factory
        seed_mod.async_session_factory = orig_seed_factory


@pytest.fixture(scope="session")
def seeded_template_db(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Seed one template SQLite DB once per test session, then copy per test for speed & isolation."""
    tmpl_dir = tmp_path_factory.mktemp("seed_template")
    tmpl_db = tmpl_dir / "template_newnivaran.db"
    asyncio.run(_create_and_seed_template(tmpl_db))
    gc.collect()
    return tmpl_db


@pytest_asyncio.fixture
async def isolated_db(tmp_path: Path, seeded_template_db: Path):
    """Provide an isolated temporary SQLite WAL database copied from the seeded template."""
    db_file = tmp_path / "test_newnivaran.db"
    shutil.copy2(seeded_template_db, db_file)

    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    test_url = f"sqlite+aiosqlite:///{db_file.as_posix()}"
    test_engine = create_async_engine(
        test_url,
        echo=False,
        future=True,
        connect_args={"check_same_thread": False},
    )
    test_session_factory = async_sessionmaker(
        test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    orig_url = settings.DATABASE_URL
    orig_upload_dir = settings.UPLOAD_DIR
    orig_engine = db_session.engine
    orig_factory = db_session.async_session_factory
    orig_main_factory = app_main.async_session_factory
    orig_worker_factory = worker_tasks.async_session_factory
    orig_seed_factory = seed_mod.async_session_factory

    settings.DATABASE_URL = test_url
    settings.UPLOAD_DIR = upload_dir
    db_session.engine = test_engine
    db_session.async_session_factory = test_session_factory
    app_main.async_session_factory = test_session_factory
    worker_tasks.async_session_factory = test_session_factory
    seed_mod.async_session_factory = test_session_factory

    # Clear shared in-memory cache buckets for clean test isolation
    cache._kv.clear()
    cache._h3_index.clear()

    try:
        yield test_session_factory
    finally:
        await test_engine.dispose()
        settings.DATABASE_URL = orig_url
        settings.UPLOAD_DIR = orig_upload_dir
        db_session.engine = orig_engine
        db_session.async_session_factory = orig_factory
        app_main.async_session_factory = orig_main_factory
        worker_tasks.async_session_factory = orig_worker_factory
        seed_mod.async_session_factory = orig_seed_factory


@pytest_asyncio.fixture
async def db_session_fixture(isolated_db):
    """Yield an async DB session bound to the isolated temp database."""
    async with isolated_db() as session:
        yield session


@pytest_asyncio.fixture
async def async_client(isolated_db):
    """Provide an httpx.AsyncClient wired via ASGITransport against the isolated DB."""
    transport = httpx.ASGITransport(app=app_main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
