"""Persistent database + warm disk-cache storage for images and videos."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional, Sequence, Tuple

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.config import settings
from app.db.models import MediaAsset, utcnow
import app.db.session as db_session


_SUFFIX_MIME = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".webm": "video/webm",
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
}


def mime_for_key(key: str, fallback: str = "application/octet-stream") -> str:
    return _SUFFIX_MIME.get(Path(str(key or "")).suffix.lower(), fallback)


async def save_media_asset(
    session: AsyncSession,
    *,
    attachment_key: str,
    content: bytes,
    content_type: str,
    media_type: str,
    uploader_role: str = "CITIZEN",
    grievance_id: Optional[str] = None,
    geo_tag: Optional[Dict[str, Any]] = None,
) -> MediaAsset:
    """Persist binary image/video + optional geo-tag into DB and warm local disk cache."""
    clean_name = Path(str(attachment_key)).name
    geo_str = json.dumps(geo_tag) if geo_tag is not None else None

    existing = await session.get(MediaAsset, clean_name)
    if existing is None:
        asset = MediaAsset(
            attachment_key=clean_name,
            grievance_id=grievance_id,
            uploader_role=uploader_role,
            media_type=media_type,
            content_type=content_type,
            size_bytes=len(content),
            content_bytes=content,
            geo_tag_json=geo_str,
            created_at=utcnow(),
        )
        session.add(asset)
    else:
        existing.content_bytes = content
        existing.content_type = content_type
        existing.media_type = media_type
        existing.size_bytes = len(content)
        if grievance_id:
            existing.grievance_id = grievance_id
        if uploader_role:
            existing.uploader_role = uploader_role
        if geo_str is not None:
            existing.geo_tag_json = geo_str
        session.add(existing)
        asset = existing

    try:
        upload_dir = settings.UPLOAD_DIR.resolve()
        upload_dir.mkdir(parents=True, exist_ok=True)
        target_path = (upload_dir / clean_name).resolve()
        if target_path.parent == upload_dir:
            target_path.write_bytes(content)
        if geo_str is not None:
            meta_path = (upload_dir / f"{clean_name}.meta.json").resolve()
            if meta_path.parent == upload_dir:
                meta_path.write_text(geo_str, encoding="utf-8")
    except OSError:
        pass

    return asset


async def link_media_assets_to_grievance(
    session: AsyncSession,
    attachment_keys: Sequence[str],
    grievance_id: str,
    *,
    uploader_role: Optional[str] = None,
) -> None:
    """Associate uploaded keys with grievance_id and backfill disk-only files into DB if needed."""
    if not attachment_keys or not grievance_id:
        return
    upload_dir = settings.UPLOAD_DIR.resolve()
    for raw_key in attachment_keys:
        clean_name = Path(str(raw_key or "").strip()).name
        if not clean_name:
            continue
        asset = await session.get(MediaAsset, clean_name)
        if asset is not None:
            changed = False
            if not asset.grievance_id:
                asset.grievance_id = grievance_id
                changed = True
            if uploader_role and (not asset.uploader_role or asset.uploader_role == "CITIZEN"):
                asset.uploader_role = uploader_role
                changed = True
            if changed:
                session.add(asset)
            continue

        disk_path = (upload_dir / clean_name).resolve()
        if disk_path.parent == upload_dir and disk_path.is_file():
            try:
                raw_bytes = disk_path.read_bytes()
            except OSError:
                continue
            if not raw_bytes:
                continue
            suffix = disk_path.suffix.lower()
            m_type = "video" if suffix in {".webm", ".mp4", ".mov"} else "image"
            c_type = mime_for_key(clean_name)
            meta_str: Optional[str] = None
            meta_path = (upload_dir / f"{clean_name}.meta.json").resolve()
            if meta_path.parent == upload_dir and meta_path.is_file():
                try:
                    meta_str = meta_path.read_text(encoding="utf-8")
                except OSError:
                    meta_str = None
            session.add(
                MediaAsset(
                    attachment_key=clean_name,
                    grievance_id=grievance_id,
                    uploader_role=uploader_role or (
                        "FIELD_WORKER"
                        if clean_name.startswith("field_")
                        else "OFFICER"
                        if clean_name.startswith("after_")
                        else "CITIZEN"
                    ),
                    media_type=m_type,
                    content_type=c_type,
                    size_bytes=len(raw_bytes),
                    content_bytes=raw_bytes,
                    geo_tag_json=meta_str,
                    created_at=utcnow(),
                )
            )


async def get_media_asset_meta(
    session: AsyncSession,
    attachment_key: str,
) -> Optional[Tuple[str, Optional[Dict[str, Any]], Optional[str], int]]:
    """Return lightweight (content_type, geo_tag_dict, grievance_id, size_bytes) WITHOUT transferring binary BLOBs."""
    clean_name = Path(str(attachment_key or "")).name
    if not clean_name:
        return None

    upload_dir = settings.UPLOAD_DIR.resolve()
    disk_path = (upload_dir / clean_name).resolve()
    meta_path = (upload_dir / f"{clean_name}.meta.json").resolve()

    row = (
        await session.execute(
            select(
                MediaAsset.content_type,
                MediaAsset.geo_tag_json,
                MediaAsset.grievance_id,
                MediaAsset.size_bytes,
            ).where(MediaAsset.attachment_key == clean_name)
        )
    ).first()

    if row is not None:
        c_type, geo_json, linked_gid, size_bytes = row
        geo_dict: Optional[Dict[str, Any]] = None
        if geo_json:
            try:
                loaded = json.loads(geo_json)
                if isinstance(loaded, dict):
                    geo_dict = loaded
            except Exception:
                geo_dict = None
        elif meta_path.parent == upload_dir and meta_path.is_file():
            try:
                loaded = json.loads(meta_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    geo_dict = loaded
            except Exception:
                geo_dict = None
        return (
            c_type or mime_for_key(clean_name),
            geo_dict,
            linked_gid,
            int(size_bytes or 0),
        )

    if disk_path.parent == upload_dir and disk_path.is_file():
        geo_dict = None
        if meta_path.parent == upload_dir and meta_path.is_file():
            try:
                loaded = json.loads(meta_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    geo_dict = loaded
            except Exception:
                geo_dict = None
        try:
            disk_sz = int(disk_path.stat().st_size)
        except OSError:
            disk_sz = 0
        return (mime_for_key(clean_name), geo_dict, None, disk_sz)

    return None


async def get_media_asset_bytes(
    session: AsyncSession,
    attachment_key: str,
) -> Optional[Tuple[bytes, str, Optional[Dict[str, Any]], Optional[str]]]:
    """Return (content_bytes, content_type, geo_tag_dict, grievance_id) with warm SSD cache hit before DB BLOB read."""
    clean_name = Path(str(attachment_key or "")).name
    if not clean_name:
        return None

    upload_dir = settings.UPLOAD_DIR.resolve()
    disk_path = (upload_dir / clean_name).resolve()
    meta_path = (upload_dir / f"{clean_name}.meta.json").resolve()

    # Fast path: query only 4 tiny metadata columns first; if local SSD cache matches size, avoid DB BLOB transfer!
    meta = await get_media_asset_meta(session, clean_name)
    if meta is not None:
        c_type, geo_dict, linked_gid, db_size = meta
        if disk_path.parent == upload_dir and disk_path.is_file():
            try:
                st_sz = disk_path.stat().st_size
                if st_sz > 0 and (db_size <= 0 or st_sz == db_size):
                    return (disk_path.read_bytes(), c_type, geo_dict, linked_gid)
            except OSError:
                pass

    asset = await session.get(MediaAsset, clean_name)
    if asset is not None and asset.content_bytes:
        geo_dict = None
        if asset.geo_tag_json:
            try:
                loaded = json.loads(asset.geo_tag_json)
                if isinstance(loaded, dict):
                    geo_dict = loaded
            except Exception:
                geo_dict = None
        elif meta_path.parent == upload_dir and meta_path.is_file():
            try:
                loaded = json.loads(meta_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    geo_dict = loaded
            except Exception:
                geo_dict = None
        try:
            if disk_path.parent == upload_dir:
                upload_dir.mkdir(parents=True, exist_ok=True)
                disk_path.write_bytes(asset.content_bytes)
            if geo_dict is not None and meta_path.parent == upload_dir and not meta_path.exists():
                upload_dir.mkdir(parents=True, exist_ok=True)
                meta_path.write_text(json.dumps(geo_dict), encoding="utf-8")
        except OSError:
            pass
        return (
            bytes(asset.content_bytes),
            asset.content_type or mime_for_key(clean_name),
            geo_dict,
            asset.grievance_id,
        )

    if disk_path.parent == upload_dir and disk_path.is_file():
        try:
            raw_bytes = disk_path.read_bytes()
        except OSError:
            return None
        geo_dict = None
        if meta_path.parent == upload_dir and meta_path.is_file():
            try:
                loaded = json.loads(meta_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    geo_dict = loaded
            except Exception:
                geo_dict = None
        return (raw_bytes, mime_for_key(clean_name), geo_dict, None)

    return None


async def ensure_media_file_on_disk(attachment_key: str) -> Optional[Path]:
    """Hydrate UPLOAD_DIR/attachment_key from DB MediaAsset if absent from local disk."""
    clean_name = Path(str(attachment_key or "")).name
    if not clean_name:
        return None
    upload_dir = settings.UPLOAD_DIR.resolve()
    disk_path = (upload_dir / clean_name).resolve()
    if disk_path.parent != upload_dir:
        return None
    if disk_path.is_file():
        return disk_path
    try:
        async with db_session.async_session_factory() as session:
            asset = await session.get(MediaAsset, clean_name)
            if asset is not None and asset.content_bytes:
                upload_dir.mkdir(parents=True, exist_ok=True)
                disk_path.write_bytes(asset.content_bytes)
                return disk_path
    except Exception:
        return None
    return None
