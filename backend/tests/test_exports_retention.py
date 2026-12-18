"""Tests for .xlsx/.pdf exports (respecting Blind Mode) and 90-day UU PDP retention purge."""

import io
from datetime import timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy.orm import Session

from app.models import AuditAction, AuditLog, CVFile, utcnow
from app.services.ingestion import ingest_uploads
from app.services.retention import run_retention
from app.services.worker import process_batch_sync
from tests.conftest import auth_headers


def test_exports_and_retention_purge(client: TestClient, db_session: Session) -> None:
    hr_h = auth_headers(client, "hr@kantor.local", "hradmin123")
    job = client.post("/api/jobs", json={"title": "Backend Engineer"}, headers=hr_h).json()
    client.post(f"/api/jobs/{job['id']}/rubric/generate", json={}, headers=hr_h)

    cv_bytes = (
        "Andi Wijaya\nEmail: andi@example.com\nTelepon: 081999888777\n"
        "Pengalaman 3 tahun Python FastAPI dan PostgreSQL.\n"
    ).encode("utf-8")
    batch = ingest_uploads(db_session, job["id"], [("andi.txt", cv_bytes)])
    process_batch_sync(db_session, batch.id)

    # Export XLSX in blind mode -> no Nama/Email/Telepon columns
    xlsx_resp = client.get(f"/api/jobs/{job['id']}/export/xlsx?blind=true", headers=hr_h)
    assert xlsx_resp.status_code == 200
    wb = load_workbook(io.BytesIO(xlsx_resp.content))
    headers = [cell.value for cell in wb.active[1]]
    assert "Nama" not in headers
    assert "Kode Anonim" in headers

    # Export PDF interview guide
    cand_id = client.get(f"/api/jobs/{job['id']}/candidates", headers=hr_h).json()[0]["id"]
    pdf_resp = client.get(f"/api/candidates/{cand_id}/interview-guide.pdf?blind=true", headers=hr_h)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF-")

    # Expire CVFile and run retention purge
    cv_row = db_session.query(CVFile).first()
    assert cv_row is not None and cv_row.storage_path is not None
    disk_path = Path(cv_row.storage_path)
    assert disk_path.exists()

    cv_row.expires_at = utcnow() - timedelta(days=1)
    db_session.commit()

    purged = run_retention(db_session)
    assert purged == 1
    db_session.refresh(cv_row)
    assert not disk_path.exists()
    assert cv_row.ocr_text is None
    assert cv_row.purged_at is not None

    log = db_session.query(AuditLog).filter(AuditLog.action == AuditAction.AUTO_PURGE).first()
    assert log is not None
