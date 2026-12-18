"""Pengujian endpoint dan retensi Phase 2 interview."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Enum as SAEnum, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.sqltypes import Boolean, DateTime, Float, Integer, JSON, String, Text

from app.main import app
from app.models import (
    AuditAction,
    AuditLog,
    Candidate,
    Interview,
    Job,
    Rubric,
    RubricStatus,
    Scorecard,
    User,
    UserRole,
)
from app.routers import interviews as interviews_router
from app.security import get_current_user
from app.services.ai_provider import (
    ScorecardAIOutput,
    ScorecardCriterionAI,
)
from app.services.retention import run_retention
from app.services.stt_provider import MockSTTProvider


def _make_candidate(
    db: Session,
    *,
    job: Job,
    admin: User,
) -> Candidate:
    """Buat kandidat dengan mengisi kolom wajib yang tidak memiliki default."""
    values: dict[str, object] = {
        "job_id": job.id,
        "anon_code": f"K-{uuid4().hex[:10].upper()}",
    }

    mapper = Candidate.__mapper__
    for column in mapper.columns:
        name = column.key
        if name in values or column.primary_key:
            continue
        if column.nullable or column.default is not None or column.server_default is not None:
            continue

        foreign_key = next(iter(column.foreign_keys), None)
        if foreign_key is not None:
            target_table = foreign_key.target_fullname.split(".")[0]
            if target_table == "users":
                values[name] = admin.id
                continue
            if target_table == "jobs":
                values[name] = job.id
                continue
            values[name] = 1
            continue

        value_type = column.type
        if isinstance(value_type, SAEnum):
            enum_class = value_type.enum_class
            values[name] = next(iter(enum_class)) if enum_class else value_type.enums[0]
        elif isinstance(value_type, Boolean):
            values[name] = False
        elif isinstance(value_type, DateTime):
            values[name] = datetime.now(timezone.utc)
        elif isinstance(value_type, JSON):
            values[name] = {}
        elif isinstance(value_type, (Integer, Float)):
            values[name] = 1
        elif isinstance(value_type, (String, Text)):
            values[name] = f"uji-{name}-{uuid4().hex[:8]}"
        else:
            values[name] = f"uji-{name}"

    candidate = Candidate(**values)
    db.add(candidate)
    db.flush()
    return candidate


@pytest.fixture()
def phase2_context(
    client: TestClient,
    db_session: Session,
):
    """Siapkan aktor, lowongan, rubrik, kandidat, dan autentikasi uji."""
    admin = db_session.scalar(
        select(User).where(User.role == UserRole.HR_ADMIN).limit(1)
    )
    hiring_manager = db_session.scalar(
        select(User).where(User.role == UserRole.HIRING_MANAGER).limit(1)
    )
    assert admin is not None, "Pengguna HR Admin bawaan harus tersedia"
    assert hiring_manager is not None, "Pengguna Hiring Manager bawaan harus tersedia"

    other_hm = User(
        email=f"hm-lain-{uuid4().hex[:8]}@contoh.id",
        name="Manajer Lain",
        role=UserRole.HIRING_MANAGER,
        password_hash="hash-uji",
        is_active=True,
    )
    db_session.add(other_hm)
    db_session.flush()

    job = Job(
        title="Analis Produk",
        department="Produk",
        level="Menengah",
        jd_markdown="Menganalisis kebutuhan produk dan data pengguna.",
        blind_screening_default=False,
        assigned_hm_id=hiring_manager.id,
        created_by=admin.id,
    )
    db_session.add(job)
    db_session.flush()

    rubric = Rubric(
        job_id=job.id,
        version=1,
        must_haves_json=[
            {"id": "analisis", "label": "Analisis Data", "weight": 2},
        ],
        nice_to_haves_json=[
            {"id": "komunikasi", "label": "Komunikasi", "weight": 1},
        ],
        interview_questions_json=[],
        status=RubricStatus.DRAFT,
    )
    db_session.add(rubric)
    candidate = _make_candidate(db_session, job=job, admin=admin)
    db_session.commit()

    identity: dict[str, User] = {"user": admin}

    def _current_user() -> User:
        return identity["user"]

    app.dependency_overrides[get_current_user] = _current_user

    context = {
        "client": client,
        "db": db_session,
        "admin": admin,
        "hm": hiring_manager,
        "other_hm": other_hm,
        "identity": identity,
        "job": job,
        "rubric": rubric,
        "candidate": candidate,
    }
    yield context
    app.dependency_overrides.pop(get_current_user, None)


def _create_interview(context: dict) -> int:
    client: TestClient = context["client"]
    candidate: Candidate = context["candidate"]
    response = client.post(
        f"/api/candidates/{candidate.id}/interviews",
        json={"scheduled_at": None},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_interview_list_create_get_patch_and_assigned_manager_access(
    phase2_context: dict,
) -> None:
    client: TestClient = phase2_context["client"]
    job: Job = phase2_context["job"]
    interview_id = _create_interview(phase2_context)

    listed = client.get(f"/api/jobs/{job.id}/interviews")
    assert listed.status_code == 200, listed.text
    assert [item["id"] for item in listed.json()] == [interview_id]

    fetched = client.get(f"/api/interviews/{interview_id}")
    assert fetched.status_code == 200, fetched.text
    assert fetched.json()["recording_consent"] is False

    updated = client.patch(
        f"/api/interviews/{interview_id}",
        json={
            "status": "completed",
            "transcript_text": "Kandidat: Saya mengolah data pengguna.",
            "raw_notes": "Menjelaskan proyek analisis.",
        },
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["transcript_text"] == "Kandidat: Saya mengolah data pengguna."
    assert updated.json()["raw_notes"] == "Menjelaskan proyek analisis."

    phase2_context["identity"]["user"] = phase2_context["hm"]
    manager_list = client.get(f"/api/jobs/{job.id}/interviews")
    assert manager_list.status_code == 200, manager_list.text
    assert manager_list.json()[0]["id"] == interview_id


def test_interview_rbac_blocks_unassigned_hiring_manager(
    phase2_context: dict,
) -> None:
    client: TestClient = phase2_context["client"]
    job: Job = phase2_context["job"]
    phase2_context["identity"]["user"] = phase2_context["other_hm"]

    response = client.get(f"/api/jobs/{job.id}/interviews")
    assert response.status_code == 403

    create_response = client.post(
        f"/api/candidates/{phase2_context['candidate'].id}/interviews",
        json={},
    )
    assert create_response.status_code == 403


def test_audio_requires_consent_and_returns_mock_transcription(
    phase2_context: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client: TestClient = phase2_context["client"]
    interview_id = _create_interview(phase2_context)

    monkeypatch.setattr(
        interviews_router,
        "get_stt_provider",
        lambda db: MockSTTProvider(),
    )

    rejected = client.post(
        f"/api/interviews/{interview_id}/audio",
        data={"recording_consent": "false"},
        files={"file": ("rekaman.wav", b"audio-uji", "audio/wav")},
    )
    assert rejected.status_code == 400

    interview = phase2_context["db"].get(Interview, interview_id)
    assert interview is not None
    assert interview.recording_consent is False
    assert interview.audio_storage_path is None

    accepted = client.post(
        f"/api/interviews/{interview_id}/audio",
        data={"recording_consent": "true"},
        files={"file": ("rekaman.wav", b"audio-uji", "audio/wav")},
    )
    assert accepted.status_code == 200, accepted.text
    body = accepted.json()
    assert body["recording_consent"] is True
    assert "Pewawancara:" in body["transcript_text"]
    assert "Kandidat:" in body["transcript_text"]

    interview = phase2_context["db"].get(Interview, interview_id)
    assert interview is not None
    assert interview.transcript_text == body["transcript_text"]
    assert Path(interview.audio_storage_path).is_file()


def test_scorecard_generation_human_edit_finalize_lock_and_pdf(
    phase2_context: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client: TestClient = phase2_context["client"]
    interview_id = _create_interview(phase2_context)

    empty_generation = client.post(
        f"/api/interviews/{interview_id}/scorecard/generate",
    )
    assert empty_generation.status_code == 400

    client.patch(
        f"/api/interviews/{interview_id}",
        json={"raw_notes": "Kandidat menjelaskan analisis data secara terstruktur."},
    )

    class StubScorecardProvider:
        provider_name = "mock"

        def generate_scorecard(
            self,
            transcript_or_notes: str,
            rubric: Rubric,
            job_title: str,
            candidate_label: str,
        ) -> ScorecardAIOutput:
            assert "analisis data" in transcript_or_notes.lower()
            return ScorecardAIOutput(
                criteria_scores=[
                    ScorecardCriterionAI(
                        criterion_id="analisis",
                        label="Analisis Data",
                        category="must_have",
                        score=4,
                        evidence_quote="Kandidat menjelaskan analisis data secara terstruktur.",
                        notes_id="baris-1",
                    ),
                    ScorecardCriterionAI(
                        criterion_id="komunikasi",
                        label="Komunikasi",
                        category="nice_to_have",
                        score=3,
                        evidence_quote="Kandidat menjelaskan analisis data secara terstruktur.",
                        notes_id="baris-1",
                    ),
                ],
                strengths=["Penjelasan analisis tersusun dengan baik."],
                red_flags=[],
                overall_notes="Penilaian awal berdasarkan catatan interview.",
                feedback_email_draft="Yth. Kandidat,\nTerima kasih telah mengikuti interview.",
            )

    monkeypatch.setattr(
        interviews_router,
        "get_ai_provider",
        lambda db: StubScorecardProvider(),
    )

    generated = client.post(
        f"/api/interviews/{interview_id}/scorecard/generate",
    )
    assert generated.status_code == 200, generated.text
    generated_body = generated.json()
    assert generated_body["generated"] is True
    assert generated_body["scorecard"]["status"] == "draft"
    assert generated_body["scorecard"]["provider_used"] == "mock"
    assert len(generated_body["scorecard"]["scores_json"]) == 2

    edited_scores = [
        {
            "criterion_id": "analisis",
            "label": "Analisis Data",
            "category": "must_have",
            "score": 5,
            "evidence_quote": "Kandidat mengolah data pengguna.",
            "notes_id": "baris-2",
        },
        {
            "criterion_id": "komunikasi",
            "label": "Komunikasi",
            "category": "nice_to_have",
            "score": 1,
            "evidence_quote": "Kandidat meminta masukan pengguna.",
            "notes_id": "baris-3",
        },
    ]
    edited = client.put(
        f"/api/interviews/{interview_id}/scorecard",
        json={
            "scores_json": edited_scores,
            "overall_notes": "Catatan yang disunting pewawancara.",
            "strengths_json": ["Menyusun analisis secara terstruktur."],
            "red_flags_json": ["Perlu klarifikasi pengalaman komunikasi."],
            "feedback_email_draft": "Yth. Kandidat,\nKami akan menghubungi Anda.",
        },
    )
    assert edited.status_code == 200, edited.text
    edited_body = edited.json()
    # (2 * 5/5 + 1 * 1/5) / 3 * 100 = 73,33
    assert edited_body["overall_score"] == pytest.approx(73.33)
    assert edited_body["recommendation"] == "hire"
    assert edited_body["overall_notes"] == "Catatan yang disunting pewawancara."

    finalized = client.post(
        f"/api/interviews/{interview_id}/scorecard/finalize",
    )
    assert finalized.status_code == 200, finalized.text
    finalized_body = finalized.json()
    assert finalized_body["status"] == "finalized"
    assert finalized_body["finalized_by"] == phase2_context["admin"].id
    assert finalized_body["finalized_at"] is not None

    locked_edit = client.put(
        f"/api/interviews/{interview_id}/scorecard",
        json={"scores_json": edited_scores},
    )
    assert locked_edit.status_code == 409

    audit = phase2_context["db"].scalar(
        select(AuditLog).where(
            AuditLog.action == AuditAction.SCORECARD_FINALIZE,
            AuditLog.target_id == finalized_body["id"],
        )
    )
    assert audit is not None

    pdf = client.get(f"/api/interviews/{interview_id}/scorecard.pdf")
    assert pdf.status_code == 200, pdf.text
    assert pdf.headers["content-type"].startswith("application/pdf")
    assert pdf.content.startswith(b"%PDF-")


def test_retention_purges_expired_interview_audio(
    phase2_context: dict,
    tmp_path: Path,
) -> None:
    db: Session = phase2_context["db"]
    interview_id = _create_interview(phase2_context)
    interview = db.get(Interview, interview_id)
    assert interview is not None

    audio_path = tmp_path / "audio-kedaluwarsa.wav"
    audio_path.write_bytes(b"audio-uji")
    interview.audio_filename = "rekaman.wav"
    interview.audio_storage_path = str(audio_path)
    interview.audio_expires_at = datetime.now(timezone.utc) - timedelta(days=1)
    interview.audio_purged_at = None
    db.commit()

    purged_count = run_retention(db, actor_id=phase2_context["admin"].id)

    db.refresh(interview)
    assert purged_count >= 1
    assert not audio_path.exists()
    assert interview.audio_storage_path is None
    assert interview.audio_purged_at is not None

    purge_audit = db.scalar(
        select(AuditLog).where(
            AuditLog.action == AuditAction.AUDIO_PURGE,
            AuditLog.target_id == interview.id,
        )
    )
    assert purge_audit is not None
