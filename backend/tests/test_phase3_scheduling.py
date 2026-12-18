"""Pengujian penjadwalan, undangan, follow-up, dan kalender Phase 3."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.main import app
from app.models import (
    AuditAction,
    AuditLog,
    AvailabilitySlot,
    Candidate,
    CandidateStage,
    FollowupMessageLog,
    Interview,
    Job,
    ScheduleInvite,
    User,
    UserRole,
)
from app.security import get_current_user
from app.services.scheduling_service import (
    ESCALATION_REASON_FOLLOWUP,
    detect_sensitive_topic,
    generate_ics_bytes,
)


def _future(hours: int) -> datetime:
    return datetime.now(timezone.utc) + timedelta(hours=hours)


@pytest.fixture()
def phase3_context(client: TestClient, db_session: Session):
    """Siapkan aktor, lowongan, kandidat, dan override autentikasi uji."""
    admin = db_session.scalar(
        select(User).where(User.role == UserRole.HR_ADMIN).limit(1)
    )
    hiring_manager = db_session.scalar(
        select(User).where(User.role == UserRole.HIRING_MANAGER).limit(1)
    )
    assert admin is not None, "HR Admin bawaan harus tersedia"
    assert hiring_manager is not None, "Hiring Manager bawaan harus tersedia"

    other_hm = User(
        email=f"hm-lain-{uuid4().hex[:8]}@contoh.id",
        name="Manajer Lain",
        role=UserRole.HIRING_MANAGER,
        password_hash="hash-uji",
        is_active=True,
    )
    job = Job(
        title="Analis Produk",
        department="Produk",
        level="Menengah",
        status="open",
        blind_screening_default=False,
        assigned_hm_id=hiring_manager.id,
        created_by=admin.id,
    )
    db_session.add_all([other_hm, job])
    db_session.flush()
    candidate = Candidate(
        job_id=job.id,
        anon_code="K-PHASE3-001",
        stage=CandidateStage.SHORTLISTED,
    )
    db_session.add(candidate)
    db_session.commit()

    identity: dict[str, User] = {"user": admin}
    app.dependency_overrides[get_current_user] = lambda: identity["user"]

    yield {
        "client": client,
        "db": db_session,
        "admin": admin,
        "hm": hiring_manager,
        "other_hm": other_hm,
        "identity": identity,
        "job": job,
        "candidate": candidate,
    }
    app.dependency_overrides.pop(get_current_user, None)


def _create_slot(
    ctx: dict,
    start_time: datetime,
    *,
    hours: int = 1,
    location: str = "Google Meet / Kantor",
    as_user: User | None = None,
) -> dict:
    client: TestClient = ctx["client"]
    previous = ctx["identity"]["user"]
    if as_user is not None:
        ctx["identity"]["user"] = as_user
    response = client.post(
        f"/api/jobs/{ctx['job'].id}/slots",
        json={
            "start_time": start_time.isoformat(),
            "end_time": (start_time + timedelta(hours=hours)).isoformat(),
            "location_or_link": location,
        },
    )
    ctx["identity"]["user"] = previous
    assert response.status_code == 201, response.text
    return response.json()


def _create_invite(ctx: dict) -> dict:
    client: TestClient = ctx["client"]
    ctx["identity"]["user"] = ctx["admin"]
    response = client.post(
        f"/api/candidates/{ctx['candidate'].id}/invite",
        json={"channel": "email"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _book(ctx: dict, token: str, slot_id: int) -> dict:
    response: TestClient = ctx["client"].post(
        f"/api/public/booking/{token}/book",
        json={"slot_id": slot_id},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_slot_crud_and_rbac(phase3_context: dict) -> None:
    client: TestClient = phase3_context["client"]
    job: Job = phase3_context["job"]

    slot = _create_slot(phase3_context, _future(48))
    assert slot["job_id"] == job.id
    assert slot["is_booked"] is False

    # Hiring Manager yang ditugaskan boleh melihat dan menambah slot.
    phase3_context["identity"]["user"] = phase3_context["hm"]
    listed = client.get(f"/api/jobs/{job.id}/slots")
    assert listed.status_code == 200, listed.text
    assert [item["id"] for item in listed.json()] == [slot["id"]]
    _create_slot(phase3_context, _future(72), as_user=phase3_context["hm"])

    # Hiring Manager yang tidak ditugaskan ditolak.
    phase3_context["identity"]["user"] = phase3_context["other_hm"]
    assert client.get(f"/api/jobs/{job.id}/slots").status_code == 403
    assert client.post(
        f"/api/jobs/{job.id}/slots",
        json={"start_time": _future(96).isoformat(), "end_time": _future(97).isoformat()},
    ).status_code == 403
    assert client.delete(f"/api/slots/{slot['id']}").status_code == 403

    phase3_context["identity"]["user"] = phase3_context["admin"]
    assert client.delete(f"/api/slots/{slot['id']}").status_code == 204
    assert client.delete(f"/api/slots/{slot['id']}").status_code == 404

    # Slot yang sudah dipesan tidak boleh dihapus.
    invite = _create_invite(phase3_context)
    booked_slot = _create_slot(phase3_context, _future(120))
    _book(phase3_context, invite["token"], booked_slot["id"])
    conflict = client.delete(f"/api/slots/{booked_slot['id']}")
    assert conflict.status_code == 409


def test_invite_public_self_booking_and_rescheduling(phase3_context: dict) -> None:
    client: TestClient = phase3_context["client"]
    db: Session = phase3_context["db"]
    job: Job = phase3_context["job"]
    candidate: Candidate = phase3_context["candidate"]

    invite = _create_invite(phase3_context)
    assert invite["status"] == "sent"
    assert len(invite["token"]) >= 32
    invite_audit = db.scalar(
        select(AuditLog).where(
            AuditLog.action == AuditAction.INVITE_SENT,
            AuditLog.target_id == invite["id"],
        )
    )
    assert invite_audit is not None

    first_slot = _create_slot(phase3_context, _future(24))
    second_slot = _create_slot(phase3_context, _future(72))

    public = client.get(f"/api/public/booking/{invite['token']}")
    assert public.status_code == 200, public.text
    public_body = public.json()
    assert public_body["job_title"] == job.title
    assert [item["id"] for item in public_body["available_slots"]] == [
        first_slot["id"],
        second_slot["id"],
    ]
    assert "pii_vault_encrypted_json" not in public_body
    assert "weighted_score" not in public_body

    booked = _book(phase3_context, invite["token"], first_slot["id"])
    assert booked["status"] == "booked"
    assert booked["booked_slot"]["id"] == first_slot["id"]
    assert booked["interview_id"] is not None

    db.refresh(candidate)
    assert candidate.stage == CandidateStage.INTERVIEW
    interview = db.get(Interview, booked["interview_id"])
    assert interview is not None
    assert interview.status == "scheduled"
    assert as_utc_for_test(interview.scheduled_at) == as_utc_for_test(first_slot["start_time"])
    slot_row = db.get(AvailabilitySlot, first_slot["id"])
    assert slot_row is not None and slot_row.is_booked is True

    rescheduled = _book(phase3_context, invite["token"], second_slot["id"])
    assert rescheduled["status"] == "rescheduled"
    assert rescheduled["booked_slot"]["id"] == second_slot["id"]
    assert db.get(AvailabilitySlot, first_slot["id"]).is_booked is False
    assert db.get(AvailabilitySlot, second_slot["id"]).is_booked is True

    updated_public = client.get(f"/api/public/booking/{invite['token']}")
    assert updated_public.json()["status"] == "rescheduled"
    assert updated_public.json()["booked_slot"]["id"] == second_slot["id"]
    assert [item["id"] for item in updated_public.json()["available_slots"]] == [
        first_slot["id"]
    ]

    audit = db.scalar(
        select(AuditLog).where(
            AuditLog.action == AuditAction.SLOT_BOOKED,
            AuditLog.target_id == invite["id"],
        )
    )
    assert audit is not None


def test_followup_twice_escalates_to_hr(phase3_context: dict) -> None:
    client: TestClient = phase3_context["client"]
    db: Session = phase3_context["db"]

    invite = _create_invite(phase3_context)
    phase3_context["identity"]["user"] = phase3_context["admin"]

    first = client.post(f"/api/invites/{invite['id']}/followup")
    assert first.status_code == 200, first.text
    assert first.json()["followup_count"] == 1
    assert first.json()["status"] == "sent"

    second = client.post(f"/api/invites/{invite['id']}/followup")
    assert second.status_code == 200, second.text
    assert second.json()["followup_count"] == 2
    assert second.json()["status"] == "escalated_to_hr"
    assert second.json()["escalation_reason"] == ESCALATION_REASON_FOLLOWUP

    escalation_audit = db.scalar(
        select(AuditLog).where(
            AuditLog.action == AuditAction.ESCALATED_TO_HR,
            AuditLog.target_id == invite["id"],
        )
    )
    assert escalation_audit is not None
    escalation_logs = list(
        db.scalars(
            select(FollowupMessageLog).where(
                FollowupMessageLog.invite_id == invite["id"],
                FollowupMessageLog.message_type == "escalation",
            )
        )
    )
    assert len(escalation_logs) == 1

    # Undangan yang sudah booked tidak ikut dieskalasi oleh follow-up.
    booked_invite = _create_invite(phase3_context)
    slot = _create_slot(phase3_context, _future(30))
    _book(phase3_context, booked_invite["token"], slot["id"])
    phase3_context["identity"]["user"] = phase3_context["admin"]
    for _ in range(2):
        response = client.post(f"/api/invites/{booked_invite['id']}/followup")
        assert response.status_code == 200, response.text
    assert response.json()["status"] == "booked"
    assert response.json()["escalation_reason"] is None


def test_sensitive_topic_escalation(phase3_context: dict) -> None:
    client: TestClient = phase3_context["client"]
    db: Session = phase3_context["db"]

    assert detect_sensitive_topic("Saya ingin tahu soal gaji dan tunjangan") == "gaji"
    assert detect_sensitive_topic("What is the salary range?") == "salary"
    assert detect_sensitive_topic("BPJS dan THR bagaimana?") == "bpjs"
    assert detect_sensitive_topic("Terima kasih, saya siap interview") is None

    invite = _create_invite(phase3_context)
    response = client.post(
        f"/api/public/booking/{invite['token']}/message",
        json={"message": "Halo, boleh saya tahu soal gaji dan bpjs?"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["detected_topic"] == "gaji"
    assert body["status"] == "escalated_to_hr"
    assert "gaji" in body["escalation_reason"]
    assert "HR" in body["escalation_notice"]

    inbound = db.scalar(
        select(FollowupMessageLog).where(
            FollowupMessageLog.invite_id == invite["id"],
            FollowupMessageLog.direction == "inbound",
            FollowupMessageLog.message_type == "candidate_reply",
        )
    )
    assert inbound is not None
    assert inbound.delivery_status == "received"
    assert "gaji" in inbound.content_text

    escalation_audit = db.scalar(
        select(AuditLog).where(
            AuditLog.action == AuditAction.ESCALATED_TO_HR,
            AuditLog.target_id == invite["id"],
        )
    )
    assert escalation_audit is not None

    harmless_invite = _create_invite(phase3_context)
    harmless = client.post(
        f"/api/public/booking/{harmless_invite['token']}/message",
        json={"message": "Terima kasih, saya akan hadir tepat waktu."},
    )
    assert harmless.status_code == 200, harmless.text
    assert harmless.json()["detected_topic"] is None
    assert harmless.json()["status"] == "sent"


def test_due_reminders_h1_and_h2h(phase3_context: dict) -> None:
    client: TestClient = phase3_context["client"]
    db: Session = phase3_context["db"]

    invite = _create_invite(phase3_context)
    slot = _create_slot(phase3_context, _future(20))
    _book(phase3_context, invite["token"], slot["id"])
    phase3_context["identity"]["user"] = phase3_context["admin"]

    first_run = client.post("/api/scheduling/reminders/run")
    assert first_run.status_code == 200, first_run.text
    assert first_run.json()["h1"] == 1
    assert first_run.json()["h2h"] == 0

    second_run = client.post("/api/scheduling/reminders/run")
    assert second_run.json()["h1"] == 0
    assert second_run.json()["h2h"] == 0

    row = db.get(AvailabilitySlot, slot["id"])
    assert row is not None
    row.start_time = _future(1)
    row.end_time = _future(2)
    db.commit()

    third_run = client.post("/api/scheduling/reminders/run")
    assert third_run.json()["h1"] == 0
    assert third_run.json()["h2h"] == 1

    invite_row = db.get(ScheduleInvite, invite["id"])
    assert invite_row is not None
    assert invite_row.reminder_h1_sent_at is not None
    assert invite_row.reminder_h2h_sent_at is not None

    types = list(
        db.scalars(
            select(FollowupMessageLog.message_type).where(
                FollowupMessageLog.invite_id == invite["id"]
            )
        )
    )
    assert types.count("reminder_h1") == 1
    assert types.count("reminder_h2h") == 1


def test_ics_output_valid_and_indonesian(phase3_context: dict) -> None:
    client: TestClient = phase3_context["client"]
    db: Session = phase3_context["db"]
    job: Job = phase3_context["job"]
    candidate: Candidate = phase3_context["candidate"]

    invite = _create_invite(phase3_context)
    slot = _create_slot(
        phase3_context,
        _future(48),
        location="Ruang A; Lt. 2, Jakarta",
    )
    booked = _book(phase3_context, invite["token"], slot["id"])

    slot_row = db.get(AvailabilitySlot, slot["id"])
    interview = db.get(Interview, booked["interview_id"])
    assert slot_row is not None and interview is not None

    ics = generate_ics_bytes(job, interview, slot_row, candidate.anon_code)
    text = ics.decode("utf-8")
    assert text.startswith("BEGIN:VCALENDAR\r\n")
    assert text.endswith("END:VCALENDAR\r\n")
    assert "BEGIN:VEVENT\r\n" in text
    assert "END:VEVENT\r\n" in text
    assert f"UID:interview-{interview.id}@" in text
    assert f"SUMMARY:Interview {job.title} - {candidate.anon_code}" in text
    assert "DTSTART:" in text and "DTEND:" in text
    assert any(line.startswith("DTSTART:") and line.endswith("Z") for line in text.split("\r\n"))
    assert "Interview rekrutmen untuk posisi" in text
    assert "\\;" in text and "\\," in text
    assert "Ruang A;" not in text
    assert all(len(line.encode("utf-8")) <= 75 for line in text.split("\r\n"))

    public_ics = client.get(f"/api/public/booking/{invite['token']}/calendar.ics")
    assert public_ics.status_code == 200, public_ics.text
    assert public_ics.headers["content-type"].startswith("text/calendar")
    assert public_ics.content.startswith(b"BEGIN:VCALENDAR")


def as_utc_for_test(value: datetime | str) -> datetime:
    """Samakan datetime SQLite naif dengan UTC sadar-zona untuk perbandingan."""
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)
