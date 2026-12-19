"""Layanan retensi berkas CV dan audio interview."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import AuditAction, AuditLog, CVFile, Interview, OnboardingDocument, utcnow


def run_retention(db: Session, actor_id: int | None = None) -> int:
    """Hapus berkas kedaluwarsa dan catat aktivitas penghapusan."""
    now = utcnow()

    expired_cv_files = list(
        db.scalars(
            select(CVFile).where(
                CVFile.purged_at.is_(None),
                CVFile.expires_at.is_not(None),
                CVFile.expires_at <= now,
            )
        )
    )

    purged_cv_count = 0
    for cv_file in expired_cv_files:
        if cv_file.storage_path:
            path = Path(cv_file.storage_path)
            if path.exists() and path.is_file():
                path.unlink(missing_ok=True)

        cv_file.storage_path = None
        cv_file.ocr_text = None
        cv_file.purged_at = now
        purged_cv_count += 1

    expired_interviews = list(
        db.scalars(
            select(Interview).where(
                Interview.audio_expires_at.is_not(None),
                Interview.audio_expires_at <= now,
                Interview.audio_purged_at.is_(None),
            )
        )
    )

    purged_audio_count = 0
    for interview in expired_interviews:
        if interview.audio_storage_path:
            path = Path(interview.audio_storage_path)
            if path.exists() and path.is_file():
                path.unlink(missing_ok=True)

        interview.audio_storage_path = None
        interview.audio_purged_at = now
        purged_audio_count += 1

        db.add(
            AuditLog(
                actor_id=actor_id,
                action=AuditAction.AUDIO_PURGE,
                target_type="interview",
                target_id=interview.id,
                details_json={"audio_filename": interview.audio_filename},
            )
        )

    if purged_cv_count > 0 or actor_id is not None:
        db.add(
            AuditLog(
                actor_id=actor_id,
                action=AuditAction.AUTO_PURGE,
                target_type="cv_file",
                details_json={"purged_count": purged_cv_count},
            )
        )

    expired_onboarding_docs = list(
        db.scalars(
            select(OnboardingDocument).where(
                OnboardingDocument.purged_at.is_(None),
                OnboardingDocument.expires_at.is_not(None),
                OnboardingDocument.expires_at <= now,
            )
        )
    )
    purged_onboarding_count = 0
    for doc in expired_onboarding_docs:
        if doc.storage_path:
            path = Path(doc.storage_path)
            if path.exists() and path.is_file():
                path.unlink(missing_ok=True)
        doc.storage_path = None
        doc.purged_at = now
        purged_onboarding_count += 1
        db.add(
            AuditLog(
                actor_id=actor_id,
                action=AuditAction.ONBOARDING_PURGE,
                target_type="onboarding_document",
                target_id=doc.id,
                details_json={"doc_type": doc.doc_type, "case_id": doc.case_id},
            )
        )

    db.commit()
    return purged_cv_count + purged_audio_count + purged_onboarding_count


def _as_utc(value: datetime) -> datetime:
    """SQLite menyimpan datetime tanpa tzinfo; anggap sebagai UTC."""
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def get_retention_preview(
    db: Session, retention_days: int = 90, soon_days: int = 14
) -> dict:
    """Ringkasan berkas terpantau yang belum dihapus beserta status kedaluwarsanya."""
    now = utcnow()
    items: list[dict] = []

    def add_item(category: str, record_id: int, label: str, expires_at: datetime | None) -> None:
        if expires_at is None:
            return
        exp = _as_utc(expires_at)
        is_expired = exp <= now
        days_remaining = int((exp - now).total_seconds() // 86400)
        items.append(
            {
                "category": category,
                "record_id": record_id,
                "label": label,
                "expires_at": exp,
                "days_remaining": days_remaining,
                "is_expired": is_expired,
            }
        )

    for cv_file in db.scalars(
        select(CVFile).where(
            CVFile.purged_at.is_(None),
            CVFile.expires_at.is_not(None),
        )
    ):
        add_item("cv_file", cv_file.id, cv_file.original_filename, cv_file.expires_at)

    for interview in db.scalars(
        select(Interview).where(
            Interview.audio_purged_at.is_(None),
            Interview.audio_expires_at.is_not(None),
        )
    ):
        label = interview.audio_filename or f"Interview #{interview.id}"
        add_item("interview_audio", interview.id, label, interview.audio_expires_at)

    for doc in db.scalars(
        select(OnboardingDocument).where(
            OnboardingDocument.purged_at.is_(None),
            OnboardingDocument.expires_at.is_not(None),
        )
    ):
        add_item("onboarding_document", doc.id, doc.label, doc.expires_at)

    expired_count = sum(1 for item in items if item["is_expired"])
    expiring_soon_count = sum(
        1
        for item in items
        if not item["is_expired"] and item["days_remaining"] <= soon_days
    )
    items.sort(key=lambda item: item["expires_at"])

    return {
        "retention_days": retention_days,
        "expired_count": expired_count,
        "expiring_soon_count": expiring_soon_count,
        "active_tracked_count": len(items),
        "items": items[:100],
    }


async def retention_daily_loop() -> None:
    """Jalankan penghapusan retensi sekali setiap 24 jam."""
    while True:
        try:
            with SessionLocal() as db:
                run_retention(db)
        except Exception:  # noqa: BLE001
            pass
        await asyncio.sleep(86_400)
