"""Regression tests for the 5 confirmed medium security audit findings."""

from __future__ import annotations

import io
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy.orm import Session

from app.config import Settings, validate_production_security
from app.models import AvailabilitySlot, Candidate, Job, ScheduleInvite, User
from app.services.analytics_service import export_survey_xlsx
from app.services.export import export_interview_guide_pdf
from app.services.scheduling_service import book_or_reschedule_slot


def test_validate_production_security_rejects_placeholders_and_non_dev_envs() -> None:
    for env in ("production", "staging", "prod"):
        with pytest.raises(RuntimeError):
            validate_production_security(
                Settings(APP_ENV=env, APP_SECRET_KEY="change-me-to-a-random-secret-min-32-chars")
            )
        with pytest.raises(RuntimeError):
            validate_production_security(
                Settings(APP_ENV=env, APP_SECRET_KEY="dev-secret-change-in-production-min-32-chars!")
            )
        with pytest.raises(RuntimeError):
            validate_production_security(Settings(APP_ENV=env, APP_SECRET_KEY="   "))

    validate_production_security(
        Settings(APP_ENV="development", APP_SECRET_KEY="dev-secret-change-in-production-min-32-chars!")
    )
    validate_production_security(
        Settings(APP_ENV="production", APP_SECRET_KEY="a-very-strong-random-secret-key-at-least-32-chars!!")
    )


def test_jwt_revoked_after_password_or_role_change(client: TestClient) -> None:
    login_resp = client.post(
        "/api/auth/login",
        data={"username": "hr@kantor.local", "password": "hradmin123"},
    )
    assert login_resp.status_code == 200
    old_token = login_resp.json()["access_token"]
    old_headers = {"Authorization": f"Bearer {old_token}"}

    me_before = client.get("/api/auth/me", headers=old_headers)
    assert me_before.status_code == 200
    user_id = me_before.json()["id"]

    patch_resp = client.patch(
        f"/api/auth/users/{user_id}",
        headers=old_headers,
        json={"password": "newStrongPassword!123"},
    )
    assert patch_resp.status_code == 200

    me_after = client.get("/api/auth/me", headers=old_headers)
    assert me_after.status_code == 401

    new_login = client.post(
        "/api/auth/login",
        data={"username": "hr@kantor.local", "password": "newStrongPassword!123"},
    )
    assert new_login.status_code == 200
    new_headers = {"Authorization": f"Bearer {new_login.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=new_headers).status_code == 200


def test_excel_exports_neutralize_formula_injection() -> None:
    report = SimpleNamespace(
        title='=CMD|" /C calc"!A0',
        survey_type="+survey",
        original_filename="@evil.xlsx",
        total_responses=1,
        sentiment_breakdown_json={"positive": 1, "neutral": 0, "negative": 0},
        summary_id="-2+3+cmd",
        actionable_insights_json=["=SUM(A1:A2)"],
        themes_json=[{"theme": "=HYPERLINK('http://x')", "count": 1, "sentiment": "positive", "sample_quotes": ["@quote"]}],
        division_breakdown_json=[],
    )
    xlsx_bytes = export_survey_xlsx(report)
    wb = load_workbook(io.BytesIO(xlsx_bytes))
    ws = wb["Ringkasan"]
    assert ws["B2"].value.startswith("'")
    assert ws["B3"].value.startswith("'")
    assert ws["B4"].value.startswith("'")
    assert ws["B9"].value.startswith("'")
    assert ws["B12"].value.startswith("'")
    ws_t = wb["Tema Utama"]
    assert ws_t["A2"].value.startswith("'")
    assert ws_t["D2"].value.startswith("'")


def test_interview_guide_pdf_escapes_reportlab_markup() -> None:
    job = SimpleNamespace(title="Engineer <font color=red>Injected</font>")
    candidate = SimpleNamespace(
        anon_code="CAND-<1>",
        pii=None,
        weighted_score=85,
        match_tier="strong_fit",
        gap_summary_id="Summary <unclosed> & <b>tag</b>",
        screening=SimpleNamespace(suggested_questions_json=["Q1 <img src=x> & check?"]),
    )
    rubric = SimpleNamespace(interview_questions_json=[{"question": "STAR <script>alert(1)</script>"}])
    pdf_bytes = export_interview_guide_pdf(job, rubric, candidate, blind=True)
    assert pdf_bytes.startswith(b"%PDF-")


def test_slot_booking_atomic_claim_blocks_double_booking(db_session: Session) -> None:
    hr = db_session.query(User).filter_by(email="hr@kantor.local").first()
    if hr is None:
        hr = User(email="hr_race@kantor.local", password_hash="x", name="HR", role="hr_admin", is_active=True)
        db_session.add(hr)
        db_session.flush()
    job = Job(title="QA Race Test", department="Tech", created_by=hr.id)
    db_session.add(job)
    db_session.flush()

    c1 = Candidate(job_id=job.id, anon_code="RC-1")
    c2 = Candidate(job_id=job.id, anon_code="RC-2")
    db_session.add_all([c1, c2])
    db_session.flush()

    start = datetime.now(timezone.utc) + timedelta(days=2)
    slot = AvailabilitySlot(
        job_id=job.id,
        interviewer_id=hr.id,
        start_time=start,
        end_time=start + timedelta(hours=1),
        is_booked=False,
    )
    db_session.add(slot)
    db_session.flush()

    inv1 = ScheduleInvite(job_id=job.id, candidate_id=c1.id, token="tok-race-1", status="sent")
    inv2 = ScheduleInvite(job_id=job.id, candidate_id=c2.id, token="tok-race-2", status="sent")
    db_session.add_all([inv1, inv2])
    db_session.commit()

    book_or_reschedule_slot(db_session, inv1, slot.id, actor_id=hr.id)
    with pytest.raises(ValueError, match="sudah dipesan"):
        book_or_reschedule_slot(db_session, inv2, slot.id, actor_id=hr.id)


def test_requirements_txt_uses_exact_pins_and_dockerfile_has_no_unpinned_deps() -> None:
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    req_lines = [
        line.strip()
        for line in (root / "backend" / "requirements.txt").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert req_lines
    assert any(line.startswith("psycopg[binary]==") for line in req_lines)
    for line in req_lines:
        assert "==" in line, f"Unpinned requirement: {line}"
        assert ">=" not in line and "~=" not in line, f"Range bound found: {line}"

    dockerfile = (root / "backend" / "Dockerfile").read_text(encoding="utf-8")
    assert ">=" not in dockerfile


def test_docker_compose_requires_postgres_password_without_default() -> None:
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    compose = (root / "docker-compose.yml").read_text(encoding="utf-8")
    assert "${POSTGRES_PASSWORD:?" in compose
    assert "${POSTGRES_PASSWORD:-" not in compose
    assert "hr_copilot_password" not in compose
