from __future__ import annotations

import gzip
import hashlib
import json
import re
from pathlib import Path
from typing import Dict, Optional, Tuple
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse

from app.config import settings
from app.db.models import CitizenUser, OfficerUser
from app.security.auth import get_optional_citizen, get_optional_officer

router = APIRouter(include_in_schema=False)

# Mapping from Stitch page folder names -> backend route & metadata
STITCH_PAGE_FOLDERS: Dict[str, str] = {
    "intro": "00a_animated_website_intro",
    "citizen_auth": "00_citizen_sign_in_registration",
    "home": "01_landing_quick_action_hub",
    "submit": "02_conversational_voice_text_intake",
    "submit_voice": "02b_live_multilingual_voice_capture",
    "track": "03_live_ticket_tracker_dispute_center",
    "track_dispute": "03b_dispute_evidence_reopen",
    "track_rate": "03c_resolution_feedback_rating",
    "officer_login": "04_officer_secure_sign_in",
    "officer_queue": "05_officer_triage_redressal_queue",
    "officer_case_detail": "06_case_detail_ai_explainability",
    "officer_unmask": "06b_audited_identity_unmask_vault",
    "officer_work_order": "06c_work_order_notification_dispatch",
    "officer_radar": "07_duplicate_clusters_sla_radar",
    "officer_radar_dispatch": "07b_cluster_crew_dispatch",
    "officer_analytics": "08_district_gis_map_global_audit",
    "officer_policy": "08b_category_master_policy_inspector",
    "citizen_grievances": "09_citizen_my_grievances_drafts",
    "citizen_profile": "19_citizen_profile_settings",
    "transparency": "10_public_transparency_dept_directory",
    "officer_settings": "11_officer_profile_webhook_settings",
    "field_login": "12_field_worker_login",
    "field_dashboard": "13_field_worker_dashboard",
    "field_orders": "14_assigned_work_orders",
    "field_order_detail": "15_work_order_details",
    "field_progress": "16_work_progress",
    "field_evidence": "17_field_evidence_upload",
    "field_history": "18_field_work_history",
}

# Exact relative links emitted inside Stitch exported code.html files -> Clean FastAPI routes
STITCH_LINK_REWRITES: Dict[str, str] = {
    "../00a-animated-intro/00a_animated_intro.html": "/intro",
    "../00a_animated_website_intro/code.html": "/intro",
    "../00-citizen-auth/00_citizen_auth.html": "/citizen/auth",
    "../01-landing/01_landing.html": "/home",
    "01_landing.html": "/home",
    "../02-submit-chat/02_submit_chat.html": "/submit",
    "../02b-voice-capture/02b_voice_capture.html": "/submit/voice",
    "../03-track-ticket/03_track_ticket.html": "/track",
    "../03b-dispute-reopen/03b_dispute_reopen.html": "/track/dispute",
    "../03c-rate-resolution/03c_rate_resolution.html": "/track/rate",
    "../04-officer-login/04_officer_login.html": "/officer/login",
    "../05-officer-queue/05_officer_queue.html": "/officer/queue",
    "../06-officer-case-detail/06_officer_case_detail.html": "/officer/cases",
    "../06b-unmask-vault/06b_unmask_vault.html": "/officer/unmask",
    "../06c-work-order-dispatch/06c_work_order_dispatch.html": "/officer/work-orders",
    "../07-clusters-sla/07_clusters_sla.html": "/officer/radar",
    "../07b-cluster-crew-dispatch/07b_cluster_crew_dispatch.html": "/officer/radar/dispatch",
    "../08-analytics-map/08_analytics_map.html": "/officer/analytics",
    "../08b-category-policy-detail/08b_category_policy_detail.html": "/officer/policy",
    "../08b-category-policy-detail/08b_category_policy_inspector.html": "/officer/policy",
    "../09-citizen-history/09_citizen_history.html": "/citizen/grievances",
    "../19-citizen-profile/19_citizen_profile.html": "/profile",
    "../10-public-transparency/10_public_transparency.html": "/transparency",
    "../11-officer-settings/11_officer_settings.html": "/officer/settings",
    "../12-field-worker/12_field_worker.html": "/field",
    "../12-worker-login/12_worker_login.html": "/field/login",
    "../12_field_worker_login/code.html": "/field/login",
    "../13-worker-dashboard/13_worker_dashboard.html": "/field",
    "../13_field_worker_dashboard/code.html": "/field",
    "../14-worker-orders/14_worker_orders.html": "/field/orders",
    "../14_assigned_work_orders/code.html": "/field/orders",
    "../15-worker-order-detail/15_worker_order_detail.html": "/field/order",
    "../15_work_order_details/code.html": "/field/order",
    "../16-worker-progress/16_worker_progress.html": "/field/progress",
    "../16_work_progress/code.html": "/field/progress",
    "../17-worker-evidence/17_worker_evidence.html": "/field/evidence",
    "../17_field_evidence_upload/code.html": "/field/evidence",
    "../18-worker-history/18_worker_history.html": "/field/history",
    "../18_field_work_history/code.html": "/field/history",
}

