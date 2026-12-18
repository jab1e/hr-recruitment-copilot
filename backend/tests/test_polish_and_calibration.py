"""Deliverable 4 tests: CV download endpoints, batch SSE events, calibration batch."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import (
    AuditAction,
    AuditLog,
    BatchStatus,
    CVFile,
    utcnow,
)
from app.services.ingestion import ingest_uploads
from app.services.worker import process_batch_sync
from tests.conftest import auth_headers
from tests.sample_cvs import bundle_cvs_zip, write_cvs_to_dir


def _create_job_with_rubric(client: TestClient, hr_h: dict[str, str]) -> dict:
    job = client.post(
        "/api/jobs",
        json={"title": "Backend Engineer", "department": "IT", "level": "Junior"},
        headers=hr_h,
    ).json()
    client.post(f"/api/jobs/{job['id']}/rubric/generate", json={}, headers=hr_h)
    return job


def test_cv_download_hr_admin_only(client: TestClient, db_session: Session) -> None:
    """GET /candidates/{id}/cv: HR Admin only (403 for non-admin)."""
    hr_h = auth_headers(client, "hr@kantor.local", "hradmin123")
    hm_h = auth_headers(client, "hm@kantor.local", "hm123456")
    job = _create_job_with_rubric(client, hr_h)

    cv_bytes = b"FAKE CV CONTENT FOR BUDI"
    batch = ingest_uploads(db_session, job["id"], [("cv_budi_id.pdf", cv_bytes)])
    process_batch_sync(db_session, batch.id)

    cand_id = client.get(f"/api/jobs/{job['id']}/candidates", headers=hr_h).json()[0]["id"]

    # HR admin can download
    assert client.get(f"/api/candidates/{cand_id}/cv", headers=hr_h).status_code == 200
    # HM (non-admin) cannot
    assert client.get(f"/api/candidates/{cand_id}/cv", headers=hm_h).status_code == 403


def test_cv_download_blind_false(client: TestClient, db_session: Session) -> None:
    """GET /candidates/{id}/cv: 403 when blind=true."""
    hr_h = auth_headers(client, "hr@kantor.local", "hradmin123")
    job = _create_job_with_rubric(client, hr_h)

    cv_bytes = b"FAKE CV CONTENT FOR SARI"
    batch = ingest_uploads(db_session, job["id"], [("cv_sari_en.docx", cv_bytes)])
    process_batch_sync(db_session, batch.id)

    cand_id = client.get(f"/api/jobs/{job['id']}/candidates", headers=hr_h).json()[0]["id"]

    assert client.get(f"/api/candidates/{cand_id}/cv?blind=true", headers=hr_h).status_code == 403


def test_cv_download_purged_404(client: TestClient, db_session: Session) -> None:
    """GET /candidates/{id}/cv: 404 when purged_at is not None."""
    hr_h = auth_headers(client, "hr@kantor.local", "hradmin123")
    job = _create_job_with_rubric(client, hr_h)

    cv_bytes = b"FAKE CV CONTENT FOR JUNIOR"
    batch = ingest_uploads(db_session, job["id"], [("cv_junior_id.pdf", cv_bytes)])
    process_batch_sync(db_session, batch.id)

    cand_id = client.get(f"/api/jobs/{job['id']}/candidates", headers=hr_h).json()[0]["id"]

    cv_file = db_session.query(CVFile).filter(CVFile.candidate_id == cand_id).first()
    assert cv_file is not None
    cv_file.purged_at = utcnow()
    db_session.commit()

    assert client.get(f"/api/candidates/{cand_id}/cv", headers=hr_h).status_code == 404


def test_cv_download_missing_disk_404(client: TestClient, db_session: Session) -> None:
    """GET /candidates/{id}/cv: 404 when file missing on disk."""
    hr_h = auth_headers(client, "hr@kantor.local", "hradmin123")
    job = _create_job_with_rubric(client, hr_h)

    cv_bytes = b"FAKE CV CONTENT FOR MISSING"
    batch = ingest_uploads(db_session, job["id"], [("cv_missing.pdf", cv_bytes)])
    process_batch_sync(db_session, batch.id)

    cand_id = client.get(f"/api/jobs/{job['id']}/candidates", headers=hr_h).json()[0]["id"]

    cv_file = db_session.query(CVFile).filter(CVFile.candidate_id == cand_id).first()
    assert cv_file is not None
    storage_path = Path(cv_file.storage_path)
    assert storage_path.exists()
    storage_path.unlink()

    assert client.get(f"/api/candidates/{cand_id}/cv", headers=hr_h).status_code == 404


def test_cv_download_200_content_disposition_and_audit(
    client: TestClient, db_session: Session
) -> None:
    """GET /candidates/{id}/cv: 200 with FileResponse, Content-Disposition inline/attachment + AuditLog(REVEAL_PII)."""
    hr_h = auth_headers(client, "hr@kantor.local", "hradmin123")
    job = _create_job_with_rubric(client, hr_h)

    cv_bytes = b"FAKE CV CONTENT FOR DOWNLOAD TEST"
    batch = ingest_uploads(db_session, job["id"], [("cv_download.pdf", cv_bytes)])
    process_batch_sync(db_session, batch.id)

    cand_id = client.get(f"/api/jobs/{job['id']}/candidates", headers=hr_h).json()[0]["id"]

    # Attachment mode (default)
    resp = client.get(f"/api/candidates/{cand_id}/cv", headers=hr_h)
    assert resp.status_code == 200
    assert resp.headers["Content-Disposition"].startswith("attachment; filename=")
    assert resp.content == cv_bytes

    # Inline mode
    resp_inline = client.get(f"/api/candidates/{cand_id}/cv?inline=true", headers=hr_h)
    assert resp_inline.status_code == 200
    assert resp_inline.headers["Content-Disposition"].startswith("inline; filename=")

    # AuditLog(REVEAL_PII) recorded
    log = db_session.query(AuditLog).filter(AuditAction.REVEAL_PII == AuditLog.action).all()
    reveal_logs = [l for l in log if (l.details_json or {}).get("action") == "download_original_cv"]
    assert len(reveal_logs) >= 1


def test_batch_events_immediate_and_clean_exit(client: TestClient, db_session: Session) -> None:
    """GET /batches/{id}/events: immediate SSE event + clean exit when completed/completed_with_errors."""
    hr_h = auth_headers(client, "hr@kantor.local", "hradmin123")
    job = _create_job_with_rubric(client, hr_h)

    # Already completed batch -> immediate event then clean exit
    cv_bytes = b"CV FOR EVENT TEST"
    batch = ingest_uploads(db_session, job["id"], [("cv_event.pdf", cv_bytes)])
    process_batch_sync(db_session, batch.id)

    assert batch.status in {BatchStatus.COMPLETED, BatchStatus.COMPLETED_WITH_ERRORS}

    # SSE endpoint - read chunks and verify data: prefix is emitted
    events = client.get(f"/api/batches/{batch.id}/events", headers=hr_h)
    assert events.status_code == 200
    # Read the streaming response body
    body_parts = []
    for chunk in events.iter_bytes():
        body_parts.append(chunk.decode("utf-8", errors="replace"))
    body = "".join(body_parts)
    assert len(body) > 0, f"SSE response body was empty, status={events.status_code}"
    # At minimum the initial data: event should be emitted
    assert "data:" in body
    assert str(batch.id) in body


def test_calibration_batch_all_cvs(client: TestClient, db_session: Session, tmp_path: Path) -> None:
    """End-to-end calibration batch with all 4 CVs from sample_cvs.py."""
    hr_h = auth_headers(client, "hr@kantor.local", "hradmin123")
    job = _create_job_with_rubric(client, hr_h)

    # Write the 4 sample CVs to disk and read their bytes
    mapping = write_cvs_to_dir(tmp_path / "sample_cvs")

    uploads: list[tuple[str, bytes]] = []
    for fname in ["cv_budi_id.pdf", "cv_sari_en.docx", "cv_canva_scan_minimal.pdf", "cv_junior_id.pdf"]:
        uploads.append((fname, mapping[fname].read_bytes()))

    batch = ingest_uploads(db_session, job["id"], uploads)
    assert batch.total_files == 4

    process_batch_sync(db_session, batch.id)

    # Batch should be completed (some minimal/scan CVs may be flagged NEEDS_MANUAL_CHECK but batch itself completes)
    assert batch.status in {BatchStatus.COMPLETED, BatchStatus.COMPLETED_WITH_ERRORS}

    # All 4 candidates created
    candidates = client.get(f"/api/jobs/{job['id']}/candidates", headers=hr_h).json()
    assert len(candidates) == 4

    # Each candidate has a CV file
    for cand in candidates:
        cand_id = cand["id"]
        resp = client.get(f"/api/candidates/{cand_id}/cv", headers=hr_h)
        assert resp.status_code == 200, f"Candidate {cand_id} CV download failed: {resp.text}"

    # SSE events endpoint works for the completed batch
    events = client.get(f"/api/batches/{batch.id}/events", headers=hr_h)
    assert events.status_code == 200
    assert "data:" in events.text


def test_calibration_batch_via_zip(client: TestClient, db_session: Session) -> None:
    """Calibration batch ingested through a bundled .zip archive."""
    hr_h = auth_headers(client, "hr@kantor.local", "hradmin123")
    job = _create_job_with_rubric(client, hr_h)

    zip_bytes = bundle_cvs_zip()
    batch = ingest_uploads(db_session, job["id"], [("cvs_calibration.zip", zip_bytes)])
    assert batch.total_files == 4

    process_batch_sync(db_session, batch.id)
    assert batch.status in {BatchStatus.COMPLETED, BatchStatus.COMPLETED_WITH_ERRORS}

    candidates = client.get(f"/api/jobs/{job['id']}/candidates", headers=hr_h).json()
    assert len(candidates) == 4

    for cand in candidates:
        resp = client.get(f"/api/candidates/{cand['id']}/cv", headers=hr_h)
        assert resp.status_code == 200
