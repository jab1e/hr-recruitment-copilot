"""Tests for Phase 2: Active Employee Directory, onboarding conversion & H-30/H-7 reminders."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import OnboardingCase, User
from app.routers.auth import seed_default_users
from tests.conftest import auth_headers


def test_employee_crud_conversion_reminders_and_rbac(
    client: TestClient, db_session: Session, monkeypatch
):
    seed_default_users(db_session)
    hr_headers = auth_headers(client, "hr@kantor.local", "hradmin123")
    hm_headers = auth_headers(client, "hm@kantor.local", "hm123456")

    hr_user = db_session.query(User).filter(User.email == "hr@kantor.local").first()
    hm_user = db_session.query(User).filter(User.email == "hm@kantor.local").first()

    today = datetime.now(timezone.utc).date()
    in_5_days = (today + timedelta(days=5)).isoformat()
    in_20_days = (today + timedelta(days=20)).isoformat()

    # Create employee expiring in 5 days (H-7) assigned to HM
    e1 = client.post(
        "/api/employees",
        headers=hr_headers,
        json={
            "full_name": "Andi Wijaya",
            "position_title": "Backend Engineer",
            "department": "Engineering",
            "employment_type": "pkwt",
            "start_date": (today - timedelta(days=360)).isoformat(),
            "contract_end_date": in_5_days,
            "manager_id": hm_user.id,
        },
    )
    assert e1.status_code == 201, e1.text
    assert e1.json()["alert_level"] == "h7"

    # Convert from onboarding (expiring in 20 days -> H-30, not assigned to HM)
    case = OnboardingCase(
        employee_name="Sari Dewi",
        position_title="HR Specialist",
        start_date=today.isoformat(),
        portal_token="tok-emp-conv-1",
        status="completed",
        created_by=hr_user.id,
    )
    db_session.add(case)
    db_session.commit()

    conv = client.post(
        f"/api/employees/from-onboarding/{case.id}",
        headers=hr_headers,
        json={
            "employment_type": "pkwt",
            "department": "HR",
            "contract_end_date": in_20_days,
        },
    )
    assert conv.status_code == 201, conv.text
    assert conv.json()["alert_level"] == "h30"

    # Duplicate conversion -> 409
    dup = client.post(
        f"/api/employees/from-onboarding/{case.id}",
        headers=hr_headers,
        json={"employment_type": "pkwt"},
    )
    assert dup.status_code == 409

    # HM only sees own managed employee
    hm_list = client.get("/api/employees", headers=hm_headers)
    assert hm_list.status_code == 200
    assert len(hm_list.json()) == 1
    assert hm_list.json()[0]["full_name"] == "Andi Wijaya"

    # HM forbidden on HR-only actions
    assert client.post("/api/employees/reminders/run", headers=hm_headers).status_code == 403

    # Configure webhook & run reminders
    client.put(
        "/api/settings/notifications",
        headers=hr_headers,
        json={
            "webhook_url": "https://hooks.example.com/emp",
            "webhook_enabled": True,
            "webhook_events": ["contract_reminder"],
        },
    )
    posted: list[dict] = []

    class DummyResp:
        status_code = 200
        text = "ok"

        def raise_for_status(self):
            pass

    monkeypatch.setattr(
        "app.services.notification_service.httpx.post",
        lambda url, json=None, timeout=5.0: (posted.append(json), DummyResp())[1],
    )

    rem1 = client.post("/api/employees/reminders/run", headers=hr_headers)
    assert rem1.status_code == 200, rem1.text
    assert rem1.json()["h7_sent"] == 1
    assert rem1.json()["h30_sent"] == 1
    assert len(posted) == 2

    # Idempotent second run
    rem2 = client.post("/api/employees/reminders/run", headers=hr_headers)
    assert rem2.status_code == 200
    assert rem2.json()["h7_sent"] == 0
    assert rem2.json()["h30_sent"] == 0