_SRC_IMAGE_RE = re.compile(r'(["\'])(images/[^"\']+)\1')
_EDITOR_BLOCK_RE = re.compile(
    r"<!--\s*NN_PAGE_EDITOR_START\s*-->.*?<!--\s*NN_PAGE_EDITOR_END\s*-->",
    re.S,
)
_FLOW_BLOCK_RE = re.compile(
    r"<!--\s*NN_FLOW_LINES\s*-->\s*<script>.*?</script>",
    re.S,
)
_MOCK_SYNC_BLOCK_RE = re.compile(
    r"<!--\s*NN_HINGLISH_WORKER_SYNC\s*-->\s*<script>.*?</script>",
    re.S,
)
_FLOW_BTN_RE = re.compile(
    r"<button[^>]*id=[\"']nn-flow-toggle[\"'][^>]*>.*?</button>",
    re.S,
)
_ALLOWED_IMAGE_RE = re.compile(r"^[a-zA-Z0-9._\-]+\.(png|jpe?g|webp)$", re.I)
_SAFE_FOLDER_RE = re.compile(r"^[a-zA-Z0-9._\-]+$")
_SAFE_NEXT_PATH_RE = re.compile(r"^/(submit|submit/voice|track|home|citizen/grievances|transparency|profile)(/[A-Za-z0-9._\-]+)*(\?[A-Za-z0-9._=&%-]*)?(#[A-Za-z0-9._\-]*)?$")
_HTML_MTIME_CACHE: Dict[str, Tuple[int, str]] = {}

_AUTO_A11Y_DOCK = """
<div id="nn-a11y-dock" class="w-full max-w-full mx-auto px-4 sm:px-6 lg:px-8 pt-2 pb-1 flex flex-wrap items-center justify-end gap-1.5 relative z-20">
  <button id="nn-senior-quick" type="button" class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full font-label text-label-sm bg-surface-card text-on-surface border border-outline-strong shadow-sm hover:-translate-y-0.5 active:scale-[0.98]" title="Toggle Senior Citizen Large Text Mode">
    <span class="material-symbols-outlined text-[16px] text-primary" aria-hidden="true">accessibility_new</span>
    <span>A+ Senior</span>
  </button>
  <button id="nn-read-aloud" type="button" class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full font-label text-label-sm bg-surface-card text-on-surface border border-outline-strong shadow-sm hover:-translate-y-0.5 active:scale-[0.98]" title="Read this page aloud">
    <span class="material-symbols-outlined text-[16px] text-primary" aria-hidden="true">volume_up</span>
    <span>Read Aloud</span>
  </button>
</div>
"""


def _resolve_folder_for_key(page_key: str) -> str:
    if page_key in STITCH_PAGE_FOLDERS:
        return STITCH_PAGE_FOLDERS[page_key]
    if _SAFE_FOLDER_RE.match(page_key):
        return page_key
    raise FileNotFoundError(f"Unknown page key: {page_key}")


def _load_rewritten_stitch_html(page_key: str) -> str:
    """Hot-reload Stitch code.html by file mtime so frontend edits apply automatically with zero restart."""
    folder = _resolve_folder_for_key(page_key)
    base = settings.FRONTEND_DIR.resolve()
    html_path = (base / folder / "code.html").resolve()
    if not html_path.is_relative_to(base) or not html_path.exists():
        raise FileNotFoundError(f"Stitch frontend page missing: {html_path}")

    mtime = html_path.stat().st_mtime_ns
    cached = _HTML_MTIME_CACHE.get(folder)
    if cached and cached[0] == mtime:
        return cached[1]

    html = html_path.read_text(encoding="utf-8")
    html = _EDITOR_BLOCK_RE.sub("", html)
    html = _FLOW_BLOCK_RE.sub("", html)
    html = _MOCK_SYNC_BLOCK_RE.sub("", html)
    html = _FLOW_BTN_RE.sub("", html)
    # Normalize Hinglish/Minglish language attribute automatically if new Stitch exports use "hl" or "ml"
    html = (
        html.replace('data-lang="hl"', 'data-lang="hg"')
        .replace('id="lang-hl"', 'id="lang-hg"')
        .replace('data-lang="ml"', 'data-lang="mg"')
        .replace('id="lang-ml"', 'id="lang-mg"')
    )

    # 1. Rewrite Stitch relative image assets (`images/image_1.png` -> `/stitch-assets/<folder>/images/image_1.png`)
    html = _SRC_IMAGE_RE.sub(
        lambda m: f"{m.group(1)}/stitch-assets/{folder}/{m.group(2)}{m.group(1)}",
        html,
    )

    # 2. Rewrite Stitch relative page links (`../02-submit-chat/02_submit_chat.html` -> `/submit`)
    for old_href, new_href in STITCH_LINK_REWRITES.items():
        html = html.replace(old_href, new_href)

    # 3. Auto-link any newly added `../<folder_name>/code.html` -> `/ui/<folder_name>`
    folder_to_route = {
        v: (f"/{k.replace('_', '/')}" if k not in {"intro", "home", "submit", "track", "transparency"} else f"/{k}")
        for k, v in STITCH_PAGE_FOLDERS.items()
    }
    folder_to_route["04_officer_secure_sign_in"] = "/officer/login"
    folder_to_route["06_case_detail_ai_explainability"] = "/officer/cases"
    folder_to_route["06b_audited_identity_unmask_vault"] = "/officer/unmask"
    folder_to_route["06c_work_order_notification_dispatch"] = "/officer/work-orders"
    folder_to_route["08b_category_master_policy_inspector"] = "/officer/policy"
    folder_to_route["07b_cluster_crew_dispatch"] = "/officer/radar/dispatch"
    folder_to_route["12_field_worker_login"] = "/field/login"
    folder_to_route["13_field_worker_dashboard"] = "/field"
    folder_to_route["14_assigned_work_orders"] = "/field/orders"
    folder_to_route["15_work_order_details"] = "/field/order"
    folder_to_route["16_work_progress"] = "/field/progress"
    folder_to_route["17_field_evidence_upload"] = "/field/evidence"
    folder_to_route["18_field_work_history"] = "/field/history"
    folder_to_route["19_citizen_profile_settings"] = "/profile"
    html = re.sub(
        r'\.\./([a-zA-Z0-9_-]+)/code\.html',
        lambda m: folder_to_route.get(m.group(1), f"/ui/{m.group(1)}"),
        html,
    )

    _HTML_MTIME_CACHE[folder] = (mtime, html)
    return html


