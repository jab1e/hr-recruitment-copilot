"""Tests for Step 1: HR Letter Generator (/api/letters)."""

import json

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import AuditAction, AuditLog, Candidate, CandidateStage, Job, User, UserRole
from app.routers.auth import seed_default_users
from app.security import encrypt_pii
from tests.conftest import auth_headers


def test_hr_letters_workflow_and_rbac(client: TestClient, db_session: Session):
    seed_default_users(db_session)
    hr_headers = auth_headers(client, "hr@kantor.local", "hradmin123")
    hm_headers = auth_headers(client, "hm@kantor.local", "hm123456")

    hr_user = db_session.query(User).filter(User.role == UserRole.HR_ADMIN).first()
    assert hr_user is not None

    job = Job(
        title="Backend Engineer",
        department="Engineering",
        created_by=hr_user.id,
    )
    db_session.add(job)
    db_session.flush()

    candidate = Candidate(
        job_id=job.id,
        anon_code="CAND-001",
        stage=CandidateStage.OFFER,
        pii_vault_encrypted_json=encrypt_pii(
            json.dumps({"name": "Budi Santoso", "email": "budi@example.com"})
        ),
    )
    db_session.add(candidate)
    db_session.commit()

    # 1. Create offering_letter from candidate (auto-prefill recipient_name, position_title, department)
    res = client.post(
        "/api/letters",
        headers=hr_headers,
        json={
            "letter_type": "offering_letter",
            "candidate_id": candidate.id,
            "start_date": "2026-05-01",
            "salary_idr": 12000000,
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()
    assert data["recipient_name"] == "Budi Santoso"
    assert data["position_title"] == "Backend Engineer"
    assert data["department"] == "Engineering"
    assert "Rp 12.000.000" in data["rendered_markdown"]
    assert "SURAT PENAWARAN KERJA" in data["rendered_markdown"]
    letter_id = data["id"]

    # Audit log check
    audit = (
        db_session.query(AuditLog)
        .filter(
            AuditLog.action == AuditAction.HR_LETTER_GENERATED,
            AuditLog.target_id == letter_id,
        )
        .first()
    )
    assert audit is not None

    # 2. PKWT validation: end_date required
    bad_pkwt = client.post(
        "/api/letters",
        headers=hr_headers,
        json={
            "letter_type": "pkwt",
            "recipient_name": "Siti Aminah",
            "position_title": "QA Engineer",
            "start_date": "2026-05-01",
            "salary_idr": 9500000,
        },
    )
    assert bad_pkwt.status_code == 400

    ok_pkwt = client.post(
        "/api/letters",
        headers=hr_headers,
        json={
            "letter_type": "pkwt",
            "recipient_name": "Siti Aminah",
            "position_title": "QA Engineer",
            "start_date": "2026-05-01",
            "end_date": "2027-05-01",
            "salary_idr": 9500000,
        },
    )
    assert ok_pkwt.status_code == 201

    # 3. Export DOCX (starts with PK) and PDF (starts with %PDF-)
    docx_res = client.get(f"/api/letters/{letter_id}/docx", headers=hr_headers)
    assert docx_res.status_code == 200
    assert docx_res.content[:2] == b"PK"

    pdf_res = client.get(f"/api/letters/{letter_id}/pdf", headers=hr_headers)
    assert pdf_res.status_code == 200
    assert pdf_res.content[:5] == b"%PDF-"

    # 4. List and Get
    list_res = client.get("/api/letters", headers=hr_headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 2

    get_res = client.get(f"/api/letters/{letter_id}", headers=hr_headers)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == letter_id

    # 5. Hiring Manager RBAC -> 403
    assert client.get("/api/letters", headers=hm_headers).status_code == 403
    assert (
        client.post(
            "/api/letters",
            headers=hm_headers,
            json={
                "letter_type": "pkwtt",
                "recipient_name": "Test",
                "position_title": "Dev",
            },
        ).status_code
        == 403
    )
    assert client.get(f"/api/letters/{letter_id}/docx", headers=hm_headers).status_code == 403
    assert client.get(f"/api/letters/{letter_id}/pdf", headers=hm_headers).status_code == 403
