"""Modular CV ingestion with zip-slip protection, size caps, and SHA-256 deduplication."""

from __future__ import annotations

import hashlib
import io
import mimetypes
import stat
import zipfile
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path, PurePosixPath

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    BatchJob,
    BatchJobItem,
    BatchStatus,
    CVFile,
    Candidate,
    CandidateStage,
    ParseStatus,
    SystemSetting,
    utcnow,
)

MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_ZIP_BYTES = 100 * 1024 * 1024  # 100 MB
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".jpg", ".jpeg", ".png", ".txt"}


@dataclass
class IngestedFile:
    filename: str
    content: bytes
    mime_type: str


class IngestionAdapter(ABC):
    @abstractmethod
    def collect(self, uploads: list[tuple[str, bytes]]) -> tuple[list[IngestedFile], list[tuple[str, str]]]:
        """Return (valid_files, rejected_files_with_reason)."""


def _is_safe_zip_member(info: zipfile.ZipInfo) -> bool:
    if info.is_dir():
        return False
    # Reject symlinks
    if stat.S_ISLNK(info.external_attr >> 16):
        return False
    raw_name = info.filename.replace("\\", "/")
    if raw_name.startswith("/") or ":" in raw_name:
        return False
    parts = PurePosixPath(raw_name).parts
    if ".." in parts:
        return False
    return True


class UploadIngestionAdapter(IngestionAdapter):
    """Handles multi-file drag-and-drop uploads including .zip archives."""

    def collect(self, uploads: list[tuple[str, bytes]]) -> tuple[list[IngestedFile], list[tuple[str, str]]]:
        valid: list[IngestedFile] = []
        rejected: list[tuple[str, str]] = []

        for filename, data in uploads:
            ext = Path(filename).suffix.lower()
            if ext == ".zip":
                if len(data) > MAX_ZIP_BYTES:
                    rejected.append((filename, "Ukuran arsip ZIP melebihi batas 100 MB"))
                    continue
                try:
                    with zipfile.ZipFile(io.BytesIO(data)) as zf:
                        for info in zf.infolist():
                            if info.is_dir():
                                continue
                            if not _is_safe_zip_member(info):
                                rejected.append((info.filename, "Ditolak: path arsip tidak aman (zip-slip)"))
                                continue
                            member_name = Path(info.filename).name
                            member_ext = Path(member_name).suffix.lower()
                            if member_ext not in SUPPORTED_EXTENSIONS:
                                rejected.append((member_name, f"Format tidak didukung: {member_ext}"))
                                continue
                            if info.file_size > MAX_FILE_BYTES:
                                rejected.append((member_name, "Ukuran file melebihi batas 10 MB"))
                                continue
                            content = zf.read(info)
                            mime = mimetypes.guess_type(member_name)[0] or "application/octet-stream"
                            valid.append(IngestedFile(filename=member_name, content=content, mime_type=mime))
                except zipfile.BadZipFile:
                    rejected.append((filename, "File ZIP rusak atau tidak valid"))
            else:
                if ext not in SUPPORTED_EXTENSIONS:
                    rejected.append((filename, f"Format tidak didukung: {ext}"))
                    continue
                if len(data) > MAX_FILE_BYTES:
                    rejected.append((filename, "Ukuran file melebihi batas 10 MB"))
                    continue
                mime = mimetypes.guess_type(filename)[0] or "application/octet-stream"
                valid.append(IngestedFile(filename=Path(filename).name, content=data, mime_type=mime))

        return valid, rejected


def _get_retention_days(db: Session) -> int:
    saved = db.get(SystemSetting, "retention")
    if saved and isinstance(saved.value_json, dict) and saved.value_json.get("retention_days"):
        return int(saved.value_json["retention_days"])
    return settings.DEFAULT_RETENTION_DAYS


def ingest_uploads(
    db: Session,
    job_id: int,
    uploads: list[tuple[str, bytes]],
    adapter: IngestionAdapter | None = None,
) -> BatchJob:
    """Persist uploaded CV files, deduplicate by SHA-256 per job, and create a BatchJob."""
    adapter = adapter or UploadIngestionAdapter()
    valid_files, rejected_files = adapter.collect(uploads)

    existing_hashes = set(
        db.scalars(
            select(CVFile.file_hash)
            .join(Candidate, CVFile.candidate_id == Candidate.id)
            .where(Candidate.job_id == job_id)
        )
    )
    existing_count = len(
        list(db.scalars(select(Candidate.id).where(Candidate.job_id == job_id)))
    )

    batch = BatchJob(
        job_id=job_id,
        status=BatchStatus.QUEUED,
        total_files=len(valid_files) + len(rejected_files),
        processed_files=0,
        failed_files=0,
        skipped_duplicates=0,
    )
    db.add(batch)
    db.flush()

    storage_root = Path(settings.STORAGE_DIR) / str(job_id)
    storage_root.mkdir(parents=True, exist_ok=True)
    retention_days = _get_retention_days(db)
    expires_at = utcnow() + timedelta(days=retention_days)

    for fname, reason in rejected_files:
        batch.failed_files += 1
        batch.processed_files += 1
        db.add(
            BatchJobItem(
                batch_id=batch.id,
                filename=fname,
                status=ParseStatus.NEEDS_MANUAL_CHECK,
                message=reason,
            )
        )

    for item in valid_files:
        fhash = hashlib.sha256(item.content).hexdigest()
        if fhash in existing_hashes:
            batch.skipped_duplicates += 1
            batch.processed_files += 1
            db.add(
                BatchJobItem(
                    batch_id=batch.id,
                    filename=item.filename,
                    status="skipped_duplicate",
                    message="CV duplikat (SHA-256 sudah ada pada lowongan ini)",
                )
            )
            continue
        existing_hashes.add(fhash)
        existing_count += 1
        anon_code = f"CAND-{existing_count:03d}"

        cand = Candidate(
            job_id=job_id,
            anon_code=anon_code,
            stage=CandidateStage.NEW,
        )
        db.add(cand)
        db.flush()

        safe_name = f"{cand.id}_{fhash[:10]}_{Path(item.filename).name}"
        dest = storage_root / safe_name
        dest.write_bytes(item.content)

        db.add(
            CVFile(
                candidate_id=cand.id,
                original_filename=item.filename,
                file_hash=fhash,
                storage_path=str(dest),
                mime_type=item.mime_type,
                expires_at=expires_at,
            )
        )
        db.add(
            BatchJobItem(
                batch_id=batch.id,
                candidate_id=cand.id,
                filename=item.filename,
                status=ParseStatus.PENDING,
            )
        )

    if batch.total_files == batch.processed_files:
        batch.status = (
            BatchStatus.COMPLETED_WITH_ERRORS if batch.failed_files > 0 else BatchStatus.COMPLETED
        )

    db.commit()
    db.refresh(batch)
    return batch