@router.get("/stitch-assets/{page_folder}/images/{filename}")
async def serve_whitelisted_stitch_image(page_folder: str, filename: str) -> FileResponse:
    """Serve image assets inside any valid Stitch page folder dynamically (never HTML/.md files)."""
    if not _SAFE_FOLDER_RE.match(page_folder) or not _ALLOWED_IMAGE_RE.match(filename):
        raise HTTPException(status_code=404, detail="Asset not found.")

    base = settings.FRONTEND_DIR.resolve()
    target = (base / page_folder / "images" / Path(filename).name).resolve()
    if not target.is_relative_to(base) or not target.exists():
        raise HTTPException(status_code=404, detail="Asset not found.")
    return FileResponse(
        path=str(target),
        headers={"Cache-Control": "public, max-age=3600, stale-while-revalidate=86400"},
    )


_PUBLIC_CACHE_PAGES: set = set()
_PUBLIC_RENDER_CACHE: Dict[str, Tuple[int, str, bytes, str]] = {}
_PRIVATE_RENDER_CACHE: Dict[Tuple[str, bool], Tuple[int, str, bytes]] = {}
_CITIZEN_LEAFLET_PAGES = frozenset(
    {"submit", "submit_voice", "track", "track_dispute", "track_rate", "citizen_grievances"}
)


def _leaflet_head_tag(page_key: str) -> str:
    if page_key in _CITIZEN_LEAFLET_PAGES:
        return '<link rel="stylesheet" href="/static/vendor/leaflet/leaflet.css?v=20261230i">\n'
    return ""


def _leaflet_body_tags(page_key: str) -> str:
    if page_key in _CITIZEN_LEAFLET_PAGES:
        return (
            '<script src="/static/vendor/leaflet/leaflet-global.js?v=20261230i" defer></script>\n'
            '<script src="/static/js/leaflet_live_map.js?v=20261230i" defer></script>\n'
        )
    return ""


