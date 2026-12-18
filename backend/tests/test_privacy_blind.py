"""Tests for Blind Screening PII non-leakage and HR reveal audit logging."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import AuditAction, AuditLog
from app.services.ingestion import ingest_uploads
from app.services.worker import process_batch_sync
from tests.conftest import auth_headers


def test_blind_screening_omits_pii_until_hr_reveals(
    client: TestClient, db_session: Session
) -> None:
    hr_h = auth_headers(client, "hr@kantor.local", "hradmin123")
    hm_h = auth_headers(client, "hm@kantor.local", "hm123456")
    hm_id = client.get("/api/auth/me", headers=hm_h).json()["id"]

    job = client.post(
        "/api/jobs",
        json={"title": "Data Analyst", "assigned_hm_id": hm_id},
        headers=hr_h,
    ).json()
    client.post(f"/api/jobs/{job['id']}/rubric/generate", json={}, headers=hr_h)

    cv_text = (
        "Budi Santoso\n"
        "Email: budi.santoso@example.com\n"
        "Telepon: 081234567890\n"
        "Pengalaman 4 tahun sebagai Data Analyst menggunakan Python dan SQL.\n"
    ).encode("utf-8")
    batch = ingest_uploads(db_session, job["id"], [("budi_cv.txt", cv_text)])
    process_batch_sync(db_session, batch.id)

    # HM with blind=false still cannot see PII before HR reveals
    hm_list = client.get(f"/api/jobs/{job['id']}/candidates?blind=false", headers=hm_h).json()
    assert len(hm_list) == 1
    assert hm_list[0]["pii"] is None
    assert hm_list[0]["blind_active"] is True

    cand_id = hm_list[0]["id"]
    # HR reveals PII to HM
    rev = client.post(
        f"/api/candidates/{cand_id}/reveal-pii",
        json={"reveal_to_hm": True},
        headers=hr_h,
    )
    assert rev.status_code == 200
    assert rev.json()["pii"]["email"] == "budi.santoso@example.com"

    # Now HM can see PII when blind=false
    hm_detail = client.get(f"/api/candidates/{cand_id}?blind=false", headers=hm_h).json()
    assert hm_detail["pii"]["name"] == "Budi Santoso"

    # Audit log recorded
    log = db_session.query(AuditLog).filter(AuditLog.action == AuditAction.REVEAL_PII).first()
    assert log is not None
    assert log.target_id == cand_id
