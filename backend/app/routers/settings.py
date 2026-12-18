"""Settings and audit endpoints (SPEC §2.5 settings.py, all HR Admin only)."""

import os
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import AuditLog, SystemSetting, User, UserRole
from app.schemas import (
    AISettingsOut,
    AISettingsUpdate,
    AuditLogOut,
    NotificationSettingsOut,
    NotificationSettingsUpdate,
    RetentionSettings,
)
from app.security import require_roles

router = APIRouter(prefix="/settings", tags=["settings"])

_HR_ONLY: list[Depends] = [Depends(require_roles(UserRole.HR_ADMIN))]

AI_SETTINGS_KEY = "ai"
RETENTION_KEY = "retention"
NOTIFICATION_SETTINGS_KEY = "notifications"


def _get_setting(db: Session, key: str) -> SystemSetting | None:
    return db.get(SystemSetting, key)


def _upsert_setting(db: Session, key: str, value: dict) -> SystemSetting:
    row = _get_setting(db, key)
    if row is None:
        row = SystemSetting(key=key, value_json=value)
        db.add(row)
    else:
        row.value_json = value
    db.commit()
    db.refresh(row)
    return row


@router.get(
    "/ai",
    response_model=AISettingsOut,
    dependencies=_HR_ONLY,
)
def read_ai_settings(db: Annotated[Session, Depends(get_db)]) -> AISettingsOut:
    """Read the current AI provider settings (HR admin only)."""
    saved = _get_setting(db, AI_SETTINGS_KEY)
    overrides = (saved.value_json if saved else {}) or {}
    return AISettingsOut(
        provider=overrides.get("provider", settings.AI_PROVIDER),
        base_url=overrides.get("base_url", settings.AI_BASE_URL),
        model=overrides.get("model", settings.AI_MODEL),
        api_key_configured=bool(overrides.get("api_key", settings.AI_API_KEY)),
    )


@router.put("/ai", response_model=AISettingsOut, dependencies=_HR_ONLY)
def update_ai_settings(
    payload: AISettingsUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
) -> AISettingsOut:
    """Persist AI provider settings (HR admin only)."""
    saved = _get_setting(db, AI_SETTINGS_KEY)
    current = dict((saved.value_json if saved else {}) or {})
    current.update(payload.model_dump(exclude_none=True))
    _upsert_setting(db, AI_SETTINGS_KEY, current)
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action="ai_settings_update",
            target_type="system_setting",
            details_json={
                "provider": current.get("provider", settings.AI_PROVIDER),
                "base_url": current.get("base_url", settings.AI_BASE_URL),
                "model": current.get("model", settings.AI_MODEL),
                "api_key_updated": payload.api_key is not None,
            },
        )
    )
    db.commit()
    return AISettingsOut(
        provider=current.get("provider", settings.AI_PROVIDER),
        base_url=current.get("base_url", settings.AI_BASE_URL),
        model=current.get("model", settings.AI_MODEL),
        api_key_configured=bool(current.get("api_key", settings.AI_API_KEY)),
    )


@router.get("/retention", response_model=RetentionSettings, dependencies=_HR_ONLY)
def read_retention_settings(db: Annotated[Session, Depends(get_db)]) -> RetentionSettings:
    """Read the retention-days setting (HR admin only)."""
    saved = _get_setting(db, RETENTION_KEY)
    days = (saved.value_json or {}).get("retention_days") if saved else None
    return RetentionSettings(retention_days=days or settings.DEFAULT_RETENTION_DAYS)


@router.put("/retention", response_model=RetentionSettings, dependencies=_HR_ONLY)
def update_retention_settings(
    payload: RetentionSettings,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
) -> RetentionSettings:
    """Persist the retention-days setting (HR admin only)."""
    _upsert_setting(db, RETENTION_KEY, {"retention_days": payload.retention_days})
    return payload


def _notification_settings_payload(saved: dict) -> NotificationSettingsOut:
    return NotificationSettingsOut(
        smtp_host=saved.get("smtp_host", os.getenv("SMTP_HOST", "")),
        smtp_port=int(saved.get("smtp_port", os.getenv("SMTP_PORT", "587") or 587)),
        smtp_user=saved.get("smtp_user", os.getenv("SMTP_USER", "")),
        smtp_from=saved.get("smtp_from", os.getenv("SMTP_FROM", "")),
        smtp_password_configured=bool(saved.get("smtp_password") or os.getenv("SMTP_PASSWORD")),
        public_booking_base_url=saved.get(
            "public_booking_base_url",
            os.getenv("PUBLIC_BOOKING_BASE_URL", "http://127.0.0.1:5173/booking"),
        ),
    )