def _render_stitch_page(
    page_key: str,
    *,
    officer: Optional[OfficerUser] = None,
    citizen: Optional[CitizenUser] = None,
    grievance_id: str = "",
    request: Optional[Request] = None,
) -> Response:
    try:
        raw_html = _load_rewritten_stitch_html(page_key)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404 if page_key not in STITCH_PAGE_FOLDERS else 503, detail=str(exc)) from exc

    is_public_anon = officer is None and page_key in _PUBLIC_CACHE_PAGES and not grievance_id
    if is_public_anon:
        cached_render = _PUBLIC_RENDER_CACHE.get(page_key)
        raw_id = id(raw_html)
        if cached_render and cached_render[0] == raw_id:
            html, gz_bytes, etag = cached_render[1], cached_render[2], cached_render[3]
        else:
            boot_context = {"page": page_key, "grievance_id": "", "officer": None}
            theme_head = (
                '<link rel="icon" type="image/svg+xml" href="/static/icons/magnifier_case_hand.svg?v=20261227n">\n'
                '<link rel="stylesheet" href="/static/css/modern_themes.css?v=20261231e">\n'
                f"{_leaflet_head_tag(page_key)}"
                '<script>(function(){try{var t=localStorage.getItem("nn_theme");if(t&&t!=="river"){document.documentElement.dataset.nnTheme=t;if(t==="midnight"||t==="emerald-night")document.documentElement.classList.add("dark");}}catch(e){}})();</script>'
            )
            html = (
                raw_html.replace("</head>", f"{theme_head}\n</head>", 1)
                if "</head>" in raw_html
                else f"{theme_head}\n{raw_html}"
            )
            dock_injection = _AUTO_A11Y_DOCK if 'id="nn-senior-quick"' not in html else ""
            if "<main" in html:
                if dock_injection:
                    html = html.replace("<main", f"{dock_injection}\n<main", 1)
                boot_script = (
                    "<script>"
                    f"window.__NEWNIVARAN_CONTEXT__ = {json.dumps(boot_context)};"
                    "</script>\n"
                    '<script src="/static/js/i18n_bundle.js?v=20261227n" defer></script>'
                    '\n                <script src="/static/js/nanded_map.js?v=20261227n" defer></script>\n'
                    '<script src="/static/js/geo_camera.js?v=20261227n" defer></script>\n'
                    f"{_leaflet_body_tags(page_key)}"
                    '<script src="/static/js/stitch_bridge.js?v=20261231e" defer></script>\n'
                    '<script src="/static/js/offline_outbox.js?v=20261230a" defer></script>\n'
                    '<script src="/static/js/extensions_lab.js?v=20261230d" defer></script>\n'
                    '<script src="/static/js/assistant_widget.js?v=20261231e" defer></script>'
                )
            else:
                boot_script = (
                    f"{dock_injection}\n"
                    "<script>"
                    f"window.__NEWNIVARAN_CONTEXT__ = {json.dumps(boot_context)};"
                    "</script>\n"
                    '<script src="/static/js/i18n_bundle.js?v=20261227n" defer></script>'
                    '\n                <script src="/static/js/nanded_map.js?v=20261227n" defer></script>\n'
                    '<script src="/static/js/geo_camera.js?v=20261227n" defer></script>\n'
                    f"{_leaflet_body_tags(page_key)}"
                    '<script src="/static/js/stitch_bridge.js?v=20261231e" defer></script>\n'
                    '<script src="/static/js/offline_outbox.js?v=20261230a" defer></script>\n'
                    '<script src="/static/js/extensions_lab.js?v=20261230d" defer></script>\n'
                    '<script src="/static/js/assistant_widget.js?v=20261231e" defer></script>'
                )
            html = (
                html.replace("</body>", f"{boot_script}\n</body>", 1)
                if "</body>" in html
                else f"{html}\n{boot_script}"
            )
            html_bytes = html.encode("utf-8")
            gz_bytes = gzip.compress(html_bytes, compresslevel=6)
            etag = f'W/"{hashlib.blake2b(html_bytes, digest_size=10).hexdigest()}"'
            _PUBLIC_RENDER_CACHE[page_key] = (raw_id, html, gz_bytes, etag)

        headers: Dict[str, str] = {
            "Vary": "Cookie, Accept-Encoding",
            "ETag": etag,
            "Cache-Control": "public, max-age=15, stale-while-revalidate=60",
        }
        if request is not None and request.headers.get("if-none-match") == etag:
            return Response(status_code=304, headers=headers)
        accept_enc = (request.headers.get("accept-encoding") or "").lower() if request is not None else ""
        if "gzip" in accept_enc:
            headers["Content-Encoding"] = "gzip"
            return Response(
                content=gz_bytes,
                status_code=200,
                media_type="text/html; charset=utf-8",
                headers=headers,
            )
        return HTMLResponse(content=html, status_code=200, headers=headers)

    is_priv_cached = officer is None and not grievance_id and page_key in {"intro", "citizen_auth"}
    if is_priv_cached:
        cache_key = (page_key, citizen is not None)
        cached_priv = _PRIVATE_RENDER_CACHE.get(cache_key)
        raw_id = id(raw_html)
        if cached_priv and cached_priv[0] == raw_id:
            html, gz_bytes = cached_priv[1], cached_priv[2]
        else:
            html = raw_html
            if page_key == "intro":
                for el_id, target in (
                    ("intro-card-add-grievance", "/submit"),
                    ("intro-card-track-grievance", "/track"),
                    ("intro-card-citizen-portal", "/home"),
                ):
                    dest = (
                        target
                        if citizen is not None
                        else f"/citizen/auth?next={quote(target, safe='')}"
                    )
                    html = html.replace(
                        f'id="{el_id}" href="{target}"',
                        f'id="{el_id}" data-target="{target}" href="{dest}"',
                    )
            elif page_key == "citizen_auth" and citizen is None:
                html = html.replace('href="/home"', 'href="/"')
            boot_context = {
                "page": page_key,
                "grievance_id": "",
                "citizen_authenticated": citizen is not None,
                "officer": None,
            }
            theme_head = (
                '<link rel="icon" type="image/svg+xml" href="/static/icons/magnifier_case_hand.svg?v=20261227n">\n'
                '<link rel="stylesheet" href="/static/css/modern_themes.css?v=20261231e">\n'
                f"{_leaflet_head_tag(page_key)}"
                '<script>(function(){try{var t=localStorage.getItem("nn_theme");if(t&&t!=="river"){document.documentElement.dataset.nnTheme=t;if(t==="midnight"||t==="emerald-night")document.documentElement.classList.add("dark");}}catch(e){}})();</script>'
            )
            html = (
                html.replace("</head>", f"{theme_head}\n</head>", 1)
                if "</head>" in html
                else f"{theme_head}\n{html}"
            )
            dock_injection = _AUTO_A11Y_DOCK if 'id="nn-senior-quick"' not in html else ""
            if "<main" in html:
                if dock_injection:
                    html = html.replace("<main", f"{dock_injection}\n<main", 1)
                boot_script = (
                    "<script>"
                    f"window.__NEWNIVARAN_CONTEXT__ = {json.dumps(boot_context)};"
                    "</script>\n"
                    '<script src="/static/js/i18n_bundle.js?v=20261227n" defer></script>'
                    '\n                <script src="/static/js/nanded_map.js?v=20261227n" defer></script>\n'
                    '<script src="/static/js/geo_camera.js?v=20261227n" defer></script>\n'
                    f"{_leaflet_body_tags(page_key)}"
                    '<script src="/static/js/stitch_bridge.js?v=20261231e" defer></script>\n'
                    '<script src="/static/js/offline_outbox.js?v=20261230a" defer></script>\n'
                    '<script src="/static/js/extensions_lab.js?v=20261230d" defer></script>\n'
                    '<script src="/static/js/assistant_widget.js?v=20261231e" defer></script>'
                )
            else:
                boot_script = (
                    f"{dock_injection}\n"
                    "<script>"
                    f"window.__NEWNIVARAN_CONTEXT__ = {json.dumps(boot_context)};"
                    "</script>\n"
                    '<script src="/static/js/i18n_bundle.js?v=20261227n" defer></script>'
                    '\n                <script src="/static/js/nanded_map.js?v=20261227n" defer></script>\n'
                    '<script src="/static/js/geo_camera.js?v=20261227n" defer></script>\n'
                    f"{_leaflet_body_tags(page_key)}"
                    '<script src="/static/js/stitch_bridge.js?v=20261231e" defer></script>\n'
                    '<script src="/static/js/offline_outbox.js?v=20261230a" defer></script>\n'
                    '<script src="/static/js/extensions_lab.js?v=20261230d" defer></script>\n'
                    '<script src="/static/js/assistant_widget.js?v=20261231e" defer></script>'
                )
            html = (
                html.replace("</body>", f"{boot_script}\n</body>", 1)
                if "</body>" in html
                else f"{html}\n{boot_script}"
            )
            gz_bytes = gzip.compress(html.encode("utf-8"), compresslevel=4)
            _PRIVATE_RENDER_CACHE[cache_key] = (raw_id, html, gz_bytes)

        headers: Dict[str, str] = {
            "Vary": "Cookie, Accept-Encoding",
            "Cache-Control": "private, no-store",
        }
        accept_enc = (request.headers.get("accept-encoding") or "").lower() if request is not None else ""
        if "gzip" in accept_enc:
            headers["Content-Encoding"] = "gzip"
            return Response(
                content=gz_bytes,
                status_code=200,
                media_type="text/html; charset=utf-8",
                headers=headers,
            )
        return HTMLResponse(content=html, status_code=200, headers=headers)

    html = raw_html
    if page_key == "intro":
        for el_id, target in (
            ("intro-card-add-grievance", "/submit"),
            ("intro-card-track-grievance", "/track"),
            ("intro-card-citizen-portal", "/home"),
        ):
            dest = (
                target
                if citizen is not None
                else f"/citizen/auth?next={quote(target, safe='')}"
            )
            html = html.replace(
                f'id="{el_id}" href="{target}"',
                f'id="{el_id}" data-target="{target}" href="{dest}"',
            )
    elif page_key == "citizen_auth" and citizen is None:
        html = html.replace('href="/home"', 'href="/"')
    boot_context = {
        "page": page_key,
        "grievance_id": grievance_id,
        "citizen_authenticated": citizen is not None,
        "officer": (
            {
                "user_id": officer.user_id,
                "full_name": (officer.full_name or "").replace(" (Demo)", ""),
                "role": officer.role,
                "department_id": officer.department_id,
            }
            if officer is not None
            else None
        ),
    }
    theme_head = (
        '<link rel="icon" type="image/svg+xml" href="/static/icons/magnifier_case_hand.svg?v=20261227n">\n'
        '<link rel="stylesheet" href="/static/css/modern_themes.css?v=20261231e">\n'
        f"{_leaflet_head_tag(page_key)}"
        '<script>(function(){try{var t=localStorage.getItem("nn_theme");if(t&&t!=="river")document.documentElement.dataset.nnTheme=t;}catch(e){}})();</script>'
    )
    if "</head>" in html:
        html = html.replace("</head>", f"{theme_head}\n</head>", 1)
    else:
        html = f"{theme_head}\n{html}"

    dock_injection = _AUTO_A11Y_DOCK if 'id="nn-senior-quick"' not in html else ""
    if "<main" in html:
        if dock_injection:
            html = html.replace("<main", f"{dock_injection}\n<main", 1)
        boot_script = (
            "<script>"
            f"window.__NEWNIVARAN_CONTEXT__ = {json.dumps(boot_context)};"
            "</script>\n"
            '<script src="/static/js/i18n_bundle.js?v=20261227n" defer></script>'
            '\n                <script src="/static/js/nanded_map.js?v=20261227n" defer></script>\n'
            '<script src="/static/js/geo_camera.js?v=20261227n" defer></script>\n'
            f"{_leaflet_body_tags(page_key)}"
            '<script src="/static/js/stitch_bridge.js?v=20261231e" defer></script>\n'
            '<script src="/static/js/offline_outbox.js?v=20261230a" defer></script>\n'
            '<script src="/static/js/extensions_lab.js?v=20261230d" defer></script>\n'
            '<script src="/static/js/assistant_widget.js?v=20261231e" defer></script>'
        )
    else:
        boot_script = (
            f"{dock_injection}\n"
            "<script>"
            f"window.__NEWNIVARAN_CONTEXT__ = {json.dumps(boot_context)};"
            "</script>\n"
            '<script src="/static/js/i18n_bundle.js?v=20261227n" defer></script>'
            '\n                <script src="/static/js/nanded_map.js?v=20261227n" defer></script>\n'
            '<script src="/static/js/geo_camera.js?v=20261227n" defer></script>\n'
            f"{_leaflet_body_tags(page_key)}"
            '<script src="/static/js/stitch_bridge.js?v=20261231e" defer></script>\n'
            '<script src="/static/js/offline_outbox.js?v=20261230a" defer></script>\n'
            '<script src="/static/js/extensions_lab.js?v=20261230d" defer></script>\n'
            '<script src="/static/js/assistant_widget.js?v=20261231e" defer></script>'
        )
    if "</body>" in html:
        html = html.replace("</body>", f"{boot_script}\n</body>", 1)
    else:
        html = f"{html}\n{boot_script}"

    return HTMLResponse(
        content=html,
        status_code=200,
        headers={"Vary": "Cookie", "Cache-Control": "private, no-store"},
    )


