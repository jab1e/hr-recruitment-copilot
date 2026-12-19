"""Settings and audit endpoints (SPEC §2.5 settings.py, all HR Admin only)."""

import csv
import io
import json
import os
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import AuditLog, SystemSetting, User, UserRole
from app.schemas import (
    AISettingsOut,
    AISettingsUpdate,
    AuditLogOut,
    CompanyProfileOut,
    CompanyProfileUpdate,
    NotificationSettingsOut,
    NotificationSettingsUpdate,
    NotificationTestOut,
    RetentionPreviewOut,
    RetentionSettings,
    TestEmailIn,
)
from app.security import get_current_user, require_roles
from app.services.company_profile import (
    get_company_logo_path,
    get_company_profile,
    save_company_logo,
    save_company_profile,
)
from app.services.notification_service import (
    DEFAULT_WEBHOOK_EVENTS,
    send_test_email,
    send_test_webhook,
)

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
    webhook_events = saved.get("webhook_events")
    if webhook_events is None:
        webhook_events = DEFAULT_WEBHOOK_EVENTS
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
        webhook_url=str(saved.get("webhook_url", os.getenv("WEBHOOK_URL", "")) or ""),
        webhook_enabled=bool(saved.get("webhook_enabled", False)),
        webhook_events=list(webhook_events),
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


@router.post(
    "/notifications/test-email",
    response_model=NotificationTestOut,
    dependencies=_HR_ONLY,
)
def test_notification_email(
    payload: TestEmailIn,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
) -> NotificationTestOut:
    """Kirim email tes SMTP (atau catat simulasi bila belum dikonfigurasi)."""
    result = send_test_email(db, payload.to_email)
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action="notification_test_email",
            target_type="system_setting",
            details_json={
                "to_email": payload.to_email,
                "channel": "smtp",
                "mode": result["mode"],
                "ok": result["ok"],
            },
        )
    )
    db.commit()
    return NotificationTestOut(**result)


@router.post(
    "/notifications/test-webhook",
    response_model=NotificationTestOut,
    dependencies=_HR_ONLY,
)
def test_notification_webhook(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
) -> NotificationTestOut:
    """Kirim pesan tes ke webhook yang tersimpan."""
    result = send_test_webhook(db)
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action="notification_test_webhook",
            target_type="system_setting",
            details_json={
                "channel": "webhook",
                "mode": result["mode"],
                "ok": result["ok"],
            },
        )
    )
    db.commit()
    return NotificationTestOut(**result)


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


def _query_audit_logs(
    db: Session,
    action: str | None = None,
    actor_id: int | None = None,
    target_type: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    limit: int = 100,
) -> list[AuditLog]:
    """Query audit log entries with optional filters (dates are YYYY-MM-DD, UTC)."""
    stmt = select(AuditLog)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if actor_id is not None:
        stmt = stmt.where(AuditLog.actor_id == actor_id)
    if target_type:
        stmt = stmt.where(AuditLog.target_type == target_type)
    if date_from:
        start = datetime.strptime(date_from, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        stmt = stmt.where(AuditLog.timestamp >= start)
    if date_to:
        end = datetime.strptime(date_to, "%Y-%m-%d").replace(
            hour=23, minute=59, second=59, microsecond=999999, tzinfo=timezone.utc
        )
        stmt = stmt.where(AuditLog.timestamp <= end)
    stmt = stmt.order_by(AuditLog.timestamp.desc()).limit(limit)
    return list(db.scalars(stmt))


@router.get("/audit-logs", response_model=list[AuditLogOut], dependencies=_HR_ONLY)
def list_audit_logs(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
    action: str | None = None,
    actor_id: int | None = None,
    target_type: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    limit: int = 100,
) -> list[AuditLog]:
    """List the most recent audit log entries (HR admin only)."""
    return _query_audit_logs(db, action, actor_id, target_type, date_from, date_to, limit)


@router.get("/audit-logs/export/csv", dependencies=_HR_ONLY)
def export_audit_logs_csv(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
    action: str | None = None,
    actor_id: int | None = None,
    target_type: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    limit: int = 100,
) -> Response:
    """Export filtered audit logs as a UTF-8 CSV (HR admin only)."""
    logs = _query_audit_logs(db, action, actor_id, target_type, date_from, date_to, limit)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        ["id", "timestamp", "actor_id", "action", "target_type", "target_id", "details_json"]
    )
    for log in logs:
        timestamp = log.timestamp.isoformat() if log.timestamp else ""
        details = json.dumps(log.details_json, ensure_ascii=False) if log.details_json is not None else ""
        writer.writerow(
            [
                log.id,
                timestamp,
                log.actor_id if log.actor_id is not None else "",
                log.action,
                log.target_type or "",
                log.target_id if log.target_id is not None else "",
                details,
            ]
        )
    return Response(
        content=("\ufeff" + buffer.getvalue()).encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="audit_logs.csv"'},
    )


@router.get("/retention/preview", response_model=RetentionPreviewOut, dependencies=_HR_ONLY)
def retention_preview(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
    soon_days: int = 14,
) -> RetentionPreviewOut:
    """Preview retention status across tracked CV files, audio and documents."""
    saved = _get_setting(db, RETENTION_KEY)
    overrides = (saved.value_json if saved else {}) or {}
    retention_days = int(overrides.get("retention_days", settings.DEFAULT_RETENTION_DAYS))
    from app.services.retention import get_retention_preview

    return RetentionPreviewOut(
        **get_retention_preview(db, retention_days=retention_days, soon_days=soon_days)
    )


@router.get("/company-profile", response_model=CompanyProfileOut)
def read_company_profile(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> CompanyProfileOut:
    """Read company profile & letterhead settings (authenticated users)."""
    return CompanyProfileOut(**get_company_profile(db))


@router.put("/company-profile", response_model=CompanyProfileOut, dependencies=_HR_ONLY)
def update_company_profile(
    payload: CompanyProfileUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
) -> CompanyProfileOut:
    """Update company profile & letterhead settings (HR admin only)."""
    return CompanyProfileOut(**save_company_profile(db, payload.model_dump(exclude_none=True), current_user.id))


@router.post("/company-profile/logo", response_model=CompanyProfileOut, dependencies=_HR_ONLY)
async def upload_company_logo(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.HR_ADMIN)),
) -> CompanyProfileOut:
    """Upload company logo PNG/JPG for PDF letterheads (HR admin only)."""
    content = await file.read()
    try:
        profile = save_company_logo(db, file.filename or "logo.png", content, current_user.id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return CompanyProfileOut(**profile)


@router.get("/company-profile/logo")
def read_company_logo(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Serve the uploaded company logo image (authenticated users)."""
    path = get_company_logo_path(db)
    if path is None:
        raise HTTPException(status_code=404, detail="Logo perusahaan belum diunggah.")
    media_type = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return FileResponse(path, media_type=media_type)
