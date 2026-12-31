from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import inspect
import logging
from pathlib import Path
import time
import uuid
from typing import Any, Dict

from fastapi import FastAPI, Request, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlmodel import select

from app.api import (
    assistant_router,
    citizen_router,
    extensions_router,
    grievances_router,
    intake_router,
    officer_router,
    pages_router,
    public_router,
    radar_router,
    whatsapp_router,
)
from app.api.common import call_maybe_async
from app.config import BASE_DIR, settings
from app.db.models import Grievance
from app.db.session import async_session_factory, init_db
from app.db.vector_store import vector_store
from app.security.rate_limit import RateLimiterMiddleware
from app.workers.event_bus import event_bus
from scripts.seed_database import seed_all
from scripts.train_sla_model import train_and_save

logger = logging.getLogger(__name__)


async def _run_seed_on_boot() -> None:
    sig = inspect.signature(seed_all)
    params = sig.parameters
    if "session" in params or "db" in params:
        async with async_session_factory() as session:
            key = "session" if "session" in params else "db"
            await call_maybe_async(seed_all, **{key: session})
    else:
        await call_maybe_async(seed_all)


async def _init_vector_index() -> None:
    if hasattr(vector_store, "ensure_ready"):
        vector_store.ensure_ready()
    elif hasattr(vector_store, "load_if_exists"):
        vector_store.load_if_exists()

    async with async_session_factory() as session:
        live_rows = list(
            (
                await session.execute(
                    select(Grievance).where(Grievance.data_origin == "LIVE_SUBMISSION")
                )
            )
            .scalars()
            .all()
        )
    if not live_rows:
        return

    existing_ids = set(getattr(vector_store, "doc_ids", []))
    for row in live_rows:
        if row.grievance_id not in existing_ids and hasattr(vector_store, "add_document"):
            vector_store.add_document(
                {
                    "grievance_id": row.grievance_id,
                    "complaint_text": row.complaint_text,
                    "translated_english_text": row.translated_english_text or "",
                    "category_id": row.category_id or "",
                    "category": row.category or "",
                    "subcategory": row.subcategory or "",
                    "department_id": row.department_id or "",
                    "broad_location_taluka": row.broad_location_taluka,
                    "broad_location_locality": row.broad_location_locality,
                    "status": row.status,
                    "resolution_text": row.resolution_text or "",
                    "resolution_actor": row.resolution_actor,
                    "citizen_feedback": row.citizen_feedback,
                    "priority": row.priority,
                    "sla_days": row.sla_days,
                    "sensitive": row.sensitive,
                    "identity_hiding": row.identity_hiding,
                    "submission_date": row.submission_date.isoformat() if row.submission_date else "",
                },
                persist=False,
            )


async def _ensure_sla_model() -> None:
    if not (settings.MODEL_ARTIFACT_DIR / "sla_predictor.joblib").exists():
        await call_maybe_async(train_and_save)
    if (
        not (settings.MODEL_ARTIFACT_DIR / "fraud_scam_model.joblib").exists()
        or not (settings.MODEL_ARTIFACT_DIR / "duplicate_pair_model.joblib").exists()
    ):
        from scripts.train_fraud_duplicate_models import train_and_save_fraud_duplicate_models

        await call_maybe_async(train_and_save_fraud_duplicate_models)
    if not (settings.MODEL_ARTIFACT_DIR / "assistant_qa_model.joblib").exists():
        from scripts.train_assistant_model import train_and_save_assistant_model

        await call_maybe_async(train_and_save_assistant_model)
    else:
        from app.agents.assistant_agent import warm_assistant_model

        warm_assistant_model()
    motion_profile_path = Path(__file__).resolve().parent / "static" / "js" / "niva_motion_profile.json"
    if (
        not (settings.MODEL_ARTIFACT_DIR / "niva_motion_model.joblib").exists()
        or not motion_profile_path.exists()
    ):
        from scripts.train_niva_motion_gpu import train_and_save_niva_motion_model

        await call_maybe_async(train_and_save_niva_motion_model)
    if not (settings.MODEL_ARTIFACT_DIR / "category_router_model.joblib").exists():
        from scripts.train_category_router_gpu import train_and_save_category_router

        await call_maybe_async(train_and_save_category_router)