# --- Intro, Citizen Auth & Strict Registered/Signed-In Citizen Pages (No Guest Access) ---

def _require_citizen_page_redirect(
    request: Request,
    citizen: Optional[CitizenUser],
    officer: Optional[OfficerUser] = None,
    *,
    allow_officer: bool = False,
) -> Optional[RedirectResponse]:
    """Require an active registered/signed-in Citizen account (no guest browsing)."""
    if citizen is not None:
        return None
    if allow_officer and officer is not None:
        return None
    target = request.url.path
    if request.url.query:
        target = f"{target}?{request.url.query}"
    if not _SAFE_NEXT_PATH_RE.match(target):
        target = "/home"
    return RedirectResponse(
        url=f"/citizen/auth?next={quote(target, safe='')}",
        status_code=302,
        headers={"Cache-Control": "private, no-store"},
    )


@router.get("/", response_class=HTMLResponse)
async def root_intro_page(
    request: Request,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
) -> Response:
    return _render_stitch_page("intro", officer=officer, citizen=citizen, request=request)


@router.get("/intro", response_class=HTMLResponse)
async def intro_page(
    request: Request,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
) -> Response:
    return _render_stitch_page("intro", officer=officer, citizen=citizen, request=request)


@router.get("/home", response_class=HTMLResponse, response_model=None)
async def landing_hub_page(
    request: Request,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
):
    redir = _require_citizen_page_redirect(request, citizen, officer)
    if redir is not None:
        return redir
    return _render_stitch_page("home", officer=officer, citizen=citizen, request=request)


