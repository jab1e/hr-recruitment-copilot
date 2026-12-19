"""Onboarding checklist & document verification service (Bahasa Indonesia)."""

from __future__ import annotations

import secrets
from datetime import timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import settings
from app.models import OnboardingCase, OnboardingDocument, utcnow

REQUIRED_DOCUMENTS = [
    ("ktp", "KTP (Kartu Tanda Penduduk)"),
    ("npwp", "NPWP (Nomor Pokok Wajib Pajak)"),
    ("ijazah", "Ijazah Pendidikan Terakhir"),
    ("rekening", "Buku Tabungan / Nomor Rekening"),
    ("bpjs", "Kartu BPJS Kesehatan & Ketenagakerjaan"),
]

DEFAULT_MILESTONES = [
    {"key": "day_1", "label": "Hari 1: Orientasi & Akses Sistem", "completed": False},
    {"key": "day_7", "label": "Hari 7: Review Adaptasi Tim", "completed": False},
    {"key": "day_30", "label": "Hari 30: Evaluasi Masa Percobaan", "completed": False},
]

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".txt"}


def create_onboarding_case(
    db: Session,
    *,
    employee_name: str,
    position_title: str,
    start_date: str | None,
    candidate_id: int | None,
    job_id: int | None,
    created_by: int,
) -> OnboardingCase:
    """Create an OnboardingCase with 5 required documents and 3 milestones."""
    case = OnboardingCase(
        candidate_id=candidate_id,
        job_id=job_id,
        employee_name=employee_name.strip(),
        position_title=position_title.strip(),
        start_date=start_date,
        portal_token=secrets.token_urlsafe(24),
        status="pending_docs",
        milestones_json=[dict(m) for m in DEFAULT_MILESTONES],
        created_by=created_by,
    )
    db.add(case)
    db.flush()

    for doc_type, label in REQUIRED_DOCUMENTS:
        db.add(
            OnboardingDocument(
                case_id=case.id,
                doc_type=doc_type,
                label=label,
                is_required=True,
                status="missing",
            )
        )

    db.commit()
    db.refresh(case)
    return case


def verify_uploaded_document(filename: str, content: bytes) -> tuple[str, str]:
    """Validate file size, extension, and header bytes. Returns (status, notes)."""
    size = len(content)
    if size < 100:
        return "needs_reupload", f"Ukuran file terlalu kecil ({size} byte). Minimal 100 byte."
    if size > 10 * 1024 * 1024:
        return "needs_reupload", "Ukuran file melebihi batas maksimal 10 MB."

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        return "needs_reupload", f"Ekstensi file '{ext}' tidak didukung. Gunakan PDF, JPG, PNG, atau TXT."

    if ext == ".pdf" and not content.startswith(b"%PDF-"):
        return "needs_reupload", "Header PDF tidak valid (file mungkin rusak)."
    if ext in {".jpg", ".jpeg"} and not content.startswith(b"\xff\xd8"):
        return "needs_reupload", "Header JPG tidak valid."
    if ext == ".png" and not content.startswith(b"\x89PNG"):
        return "needs_reupload", "Header PNG tidak valid."

    return "uploaded", "Pemeriksaan awal berhasil. Menunggu verifikasi HR."


def save_onboarding_upload(
    db: Session,
    case: OnboardingCase,
    doc: OnboardingDocument,
    filename: str,
    content: bytes,
) -> OnboardingDocument:
    """Run auto-check, save file to storage, and update OnboardingDocument."""
    status_val, notes = verify_uploaded_document(filename, content)

    onboarding_dir = Path(settings.STORAGE_DIR) / "onboarding" / str(case.id)
    onboarding_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{doc.doc_type}_{Path(filename).name}"
    storage_path = onboarding_dir / safe_name
    storage_path.write_bytes(content)

    now = utcnow()
    doc.status = status_val
    doc.original_filename = Path(filename).name
    doc.storage_path = str(storage_path)
    doc.auto_check_notes = notes
    doc.uploaded_at = now
    doc.expires_at = now + timedelta(days=90)
    doc.purged_at = None

    if status_val == "uploaded" and case.status == "pending_docs":
        case.status = "in_review"

    db.commit()
    db.refresh(doc)
    try:
        from app.services.notification_service import dispatch_webhook_event

        dispatch_webhook_event(
            db,
            "onboarding_upload",
            "Dokumen Onboarding Masuk",
            f"{case.employee_name} mengunggah dokumen '{doc.label}' ({doc.original_filename}).",
            {"case_id": case.id, "doc_id": doc.id, "doc_type": doc.doc_type},
        )
    except Exception:  # noqa: BLE001
        pass
    return doc
