"""Stage 2: Audit Log Viewer filters/CSV export and UU PDP retention preview UI endpoints."""

import csv
import io
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    CVFile,
    Interview,
    Job,
    Candidate,
    OnboardingCase,
    OnboardingDocument,
    User,
    utcnow,
)
from tests.conftest import auth_headers


def _seed_audit_logs(db: Session) -> None:
    now = utcnow()
    rows = [
        ("reveal_pii", "Candidate", 1, now),
        ("stage_change", "Interview", 2, now - timedelta(days=1)),
        ("reveal_pii", "Interview", 3, now - timedelta(days=2)),
    ]
    for action, target_type, target_id, timestamp in rows:
        db.add(
            AuditLog(
                actor_id=None,
                action=action,
                target_type=target_type,
                target_id=target_id,
                details_json={"source": "test"},
                timestamp=timestamp,
            )
        )
    db.commit()


def test_audit_log_filters(client: TestClient, db_session: Session) -> None:
    hr_h = auth_headers(client, "hr@kantor.local", "hradmin123")
    _seed_audit_logs(db_session)

    all_logs = client.get("/api/settings/audit-logs", headers=hr_h)
    assert all_logs.status_code == 200
    assert len(all_logs.json()) == 3
    timestamps = [datetime.fromisoformat(row["timestamp"]) for row in all_logs.json()]
    assert timestamps == sorted(timestamps, reverse=True)

    by_action = client.get("/api/settings/audit-logs?action=reveal_pii", headers=hr_h)
    assert by_action.status_code == 200
    assert len(by_action.json()) == 2
    assert {row["action"] for row in by_action.json()} == {"reveal_pii"}

    by_target = client.get("/api/settings/audit-logs?target_type=Interview", headers=hr_h)
    assert by_target.status_code == 200
    assert len(by_target.json()) == 2
    assert {row["target_type"] for row in by_target.json()} == {"Interview"}

    combined = client.get(
        "/api/settings/audit-logs?action=reveal_pii&target_type=Interview", headers=hr_h
    )
    assert combined.status_code == 200
    assert len(combined.json()) == 1
    assert combined.json()[0]["target_id"] == 3

    today = utcnow().date().isoformat()
    yesterday = (utcnow() - timedelta(days=1)).date().isoformat()

    from_today = client.get(f"/api/settings/audit-logs?date_from={today}", headers=hr_h)
    assert from_today.status_code == 200
    assert len(from_today.json()) == 1
    assert from_today.json()[0]["action"] == "reveal_pii"

    to_yesterday = client.get(f"/api/settings/audit-logs?date_to={yesterday}", headers=hr_h)
    assert to_yesterday.status_code == 200
    assert len(to_yesterday.json()) == 2

    limited = client.get("/api/settings/audit-logs?limit=1", headers=hr_h)
    assert limited.status_code == 200
    assert len(limited.json()) == 1


def test_audit_log_csv_export(client: TestClient, db_session: Session) -> None:
    hr_h = auth_headers(client, "hr@kantor.local", "hradmin123")
    _seed_audit_logs(db_session)

    resp = client.get(
        "/api/settings/audit-logs/export/csv?action=reveal_pii", headers=hr_h
    )
    assert resp.status_code == 200
    assert "text/csv" in resp.headers["content-type"]
    assert "audit_logs.csv" in resp.headers["content-disposition"]
    assert resp.content.startswith(b"\xef\xbb\xbf")

    text = resp.content.decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0] == [
        "id",
        "timestamp",
        "actor_id",
        "action",
        "target_type",
        "target_id",
        "details_json",
    ]
    assert len(rows) == 3
    assert {row[3] for row in rows[1:]} == {"reveal_pii"}
    assert {row[4] for row in rows[1:]} == {"Candidate", "Interview"}