@router.get("/citizen/auth", response_class=HTMLResponse, response_model=None)
@router.get("/citizen/login", response_class=HTMLResponse, response_model=None)
async def citizen_auth_page(
    next: Optional[str] = None,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
):
    if citizen is not None and next and _SAFE_NEXT_PATH_RE.match(next.strip()):
        return RedirectResponse(url=next.strip(), status_code=302)
    return _render_stitch_page("citizen_auth", officer=officer, citizen=citizen)


@router.get("/citizen/grievances", response_class=HTMLResponse, response_model=None)
async def citizen_grievances_page(
    request: Request,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
):
    redir = _require_citizen_page_redirect(request, citizen, officer)
    if redir is not None:
        return redir
    return _render_stitch_page("citizen_grievances", officer=officer, citizen=citizen, request=request)


@router.get("/profile", response_class=HTMLResponse, response_model=None)
async def citizen_profile_page(
    request: Request,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
):
    redir = _require_citizen_page_redirect(request, citizen, officer)
    if redir is not None:
        return redir
    return _render_stitch_page("citizen_profile", officer=officer, citizen=citizen, request=request)


@router.get("/transparency", response_class=HTMLResponse, response_model=None)
async def public_transparency_page(
    request: Request,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
):
    redir = _require_citizen_page_redirect(request, citizen, officer)
    if redir is not None:
        return redir
    return _render_stitch_page("transparency", officer=officer, citizen=citizen, request=request)


@router.get("/submit", response_class=HTMLResponse, response_model=None)
async def submit_chat_page(
    request: Request,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
):
    redir = _require_citizen_page_redirect(request, citizen, officer)
    if redir is not None:
        return redir
    return _render_stitch_page("submit", officer=officer, citizen=citizen, request=request)


@router.get("/submit/voice", response_class=HTMLResponse, response_model=None)
async def submit_voice_page(
    request: Request,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
):
    redir = _require_citizen_page_redirect(request, citizen, officer)
    if redir is not None:
        return redir
    return _render_stitch_page("submit_voice", officer=officer, citizen=citizen, request=request)