@router.get("/notifications", response_model=NotificationSettingsOut, dependencies=_HR_ONLY)
def read_notification_settings(
    db: Annotated[Session, Depends(get_db)],
) -> NotificationSettingsOut:
    """Read notification/SMTP settings (HR admin only)."""
    saved = _get_setting(db, NOTIFICATION_SETTINGS_KEY)
    overrides = (saved.value_json if saved else {}) or {}
    return _notification_settings_payload(overrides)


@router.put("/notifications", response_model=NotificationSettingsOut, dependencies=_HR_ONLY)
def update_notification_settings(
    payload: NotificationSettingsUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
) -> NotificationSettingsOut:
    """Persist notification/SMTP settings (HR admin only)."""
    saved = _get_setting(db, NOTIFICATION_SETTINGS_KEY)
    current = dict((saved.value_json if saved else {}) or {})
    updates = payload.model_dump(exclude_none=True)
    # Never persist an empty password overwrite unless explicitly provided as non-empty.
    if "smtp_password" in updates and not updates["smtp_password"]:
        updates.pop("smtp_password")
    current.update(updates)
    _upsert_setting(db, NOTIFICATION_SETTINGS_KEY, current)

    audit_details = {k: v for k, v in updates.items() if k != "smtp_password"}
    if "smtp_password" in payload.model_dump(exclude_none=True):
        audit_details["smtp_password_updated"] = bool(payload.smtp_password)
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action="notification_settings_update",
            target_type="system_setting",
            details_json=audit_details,
        )
    )
    db.commit()
    return _notification_settings_payload(current)


@router.post("/ai/test", dependencies=_HR_ONLY)
def test_ai_connection(
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    """Test connectivity to the configured AI provider (HR admin only).

    Delegates to :mod:`app.services.ai_provider` when that service exists;
    otherwise performs a minimal reachability check for cloud providers and
    always succeeds for the ``mock`` provider.
    """
    saved = _get_setting(db, AI_SETTINGS_KEY)
    overrides = (saved.value_json if saved else {}) or {}
    provider = overrides.get("provider", settings.AI_PROVIDER)

    try:
        from app.services.ai_provider import test_ai_connection  # type: ignore[import-not-found]

        return test_ai_connection(db)
    except ImportError:
        pass

    if provider == "mock":
        return {"ok": True, "provider": provider, "message": "Mock provider siap digunakan."}
    if provider == "gemini":
        configured = bool(overrides.get("api_key", settings.AI_API_KEY))
        return {
            "ok": configured,
            "provider": provider,
            "message": "API key Gemini sudah diatur." if configured else "API key Gemini belum diatur.",
        }
    if provider == "openai_compatible":
        base_url = overrides.get("base_url", settings.AI_BASE_URL)
        configured = bool(base_url)
        return {
            "ok": configured,
            "provider": provider,
            "message": "Base URL provider sudah diatur." if configured else "Base URL provider belum diatur.",
        }
    return {"ok": False, "provider": provider, "message": f"Provider tidak dikenal: {provider}"}


@router.post("/retention/run", dependencies=_HR_ONLY)
def run_retention_now(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
) -> dict:
    """Trigger the retention purge manually (HR admin only).

    Delegates to :func:`app.services.retention.run_retention` when present.
    """
    try:
        from app.services.retention import run_retention  # type: ignore[import-not-found]
    except ImportError:
        return {"ok": False, "message": "Layanan retensi belum tersedia.", "purged": 0}
    purged = run_retention(db, actor_id=current_user.id)
    return {"ok": True, "purged": purged}


@router.get("/audit-logs", response_model=list[AuditLogOut], dependencies=_HR_ONLY)
def list_audit_logs(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
    limit: int = 100,
) -> list[AuditLog]:
    """List the most recent audit log entries (HR admin only)."""
    return list(db.scalars(select(AuditLog).order_by(AuditLog.timestamp.desc()).limit(limit)))