def test_retention_preview_classifications(client: TestClient, db_session: Session) -> None:
    hr_h = auth_headers(client, "hr@kantor.local", "hradmin123")
    hr_id = db_session.query(User).filter(User.email == "hr@kantor.local").first().id
    now = utcnow()

    job = Job(title="Backend Engineer")
    db_session.add(job)
    db_session.flush()
    candidate = Candidate(job_id=job.id, anon_code="ANON-001")
    db_session.add(candidate)
    db_session.flush()

    # Naive SQLite datetimes must be normalized to UTC before comparison.
    db_session.add(
        CVFile(
            candidate_id=candidate.id,
            original_filename="expired-cv.pdf",
            file_hash="hash-expired",
            expires_at=(now - timedelta(days=3)).replace(tzinfo=None),
        )
    )
    db_session.add(
        CVFile(
            candidate_id=candidate.id,
            original_filename="purged-cv.pdf",
            file_hash="hash-purged",
            expires_at=(now - timedelta(days=10)).replace(tzinfo=None),
            purged_at=now,
        )
    )
    db_session.add(
        Interview(
            job_id=job.id,
            candidate_id=candidate.id,
            audio_filename="soon.wav",
            audio_expires_at=(now + timedelta(days=5)).replace(tzinfo=None),
        )
    )
    db_session.add(
        Interview(
            job_id=job.id,
            candidate_id=candidate.id,
            audio_filename="purged.wav",
            audio_expires_at=(now - timedelta(days=1)).replace(tzinfo=None),
            audio_purged_at=now,
        )
    )

    case = OnboardingCase(
        employee_name="Andi",
        position_title="Backend Engineer",
        portal_token="portal-token-001",
        created_by=hr_id,
    )
    db_session.add(case)
    db_session.flush()
    db_session.add(
        OnboardingDocument(
            case_id=case.id,
            doc_type="ktp",
            label="KTP aktif",
            expires_at=(now + timedelta(days=60)).replace(tzinfo=None),
        )
    )
    db_session.add(
        OnboardingDocument(
            case_id=case.id,
            doc_type="kk",
            label="KK purged",
            expires_at=(now - timedelta(days=2)).replace(tzinfo=None),
            purged_at=now,
        )
    )
    db_session.commit()

    resp = client.get("/api/settings/retention/preview", headers=hr_h)
    assert resp.status_code == 200
    body = resp.json()
    assert body["retention_days"] == 90
    assert body["expired_count"] == 1
    assert body["expiring_soon_count"] == 1
    assert body["active_tracked_count"] == 3
    assert len(body["items"]) == 3

    categories = {item["category"] for item in body["items"]}
    assert categories == {"cv_file", "interview_audio", "onboarding_document"}

    expires = [datetime.fromisoformat(item["expires_at"]) for item in body["items"]]
    assert expires == sorted(expires)

    by_category = {item["category"]: item for item in body["items"]}
    cv = by_category["cv_file"]
    assert cv["is_expired"] is True
    assert cv["days_remaining"] <= -1
    assert cv["label"] == "expired-cv.pdf"

    audio = by_category["interview_audio"]
    assert audio["is_expired"] is False
    assert 0 <= audio["days_remaining"] <= 5
    assert audio["label"] == "soon.wav"

    doc = by_category["onboarding_document"]
    assert doc["is_expired"] is False
    assert doc["days_remaining"] >= 50
    assert doc["label"] == "KTP aktif"


def test_retention_preview_respects_soon_days(client: TestClient, db_session: Session) -> None:
    hr_h = auth_headers(client, "hr@kantor.local", "hradmin123")
    hr_id = db_session.query(User).filter(User.email == "hr@kantor.local").first().id
    now = utcnow()

    job = Job(title="Data Engineer")
    db_session.add(job)
    db_session.flush()
    candidate = Candidate(job_id=job.id, anon_code="ANON-002")
    db_session.add(candidate)
    db_session.flush()
    db_session.add(
        CVFile(
            candidate_id=candidate.id,
            original_filename="soon-cv.pdf",
            file_hash="hash-soon",
            expires_at=(now + timedelta(days=20)).replace(tzinfo=None),
        )
    )
    case = OnboardingCase(
        employee_name="Budi",
        position_title="Data Engineer",
        portal_token="portal-token-002",
        created_by=hr_id,
    )
    db_session.add(case)
    db_session.flush()
    db_session.add(
        OnboardingDocument(
            case_id=case.id,
            doc_type="ktp",
            label="KTP 20 hari",
            expires_at=(now + timedelta(days=20)).replace(tzinfo=None),
        )
    )
    db_session.commit()

    default = client.get("/api/settings/retention/preview", headers=hr_h).json()
    assert default["expiring_soon_count"] == 0

    widened = client.get("/api/settings/retention/preview?soon_days=30", headers=hr_h).json()
    assert widened["expiring_soon_count"] == 2


def test_hiring_manager_forbidden(client: TestClient, db_session: Session) -> None:
    hm_h = auth_headers(client, "hm@kantor.local", "hm123456")
    _seed_audit_logs(db_session)

    for path in (
        "/api/settings/audit-logs",
        "/api/settings/audit-logs/export/csv",
        "/api/settings/retention/preview",
    ):
        resp = client.get(path, headers=hm_h)
        assert resp.status_code == 403, f"{path}: {resp.text}"