@router.get("/track", response_class=HTMLResponse, response_model=None)
async def track_lookup_page(
    request: Request,
    id: Optional[str] = None,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
):
    redir = _require_citizen_page_redirect(request, citizen, officer)
    if redir is not None:
        return redir
    return _render_stitch_page("track", officer=officer, citizen=citizen, grievance_id=id or "", request=request)


@router.get("/track/dispute", response_class=HTMLResponse, response_model=None)
async def track_dispute_lookup_page(
    request: Request,
    id: Optional[str] = None,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
):
    redir = _require_citizen_page_redirect(request, citizen, officer)
    if redir is not None:
        return redir
    return _render_stitch_page("track_dispute", officer=officer, citizen=citizen, grievance_id=id or "", request=request)


@router.get("/track/rate", response_class=HTMLResponse, response_model=None)
async def track_rate_lookup_page(
    request: Request,
    id: Optional[str] = None,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
):
    redir = _require_citizen_page_redirect(request, citizen, officer)
    if redir is not None:
        return redir
    return _render_stitch_page("track_rate", officer=officer, citizen=citizen, grievance_id=id or "", request=request)


@router.get("/track/{grievance_id}", response_class=HTMLResponse, response_model=None)
async def track_ticket_page(
    request: Request,
    grievance_id: str,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
):
    redir = _require_citizen_page_redirect(request, citizen, officer)
    if redir is not None:
        return redir
    return _render_stitch_page("track", officer=officer, citizen=citizen, grievance_id=grievance_id, request=request)


@router.get("/track/{grievance_id}/dispute", response_class=HTMLResponse, response_model=None)
async def track_dispute_page(
    request: Request,
    grievance_id: str,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
):
    redir = _require_citizen_page_redirect(request, citizen, officer)
    if redir is not None:
        return redir
    return _render_stitch_page("track_dispute", officer=officer, citizen=citizen, grievance_id=grievance_id, request=request)


@router.get("/track/{grievance_id}/rate", response_class=HTMLResponse, response_model=None)
async def track_rate_page(
    request: Request,
    grievance_id: str,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
):
    redir = _require_citizen_page_redirect(request, citizen, officer)
    if redir is not None:
        return redir
    return _render_stitch_page("track_rate", officer=officer, citizen=citizen, grievance_id=grievance_id, request=request)


# --- Officer Stitch Pages (Zero-Trust Auth Protected except /officer/login) ---

@router.get("/officer/login", response_class=HTMLResponse)
async def officer_login_page(
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
) -> HTMLResponse:
    return _render_stitch_page("officer_login", officer=officer)


def _require_officer_page_redirect(officer: Optional[OfficerUser]) -> Optional[RedirectResponse]:
    if officer is None:
        return RedirectResponse(url="/officer/login", status_code=302)
    if str(officer.role or "").upper() == "FIELD_WORKER":
        return RedirectResponse(url="/field", status_code=302)
    return None


@router.get("/officer/queue", response_class=HTMLResponse, response_model=None)
async def officer_queue_page(
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
):
    redir = _require_officer_page_redirect(officer)
    if redir is not None:
        return redir
    return _render_stitch_page("officer_queue", officer=officer)


@router.get("/officer/cases", response_class=HTMLResponse, response_model=None)
async def officer_case_default_page(
    id: Optional[str] = None,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
):
    redir = _require_officer_page_redirect(officer)
    if redir is not None:
        return redir
    return _render_stitch_page("officer_case_detail", officer=officer, grievance_id=id or "")


@router.get("/officer/cases/{grievance_id}", response_class=HTMLResponse, response_model=None)
async def officer_case_detail_page(
    grievance_id: str,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
):
    redir = _require_officer_page_redirect(officer)
    if redir is not None:
        return redir
    return _render_stitch_page(
        "officer_case_detail", officer=officer, grievance_id=grievance_id
    )


@router.get("/officer/unmask", response_class=HTMLResponse, response_model=None)
async def officer_unmask_default_page(
    id: Optional[str] = None,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
):
    redir = _require_officer_page_redirect(officer)
    if redir is not None:
        return redir
    return _render_stitch_page("officer_unmask", officer=officer, grievance_id=id or "")


@router.get("/officer/cases/{grievance_id}/unmask", response_class=HTMLResponse, response_model=None)
async def officer_unmask_page(
    grievance_id: str,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
):
    redir = _require_officer_page_redirect(officer)
    if redir is not None:
        return redir
    return _render_stitch_page("officer_unmask", officer=officer, grievance_id=grievance_id)


@router.get("/officer/work-orders", response_class=HTMLResponse, response_model=None)
async def officer_work_orders_default_page(
    id: Optional[str] = None,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
):
    redir = _require_officer_page_redirect(officer)
    if redir is not None:
        return redir
    return _render_stitch_page("officer_work_order", officer=officer, grievance_id=id or "")


@router.get("/officer/cases/{grievance_id}/work-order", response_class=HTMLResponse, response_model=None)
async def officer_work_order_page(
    grievance_id: str,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
):
    redir = _require_officer_page_redirect(officer)
    if redir is not None:
        return redir
    return _render_stitch_page("officer_work_order", officer=officer, grievance_id=grievance_id)


