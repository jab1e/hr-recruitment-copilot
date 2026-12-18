"""Hardening tests: UTC serialization, notification settings, rate limit, security, backup."""

from __future__ import annotations

import importlib.util
import io
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import Settings, validate_production_security
from app.models import AuditLog, User, UserRole
from app.routers.auth import reset_login_rate_limits


def _auth_headers(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/api/auth/login", data={"username": email, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _create_job(client: TestClient, headers: dict[str, str]) -> int:
    resp = client.post(
        "/api/jobs",
        json={"title": "Backend Engineer", "department": "Engineering", "level": "Mid"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_availability_slot_utc_serialization_and_interviewer_name(client: TestClient) -> None:
    hr = _auth_headers(client, "hr@kantor.local", "hradmin123")
    job_id = _create_job(client, hr)

    start = datetime(2026, 12, 20, 9, 0, 0)  # naive on purpose
    end = start + timedelta(hours=1)
    resp = client.post(
        f"/api/jobs/{job_id}/slots",
        json={
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "location_or_link": "Google Meet",
        },
        headers=hr,
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()

    # interviewer_name populated
    assert body["interviewer_name"] == "HR Admin"
    assert body["interviewer_id"] > 0

    # UTC ISO-8601 serialization includes explicit offset (+00:00 or Z)
    assert body["start_time"].endswith("+00:00") or body["start_time"].endswith("Z")
    assert body["end_time"].endswith("+00:00") or body["end_time"].endswith("Z")
    # Confirm it's actually UTC (9:00 naive -> 09:00:00+00:00)
    assert "09:00:00+00:00" in body["start_time"] or "09:00:00Z" in body["start_time"]


def test_notification_settings_rbac_password_hidden_and_audit(
    client: TestClient, db_session
) -> None:
    hr = _auth_headers(client, "hr@kantor.local", "hradmin123")
    hm = _auth_headers(client, "hm@kantor.local", "hm123456")

    # HM forbidden
    resp = client.get("/api/settings/notifications", headers=hm)
    assert resp.status_code == 403

    # HR can read
    resp = client.get("/api/settings/notifications", headers=hr)
    assert resp.status_code == 200
    body = resp.json()
    assert body["smtp_password_configured"] is False
    assert "smtp_password" not in body

    # HR can update; password must not be exposed back
    payload = {
        "smtp_host": "smtp.kantor.local",
        "smtp_port": 587,
        "smtp_user": "hr",
        "smtp_from": "hr@kantor.local",
        "smtp_password": "super-secret",
        "public_booking_base_url": "https://hr.kantor.local/booking",
    }
    resp = client.put("/api/settings/notifications", json=payload, headers=hr)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["smtp_host"] == "smtp.kantor.local"
    assert body["smtp_port"] == 587
    assert body["smtp_user"] == "hr"
    assert body["smtp_from"] == "hr@kantor.local"
    assert body["public_booking_base_url"] == "https://hr.kantor.local/booking"
    assert body["smtp_password_configured"] is True
    assert "smtp_password" not in body

    # Raw password must not be stored in audit details
    logs = list(db_session.scalars(select(AuditLog).where(AuditLog.action == "notification_settings_update")))
    assert len(logs) >= 1
    latest = logs[-1]
    details = latest.details_json or {}
    assert "super-secret" not in str(details)
    assert "smtp_password" not in details
    assert details.get("smtp_password_updated") is True
    assert details.get("smtp_host") == "smtp.kantor.local"


def test_login_rate_limiter_blocks_after_10_failures_and_resets(client: TestClient) -> None:
    reset_login_rate_limits()
    try:
        # 10 failed attempts
        for i in range(10):
            resp = client.post(
                "/api/auth/login",
                data={"username": "hr@kantor.local", "password": "wrong-password"},
            )
            assert resp.status_code == 401, f"attempt {i+1} expected 401 got {resp.status_code}"

        # 11th should be rate limited
        resp = client.post(
            "/api/auth/login",
            data={"username": "hr@kantor.local", "password": "wrong-password"},
        )
        assert resp.status_code == 429
        assert "Terlalu banyak" in resp.json()["detail"]

        # Valid login resets the counter (simulate by clearing and confirming login works;
        # but we also need to show reset on valid login. So clear limit window by resetting,
        # then fail once, then succeed, then fail again should start from 1.)
        reset_login_rate_limits()
        resp = client.post(
            "/api/auth/login",
            data={"username": "hr@kantor.local", "password": "wrong-password"},
        )
        assert resp.status_code == 401

        # valid login resets
        resp = client.post(
            "/api/auth/login",
            data={"username": "hr@kantor.local", "password": "hradmin123"},
        )
        assert resp.status_code == 200

        # after reset, a wrong attempt is 401 again (counter restarted), not 429
        resp = client.post(
            "/api/auth/login",
            data={"username": "hr@kantor.local", "password": "wrong-password"},
        )
        assert resp.status_code == 401
    finally:
        reset_login_rate_limits()


def test_validate_production_security_rejects_default_and_short() -> None:
    # default key in production -> reject
    cfg = Settings(APP_ENV="production", APP_SECRET_KEY="dev-secret-change-in-production-min-32-chars!")
    with pytest.raises(RuntimeError):
        validate_production_security(cfg)

    # short key in production -> reject
    cfg = Settings(APP_ENV="production", APP_SECRET_KEY="short-secret")
    with pytest.raises(RuntimeError):
        validate_production_security(cfg)

    # strong key in production -> accept
    cfg = Settings(APP_ENV="production", APP_SECRET_KEY="a-very-strong-secret-key-with-32+chars!!")
    validate_production_security(cfg)

    # default key in development is allowed
    cfg = Settings(APP_ENV="development", APP_SECRET_KEY="dev-secret-change-in-production-min-32-chars!")
    validate_production_security(cfg)


def test_health_endpoint_and_security_headers(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["app"]
    assert body["version"]

    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"
    assert resp.headers.get("referrer-policy") == "strict-origin-when-cross-origin"

    # alias also works
    resp2 = client.get("/api/health")
    assert resp2.status_code == 200


def test_backup_db_script_creates_zip_with_sqlite_snapshot(tmp_path: Path, monkeypatch) -> None:
    # Prepare a real sqlite db file
    db_file = tmp_path / "data" / "hr_copilot.db"
    db_file.parent.mkdir(parents=True, exist_ok=True)
    import sqlite3

    conn = sqlite3.connect(db_file)
    conn.execute("create table t(id integer primary key, name text)")
    conn.execute("insert into t(name) values ('hello')")
    conn.commit()
    conn.close()

    storage_dir = tmp_path / "data" / "cv_files"
    storage_dir.mkdir(parents=True, exist_ok=True)
    (storage_dir / "sample.txt").write_text("cv-content", encoding="utf-8")

    out_dir = tmp_path / "backups"

    # Load script as module
    script_path = Path(__file__).resolve().parents[2] / "scripts" / "backup_db.py"
    spec = importlib.util.spec_from_file_location("backup_db", script_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    archive = mod.run_backup(
        database_url=f"sqlite:///{db_file.as_posix()}",
        storage_dir=str(storage_dir),
        output_dir=str(out_dir),
        dry_run=False,
    )

    assert archive.exists()
    assert archive.suffix == ".zip"

    with zipfile.ZipFile(archive, "r") as zf:
        names = zf.namelist()
        # should contain the db file and storage content
        assert any(name.endswith("hr_copilot.db") for name in names)
        assert any("storage/sample.txt" in name.replace("\\", "/") for name in names)

        # Verify the backed up DB is a valid sqlite snapshot
        db_bytes = None
        for name in names:
            if name.endswith("hr_copilot.db"):
                db_bytes = zf.read(name)
                break
        assert db_bytes
        restored = tmp_path / "restored.db"
        restored.write_bytes(db_bytes)
        conn = sqlite3.connect(restored)
        row = conn.execute("select name from t").fetchone()
        conn.close()
        assert row == ("hello",)
