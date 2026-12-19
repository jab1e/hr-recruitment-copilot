"""Tests for Phase 3: Leave Tracker with annual quota (12 days) and HR/HM approval."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import AuditAction, AuditLog, User
from app.routers.auth import seed_default_users
from tests.conftest import auth_headers


def test_leave_quota_approval_and_hm_scoping(client: TestClient, db_session: Session):
    seed_default_users(db_session)
    hr_headers = auth_headers(client, "hr@kantor.local", "hradmin123")
    hm_headers = auth_headers(client, "hm@kantor.local", "hm123456")
    hm_user = db_session.query(User).filter(User.email == "hm@kantor.local").first()

    e1 = client.post(
        "/api/employees",
        headers=hr_headers,
        json={
            "full_name": "Budi Santoso",
            "position_title": "Engineer",
            "employment_type": "pkwtt",
            "start_date": "2025-01-01",
            "annual_leave_quota": 12,
            "manager_id": hm_user.id,
        },
    ).json()
    e2 = client.post(
        "/api/employees",
        headers=hr_headers,
        json={
            "full_name": "Tina Marlina",
            "position_title": "Finance",
            "employment_type": "pkwtt",
            "start_date": "2025-01-01",
            "annual_leave_quota": 12,
        },
    ).json()

    # Over quota (15 weekdays) -> 400
    over_res = client.post(
        "/api/leaves",
        headers=hr_headers,
        json={
            "employee_id": e1["id"],
            "leave_type": "annual",
            "start_date": "2026-12-01",
            "end_date": "2026-12-22",
            "reason": "Liburan panjang",
        },
    )
    assert over_res.status_code == 400

    # Valid annual leave (Mon-Wed = 3 days)
    req_res = client.post(
        "/api/leaves",
        headers=hm_headers,
        json={
            "employee_id": e1["id"],
            "leave_type": "annual",
            "start_date": "2026-12-07",
            "end_date": "2026-12-09",
            "reason": "Acara keluarga",
        },
    )
    assert req_res.status_code == 201, req_res.text
    leave_id = req_res.json()["id"]
    assert req_res.json()["days_count"] == 3

    # HM forbidden for unmanaged employee e2
    assert (
        client.post(
            "/api/leaves",
            headers=hm_headers,
            json={
                "employee_id": e2["id"],
                "leave_type": "sick",
                "start_date": "2026-12-07",
                "end_date": "2026-12-07",
                "reason": "Sakit",
            },
        ).status_code
        == 403
    )

    # Approve deducts balance from 12 -> 9
    dec_res = client.patch(
        f"/api/leaves/{leave_id}/decision",
        headers=hm_headers,
        json={"decision": "approved", "review_notes": "Disetujui"},
    )
    assert dec_res.status_code == 200
    assert dec_res.json()["status"] == "approved"

    bal_res = client.get("/api/leaves/balances?year=2026", headers=hm_headers)
    assert bal_res.status_code == 200
    assert len(bal_res.json()) == 1
    assert bal_res.json()[0]["used_days"] == 3
    assert bal_res.json()[0]["remaining_days"] == 9

    assert (
        db_session.query(AuditLog)
        .filter(AuditLog.action == AuditAction.LEAVE_DECIDED, AuditLog.target_id == leave_id)
        .first()
        is not None
    )
