"""Company Profile & official letterhead branding service."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.config import settings
from app.models import AuditLog, SystemSetting

COMPANY_PROFILE_KEY = "company_profile"
ALLOWED_LOGO_EXTENSIONS = {".png", ".jpg", ".jpeg"}
MAX_LOGO_BYTES = 2 * 1024 * 1024  # 2 MB

DEFAULT_COMPANY_PROFILE: dict[str, Any] = {
    "company_name": "PT Nusantara Talenta Indonesia",
    "company_address": "",
    "company_phone": "",
    "company_email": "",
    "company_website": "",
    "hr_signer_name": "Kepala Departemen HR",
    "hr_signer_title": "HR Manager",
    "logo_filename": None,
}


def _branding_dir() -> Path:
    return Path(settings.STORAGE_DIR) / "branding"


def _load_raw(db: Session) -> dict[str, Any]:
    row = db.get(SystemSetting, COMPANY_PROFILE_KEY)
    return dict((row.value_json if row else {}) or {})


def get_company_logo_path(db: Session) -> Path | None:
    saved = _load_raw(db)
    filename = saved.get("logo_filename")
    if not filename:
        return None
    path = _branding_dir() / Path(str(filename)).name
    if path.exists() and path.is_file():
        return path
    return None


def get_company_profile(db: Session) -> dict[str, Any]:
    saved = _load_raw(db)
    merged = {**DEFAULT_COMPANY_PROFILE, **saved}
    logo_path = get_company_logo_path(db)
    merged["has_logo"] = logo_path is not None
    return merged


def save_company_profile(db: Session, updates: dict[str, Any], actor_id: int) -> dict[str, Any]:
    current = _load_raw(db)
    clean_updates = {k: v for k, v in updates.items() if v is not None}
    current.update(clean_updates)

    row = db.get(SystemSetting, COMPANY_PROFILE_KEY)
    if row is None:
        row = SystemSetting(key=COMPANY_PROFILE_KEY, value_json=current)
        db.add(row)
    else:
        row.value_json = current

    db.add(
        AuditLog(
            actor_id=actor_id,
            action="company_profile_update",
            target_type="system_setting",
            details_json={k: v for k, v in clean_updates.items() if k != "logo_filename"},
        )
    )
    db.commit()
    return get_company_profile(db)


def save_company_logo(db: Session, filename: str, content: bytes, actor_id: int) -> dict[str, Any]:
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_LOGO_EXTENSIONS:
        raise ValueError("Format logo harus PNG, JPG, atau JPEG.")
    if not content:
        raise ValueError("File logo kosong.")
    if len(content) > MAX_LOGO_BYTES:
        raise ValueError("Ukuran logo maksimal 2 MB.")

    branding_dir = _branding_dir()
    branding_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"company_logo{ext}"
    target = branding_dir / safe_name
    target.write_bytes(content)

    current = _load_raw(db)
    current["logo_filename"] = safe_name
    row = db.get(SystemSetting, COMPANY_PROFILE_KEY)
    if row is None:
        row = SystemSetting(key=COMPANY_PROFILE_KEY, value_json=current)
        db.add(row)
    else:
        row.value_json = current

    db.add(
        AuditLog(
            actor_id=actor_id,
            action="company_logo_upload",
            target_type="system_setting",
            details_json={"logo_filename": safe_name, "size_bytes": len(content)},
        )
    )
    db.commit()
    return get_company_profile(db)
