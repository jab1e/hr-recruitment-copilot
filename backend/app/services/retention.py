"""Layanan retensi berkas CV dan audio interview."""

from __future__ import annotations

import asyncio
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


async def retention_daily_loop() -> None:
    """Jalankan penghapusan retensi sekali setiap 24 jam."""
    while True:
        try:
            with SessionLocal() as db:
                run_retention(db)
        except Exception:  # noqa: BLE001
            pass
        await asyncio.sleep(86_400)