async def _warm_ai_assets_background() -> None:
    try:
        await _init_vector_index()
    except Exception as exc:
        logger.warning("Background vector index init warning: %s", exc)
    try:
        await _ensure_sla_model()
    except Exception as exc:
        logger.warning("Background SLA model init warning: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize DB, seed civic datasets, load vector RAG index, and train SLA model."""
    t_boot = time.perf_counter()
    print("[boot] init_db starting", flush=True)
    await call_maybe_async(init_db)
    print(f"[boot] init_db ok ({time.perf_counter() - t_boot:.2f}s)", flush=True)
    await _run_seed_on_boot()
    print(f"[boot] seed ok ({time.perf_counter() - t_boot:.2f}s)", flush=True)
    try:
        from app.agents.duplicate_agent import reconcile_live_duplicate_clusters

        async with async_session_factory() as rec_session:
            rec_stats = await reconcile_live_duplicate_clusters(rec_session)
        print(f"[boot] duplicate cluster reconcile ok: {rec_stats}", flush=True)
    except Exception as exc:
        logger.warning("Startup duplicate cluster reconciliation warning: %s", exc)
    bg_task: asyncio.Task[None] | None = None
    if settings.APP_ENV == "production":
        bg_task = asyncio.create_task(_warm_ai_assets_background())
    else:
        await _init_vector_index()
        await _ensure_sla_model()
    try:
        from app.telegram_bot import ensure_bot_ready, is_telegram_configured

        if is_telegram_configured():
            asyncio.create_task(ensure_bot_ready())
    except Exception:
        pass
    print(f"[boot] app ready ({time.perf_counter() - t_boot:.2f}s)", flush=True)
    try:
        yield
    finally:
        if bg_task is not None and not bg_task.done():
            bg_task.cancel()
        await event_bus.shutdown()


_is_prod = settings.APP_ENV == "production"

app = FastAPI(
    title="NewNivaran — Agentic Grievance Redressal API",
    version="3.0.0",
    description="Policy-gated 6-agent public grievance redressal platform for Nanded District.",
    lifespan=lifespan,
    docs_url=None if _is_prod else "/docs",
    redoc_url=None if _is_prod else "/redoc",
    openapi_url=None if _is_prod else "/openapi.json",
)

class _SelectiveGZipMiddleware:
    """Compress responses >= minimum_size while bypassing SSE streams for zero latency."""

    def __init__(self, app: Any, minimum_size: int = 512, compresslevel: int = 4) -> None:
        self.app = app
        self._gzip = GZipMiddleware(
            app,
            minimum_size=minimum_size,
            compresslevel=compresslevel,
        )

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope.get("type") == "http":
            path = scope.get("path", "")
            if "/stream" in path:
                await self.app(scope, receive, send)
                return
            for key, value in scope.get("headers") or ():
                if key == b"accept" and b"text/event-stream" in value:
                    await self.app(scope, receive, send)
                    return
        await self._gzip(scope, receive, send)


_SECURITY_HEADER_DEFAULTS = (
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"strict-origin-when-cross-origin"),
    (b"permissions-policy", b"camera=(self), geolocation=(self), microphone=(self)"),
    (
        b"content-security-policy",
        b"default-src 'self'; "
        b"script-src 'self' 'unsafe-inline' https://cdn.tailwindcss.com; "
        b"style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        b"font-src 'self' https://fonts.gstatic.com; "
        b"img-src 'self' data: blob: https://tile.openstreetmap.org https://*.tile.openstreetmap.org https://*.basemaps.cartocdn.com https://server.arcgisonline.com; "
        b"media-src 'self' blob: data:; "
        b"connect-src 'self'; "
        b"frame-ancestors 'none'; base-uri 'self'; form-action 'self';",
    ),
    (b"x-xss-protection", b"1; mode=block"),
)