@router.get("/officer/radar", response_class=HTMLResponse, response_model=None)
async def officer_radar_page(
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
):
    redir = _require_officer_page_redirect(officer)
    if redir is not None:
        return redir
    return _render_stitch_page("officer_radar", officer=officer)


@router.get("/officer/radar/dispatch", response_class=HTMLResponse, response_model=None)
async def officer_radar_dispatch_page(
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
):
    redir = _require_officer_page_redirect(officer)
    if redir is not None:
        return redir
    return _render_stitch_page("officer_radar_dispatch", officer=officer)


@router.get("/officer/analytics", response_class=HTMLResponse, response_model=None)
async def officer_analytics_page(
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
):
    redir = _require_officer_page_redirect(officer)
    if redir is not None:
        return redir
    return _render_stitch_page("officer_analytics", officer=officer)


@router.get("/officer/policy", response_class=HTMLResponse, response_model=None)
async def officer_policy_page(
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
):
    redir = _require_officer_page_redirect(officer)
    if redir is not None:
        return redir
    return _render_stitch_page("officer_policy", officer=officer)


@router.get("/officer/settings", response_class=HTMLResponse, response_model=None)
async def officer_settings_page(
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
):
    redir = _require_officer_page_redirect(officer)
    if redir is not None:
        return redir
    return _render_stitch_page("officer_settings", officer=officer)


@router.get("/field/login", response_class=HTMLResponse)
async def field_worker_login_page(
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
) -> HTMLResponse:
    return _render_stitch_page("field_login", officer=officer)


@router.get("/field", response_class=HTMLResponse, response_model=None)
@router.get("/field/dashboard", response_class=HTMLResponse, response_model=None)
async def field_worker_dashboard_page(
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
):
    """Real-time Field Worker Dashboard integrated directly with Officer Work Orders."""
    if officer is None:
        return RedirectResponse(url="/field/login", status_code=302)
    return _render_stitch_page("field_dashboard", officer=officer)


@router.get("/field/orders", response_class=HTMLResponse, response_model=None)
async def field_worker_orders_page(
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
):
    if officer is None:
        return RedirectResponse(url="/field/login", status_code=302)
    return _render_stitch_page("field_orders", officer=officer)


@router.get("/field/order", response_class=HTMLResponse, response_model=None)
async def field_worker_order_default_page(
    id: Optional[str] = None,
    wo: Optional[str] = None,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
):
    if officer is None:
        return RedirectResponse(url="/field/login", status_code=302)
    return _render_stitch_page("field_order_detail", officer=officer, grievance_id=id or wo or "")


@router.get("/field/orders/{grievance_id}", response_class=HTMLResponse, response_model=None)
async def field_worker_order_detail_page(
    grievance_id: str,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
):
    if officer is None:
        return RedirectResponse(url="/field/login", status_code=302)
    return _render_stitch_page("field_order_detail", officer=officer, grievance_id=grievance_id)


@router.get("/field/progress", response_class=HTMLResponse, response_model=None)
async def field_worker_progress_page(
    id: Optional[str] = None,
    wo: Optional[str] = None,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
):
    if officer is None:
        return RedirectResponse(url="/field/login", status_code=302)
    return _render_stitch_page("field_progress", officer=officer, grievance_id=id or wo or "")


@router.get("/field/evidence", response_class=HTMLResponse, response_model=None)
async def field_worker_evidence_page(
    id: Optional[str] = None,
    wo: Optional[str] = None,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
):
    if officer is None:
        return RedirectResponse(url="/field/login", status_code=302)
    return _render_stitch_page("field_evidence", officer=officer, grievance_id=id or wo or "")


@router.get("/field/history", response_class=HTMLResponse, response_model=None)
async def field_worker_history_page(
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
):
    if officer is None:
        return RedirectResponse(url="/field/login", status_code=302)
    return _render_stitch_page("field_history", officer=officer)


@router.get("/ui/{folder_name}", response_class=HTMLResponse, response_model=None)
async def dynamic_stitch_folder_page(
    request: Request,
    folder_name: str,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
):
    """Serve any dynamically added Stitch frontend page folder automatically with strict auth guards."""
    if not _SAFE_FOLDER_RE.match(folder_name):
        raise HTTPException(status_code=404, detail="Page not found.")
    low = folder_name.lower()
    if (
        low not in {"04_officer_secure_sign_in", "12_field_worker_login"}
        and any(token in low for token in ("officer", "field", "05_", "06", "07", "08", "11", "13_", "14_", "15_", "16_", "17_", "18_"))
    ):
        if officer is None:
            login_url = "/field/login" if any(t in low for t in ("field", "13_", "14_", "15_", "16_", "17_", "18_")) else "/officer/login"
            return RedirectResponse(url=login_url, status_code=302)
    elif low not in {
        "00a_animated_website_intro",
        "00_citizen_sign_in_registration",
        "04_officer_secure_sign_in",
        "12_field_worker_login",
    }:
        redir = _require_citizen_page_redirect(request, citizen, officer)
        if redir is not None:
            return redir
    return _render_stitch_page(folder_name, officer=officer, citizen=citizen, request=request)
