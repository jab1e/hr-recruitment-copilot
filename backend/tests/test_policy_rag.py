"""Tests for Step 2: HR Policy Copilot (/api/policies)."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import AuditAction, AuditLog
from app.routers.auth import seed_default_users
from tests.conftest import auth_headers


def test_policy_rag_workflow_and_rbac(client: TestClient, db_session: Session):
    seed_default_users(db_session)
    hr_headers = auth_headers(client, "hr@kantor.local", "hradmin123")
    hm_headers = auth_headers(client, "hm@kantor.local", "hm123456")

    pp_text = (
        "BAB I KETENTUAN UMUM\n"
        "Peraturan Perusahaan ini berlaku bagi seluruh karyawan tetap dan kontrak.\n\n"
        "Pasal 12 Cuti Tahunan\n"
        "Karyawan yang telah bekerja selama 12 bulan berturut-turut berhak atas cuti tahunan sebanyak 12 hari kerja.\n\n"
        "Pasal 18 Lembur dan Kompensasi\n"
        "Kerja lembur harus disetujui atasan langsung dan dibayarkan sesuai ketentuan ketenagakerjaan."
    ).encode("utf-8")

    # 1. HM cannot upload (403)
    hm_upload = client.post(
        "/api/policies/upload",
        headers=hm_headers,
        data={"title": "PP 2026", "category": "Peraturan Perusahaan"},
        files={"file": ("pp2026.txt", pp_text, "text/plain")},
    )
    assert hm_upload.status_code == 403

    # 2. HR uploads PP -> 201 + AuditLog(POLICY_UPLOADED)
    hr_upload = client.post(
        "/api/policies/upload",
        headers=hr_headers,
        data={"title": "PP 2026", "category": "Peraturan Perusahaan"},
        files={"file": ("pp2026.txt", pp_text, "text/plain")},
    )
    assert hr_upload.status_code == 201, hr_upload.text
    doc_data = hr_upload.json()
    assert doc_data["chunk_count"] >= 3
    doc_id = doc_data["id"]

    audit = (
        db_session.query(AuditLog)
        .filter(
            AuditLog.action == AuditAction.POLICY_UPLOADED,
            AuditLog.target_id == doc_id,
        )
        .first()
    )
    assert audit is not None

    # 3. HM can list policies
    list_res = client.get("/api/policies", headers=hm_headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    # 4. HM asks about cuti tahunan -> gets Pasal 12 citation
    ask_res = client.post(
        "/api/policies/ask",
        headers=hm_headers,
        json={"question": "Berapa hari hak cuti tahunan karyawan?"},
    )
    assert ask_res.status_code == 200, ask_res.text
    ask_data = ask_res.json()
    assert len(ask_data["citations"]) >= 1
    assert any("Pasal 12" in c["section_label"] for c in ask_data["citations"])

    # 5. Out-of-context question -> empty citations + polite Indonesian fallback
    unrelated_res = client.post(
        "/api/policies/ask",
        headers=hm_headers,
        json={"question": "Bagaimana cara membuat roket luar angkasa?"},
    )
    assert unrelated_res.status_code == 200
    unrelated_data = unrelated_res.json()
    assert unrelated_data["citations"] == []
    assert "Maaf" in unrelated_data["answer"]

    # 6. HM cannot delete (403), HR can delete (204)
    assert client.delete(f"/api/policies/{doc_id}", headers=hm_headers).status_code == 403
    assert client.delete(f"/api/policies/{doc_id}", headers=hr_headers).status_code == 204
