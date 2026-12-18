"""Tests for Step 3: Onboarding Document Checklist & Verifier (/api/onboarding)."""

from datetime import timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import AuditAction, AuditLog, OnboardingDocument, utcnow
from app.routers.auth import seed_default_users
from app.services.retention import run_retention
from tests.conftest import auth_headers


def test_onboarding_workflow_retention_and_rbac(client: TestClient, db_session: Session):
    seed_default_users(db_session)
    hr_headers = auth_headers(client, "hr@kantor.local", "hradmin123")
    hm_headers = auth_headers(client, "hm@kantor.local", "hm123456")

    # 1. Create onboarding case (HR only)
    create_res = client.post(
        "/api/onboarding",
        headers=hr_headers,
        json={
            "employee_name": "Dewi Lestari",
            "position_title": "Product Designer",
            "start_date": "2026-06-01",
        },
    )
    assert create_res.status_code == 201, create_res.text
    case = create_res.json()
    case_id = case["id"]
    token = case["portal_token"]
    assert len(case["documents"]) == 5
    assert len(case["milestones_json"]) == 3
    assert case["status"] == "pending_docs"

    assert (
        db_session.query(AuditLog)
        .filter(AuditLog.action == AuditAction.ONBOARDING_CREATED, AuditLog.target_id == case_id)
        .first()
        is not None
    )

    # 2. Public portal GET without login
    pub_get = client.get(f"/api/public/onboarding/{token}")
    assert pub_get.status_code == 200
    assert pub_get.json()["employee_name"] == "Dewi Lestari"

    # 3. Public upload: broken/tiny file -> needs_reupload
    bad_upload = client.post(
        f"/api/public/onboarding/{token}/upload/ktp",
        files={"file": ("ktp.pdf", b"tiny", "application/pdf")},
    )
    assert bad_upload.status_code == 200
    assert bad_upload.json()["status"] == "needs_reupload"

    # 4. Public upload: valid PDF for all 5 docs -> uploaded
    valid_pdf = b"%PDF-1.4\n" + b"0" * 150
    for doc in case["documents"]:
        up_res = client.post(
            f"/api/public/onboarding/{token}/upload/{doc['doc_type']}",
            files={"file": (f"{doc['doc_type']}.pdf", valid_pdf, "application/pdf")},
        )
        assert up_res.status_code == 200, up_res.text
        assert up_res.json()["status"] == "uploaded"

    # 5. HR verifies all 5/5 -> case status becomes completed + audit log
    for doc in case["documents"]:
        ver_res = client.patch(
            f"/api/onboarding/{case_id}/documents/{doc['id']}",
            headers=hr_headers,
            json={"status": "verified"},
        )
        assert ver_res.status_code == 200, ver_res.text
        last_case = ver_res.json()

    assert last_case["status"] == "completed"
    assert (
        db_session.query(AuditLog)
        .filter(AuditLog.action == AuditAction.ONBOARDING_DOC_VERIFIED)
        .count()
        >= 5
    )

    # 6. Toggle milestone
    milestones = last_case["milestones_json"]
    milestones[0]["completed"] = True
    ms_res = client.patch(
        f"/api/onboarding/{case_id}/milestones",
        headers=hr_headers,
        json={"milestones_json": milestones},
    )
    assert ms_res.status_code == 200
    assert ms_res.json()["milestones_json"][0]["completed"] is True

    # 7. Retention purge for expired OnboardingDocument
    first_doc = db_session.query(OnboardingDocument).filter(OnboardingDocument.case_id == case_id).first()
    assert first_doc is not None and first_doc.storage_path is not None
    stored_path = Path(first_doc.storage_path)
    assert stored_path.exists()
    first_doc.expires_at = utcnow() - timedelta(days=1)
    db_session.commit()

    purged = run_retention(db_session)
    assert purged >= 1
    db_session.refresh(first_doc)
    assert first_doc.purged_at is not None
    assert not stored_path.exists()
    assert (
        db_session.query(AuditLog)
        .filter(AuditLog.action == AuditAction.ONBOARDING_PURGE, AuditLog.target_id == first_doc.id)
        .first()
        is not None
    )

    # 8. Hiring Manager RBAC -> 403
    assert client.get("/api/onboarding", headers=hm_headers).status_code == 403
    assert (
        client.post(
            "/api/onboarding",
            headers=hm_headers,
            json={"employee_name": "X", "position_title": "Y"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/onboarding/{case_id}/documents/{first_doc.id}",
            headers=hm_headers,
            json={"status": "verified"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/onboarding/{case_id}/milestones",
            headers=hm_headers,
            json={"milestones_json": milestones},
        ).status_code
        == 403
    )
