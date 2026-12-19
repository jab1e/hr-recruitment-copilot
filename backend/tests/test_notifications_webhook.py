"""Tests for Stage 3: SMTP test email, Webhook alerts, and real-time triggers."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.routers.auth import seed_default_users
from tests.conftest import auth_headers


def test_webhook_settings_roundtrip_and_rbac(client: TestClient, db_session: Session):
    seed_default_users(db_session)
    hr_headers = auth_headers(client, "hr@kantor.local", "hradmin123")
    hm_headers = auth_headers(client, "hm@kantor.local", "hm123456")

    # HM forbidden
    assert (
        client.post(
            "/api/settings/notifications/test-email",
            headers=hm_headers,
            json={"to_email": "test@kantor.local"},
        ).status_code
        == 403
    )
    assert (
        client.post("/api/settings/notifications/test-webhook", headers=hm_headers).status_code
        == 403
    )

    # Save webhook settings
    put_res = client.put(
        "/api/settings/notifications",
        headers=hr_headers,
        json={
            "webhook_url": "https://example.com/webhook",
            "webhook_enabled": True,
            "webhook_events": ["escalation", "burnout_high_risk"],
        },
    )
    assert put_res.status_code == 200, put_res.text
    data = put_res.json()
    assert data["webhook_url"] == "https://example.com/webhook"
    assert data["webhook_enabled"] is True
    assert data["webhook_events"] == ["escalation", "burnout_high_risk"]


def test_test_email_mock_and_smtp_live(client: TestClient, db_session: Session, monkeypatch):
    seed_default_users(db_session)
    hr_headers = auth_headers(client, "hr@kantor.local", "hradmin123")

    # Mock mode (SMTP not configured)
    mock_res = client.post(
        "/api/settings/notifications/test-email",
        headers=hr_headers,
        json={"to_email": "hr-check@kantor.local"},
    )
    assert mock_res.status_code == 200, mock_res.text
    body = mock_res.json()
    assert body["ok"] is True
    assert body["mode"] == "mock"
    assert body["channel"] == "smtp"

    # Live mode with monkeypatched SMTP
    client.put(
        "/api/settings/notifications",
        headers=hr_headers,
        json={
            "smtp_host": "smtp.example.com",
            "smtp_port": 587,
            "smtp_from": "hr@example.com",
        },
    )

    sent: list[str] = []

    class DummySMTP:
        def __init__(self, host, port, timeout=10):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def starttls(self):
            pass

        def login(self, user, pwd):
            pass

        def send_message(self, msg):
            sent.append(msg["To"])

    monkeypatch.setattr("app.services.notification_service.smtplib.SMTP", DummySMTP)
    live_res = client.post(
        "/api/settings/notifications/test-email",
        headers=hr_headers,
        json={"to_email": "live@example.com"},
    )
    assert live_res.status_code == 200
    assert live_res.json()["ok"] is True
    assert live_res.json()["mode"] == "live"
    assert sent == ["live@example.com"]


def test_webhook_test_and_burnout_trigger(client: TestClient, db_session: Session, monkeypatch):
    seed_default_users(db_session)
    hr_headers = auth_headers(client, "hr@kantor.local", "hradmin123")

    # Empty URL -> ok=False
    empty_res = client.post("/api/settings/notifications/test-webhook", headers=hr_headers)
    assert empty_res.status_code == 200
    assert empty_res.json()["ok"] is False

    # Configure webhook
    client.put(
        "/api/settings/notifications",
        headers=hr_headers,
        json={
            "webhook_url": "https://hooks.example.com/hr",
            "webhook_enabled": True,
            "webhook_events": ["burnout_high_risk"],
        },
    )

    posted: list[dict] = []

    class DummyResp:
        status_code = 200
        text = "ok"

        def raise_for_status(self):
            pass

    def fake_post(url, json=None, timeout=5.0):
        posted.append({"url": url, "json": json})
        return DummyResp()

    monkeypatch.setattr("app.services.notification_service.httpx.post", fake_post)

    # Test webhook button
    test_res = client.post("/api/settings/notifications/test-webhook", headers=hr_headers)
    assert test_res.status_code == 200
    assert test_res.json()["ok"] is True
    assert len(posted) == 1

    # High-risk attendance CSV triggers burnout_high_risk webhook automatically
    csv_content = (
        "nama,divisi,tanggal,telat_menit,lembur_jam,status\n"
        "Andi,Engineering,2026-11-01,0,15,hadir\n"
        "Andi,Engineering,2026-11-02,0,18,hadir\n"
    ).encode("utf-8")
    att_res = client.post(
        "/api/analytics/attendance/analyze",
        headers=hr_headers,
        data={"title": "Absensi Test Webhook", "period_label": "Nov 2026"},
        files={"file": ("att.csv", csv_content, "text/csv")},
    )
    assert att_res.status_code == 201, att_res.text
    assert len(posted) == 2
    assert posted[1]["json"]["event"] == "burnout_high_risk"