class _SecurityHeadersMiddleware:
    """Pure ASGI Zero-Trust header middleware (zero BaseHTTPMiddleware streaming/task overhead)."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")

        async def send_with_headers(message: Dict[str, Any]) -> None:
            if message.get("type") == "http.response.start":
                headers = list(message.get("headers") or ())
                seen = {k.lower() for k, _ in headers}
                for h_name, h_val in _SECURITY_HEADER_DEFAULTS:
                    if h_name not in seen:
                        headers.append((h_name, h_val))
                        seen.add(h_name)
                if b"cache-control" not in seen:
                    if path.startswith(("/static/", "/stitch-assets/", "/api/v1/map/tiles/")):
                        headers.append(
                            (b"cache-control", b"public, max-age=86400, stale-while-revalidate=604800")
                        )
                    elif path.startswith(("/api/", "/officer/", "/citizen/", "/field", "/uploads/")):
                        headers.append((b"cache-control", b"no-store"))
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_headers)


app.add_middleware(_SelectiveGZipMiddleware, minimum_size=512, compresslevel=4)
app.add_middleware(RateLimiterMiddleware)
app.add_middleware(_SecurityHeadersMiddleware)


@app.exception_handler(Exception)
async def global_safe_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Log internal errors securely without leaking stack traces or file paths to clients."""
    req_id = uuid.uuid4().hex[:12]
    logger.exception("Unhandled error [%s] on %s %s: %s", req_id, request.method, request.url.path, exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "request_id": req_id},
    )


STATIC_DIR = BASE_DIR / "app" / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)
settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Include routers (public_router MUST precede grievances_router so /api/grievances/history matches first)
app.include_router(public_router)
app.include_router(assistant_router)
app.include_router(citizen_router)
app.include_router(extensions_router)
app.include_router(intake_router)
app.include_router(grievances_router)
app.include_router(officer_router)
app.include_router(radar_router)
app.include_router(whatsapp_router)
app.include_router(pages_router)


_HEALTH_STITCH_COUNT_CACHE: tuple[float, int] = (0.0, 0)


def _cached_stitch_pages_count() -> int:
    global _HEALTH_STITCH_COUNT_CACHE
    now = time.monotonic()
    ts, cnt = _HEALTH_STITCH_COUNT_CACHE
    if cnt > 0 and (now - ts) < 30.0:
        return cnt
    computed = (
        sum(1 for p in settings.FRONTEND_DIR.glob("*/code.html") if p.stat().st_size > 2000)
        if settings.FRONTEND_DIR.exists()
        else 0
    )
    _HEALTH_STITCH_COUNT_CACHE = (now, computed)
    return computed


@app.get("/favicon.ico", include_in_schema=False)
async def favicon() -> Response:
    """Serve compact inline SVG emblem so browsers never log favicon 404 errors."""
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
        '<rect width="32" height="32" rx="8" fill="#0F766E"/>'
        '<path d="M16 6l8 3.5v6c0 5.3-3.4 10.1-8 11.5-4.6-1.4-8-6.2-8-11.5v-6L16 6z" fill="#fff"/>'
        "</svg>"
    )
    return Response(content=svg, media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})


@app.get("/health", tags=["System"])
@app.get("/healthz", tags=["System"])
async def healthz() -> Dict[str, Any]:
    """Readiness & health check endpoint."""
    db_status = "ok"
    try:
        async with async_session_factory() as session:
            await session.execute(text("SELECT 1"))
    except Exception as exc:
        logger.warning("Healthz DB check failed: %s", exc)
        db_status = "degraded"

    vec_info = (
        vector_store.get_backend_info()
        if hasattr(vector_store, "get_backend_info")
        else {"vector_backend": settings.VECTOR_DB_MODE}
    )

    return {
        "status": "ok" if db_status == "ok" else "degraded",
        "app": settings.APP_NAME,
        "env": settings.APP_ENV,
        "scale_mode": settings.SCALE_MODE,
        "vector_db_mode": settings.VECTOR_DB_MODE,
        "vector_backend": vec_info,
        "database": db_status,
        "frontend_ready": settings.FRONTEND_DIR.exists(),
        "stitch_pages_count": _cached_stitch_pages_count(),
    }
