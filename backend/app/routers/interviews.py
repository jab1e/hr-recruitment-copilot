"""Endpoint sesi interview dan scorecard, dalam Bahasa Indonesia."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    AuditAction,
    AuditLog,
    Candidate,
    Interview,
    Job,
    Rubric,
    Scorecard,
    User,
    UserRole,
    utcnow,
)
from app.schemas import (
    InterviewAudioOut,
    InterviewCreate,
    InterviewOut,
    InterviewUpdate,
    ScorecardGenerateOut,
    ScorecardOut,
    ScorecardUpdate,
)
from app.security import CurrentUser
from app.services.ai_provider import get_ai_provider
from app.services.export import export_scorecard_pdf
from app.services.interview_service import compute_scorecard_score, save_interview_audio
from app.services.stt_provider import get_stt_provider

router = APIRouter(tags=["interviews"])


def _require_interview_role(current_user: User) -> None:
    if current_user.role not in {UserRole.HR_ADMIN, UserRole.HIRING_MANAGER}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Anda tidak memiliki akses ke sesi interview",
        )


def _check_job_access(job: Job, current_user: User) -> None:
    _require_interview_role(current_user)
    if (
        current_user.role == UserRole.HIRING_MANAGER
        and job.assigned_hm_id != current_user.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Anda tidak ditugaskan pada lowongan ini",
        )


def _get_job_or_404(db: Session, job_id: int, current_user: User) -> Job:
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lowongan tidak ditemukan",
        )
    _check_job_access(job, current_user)
    return job


def _get_interview_or_404(
    db: Session,
    interview_id: int,
    current_user: User,
) -> Interview:
    interview = db.get(Interview, interview_id)
    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sesi interview tidak ditemukan",
        )

    job = db.get(Job, interview.job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lowongan tidak ditemukan",
        )
    _check_job_access(job, current_user)
    return interview


def _get_latest_rubric(db: Session, job_id: int) -> Rubric | None:
    return db.scalar(
        select(Rubric)
        .where(Rubric.job_id == job_id)
        .order_by(Rubric.version.desc())
        .limit(1)
    )


def _get_scorecard(db: Session, interview_id: int) -> Scorecard | None:
    return db.scalar(
        select(Scorecard)
        .where(Scorecard.interview_id == interview_id)
        .order_by(Scorecard.created_at.desc())
        .limit(1)
    )


def _candidate_label(candidate: Candidate) -> str:
    return str(
        getattr(candidate, "anon_code", None)
        or getattr(candidate, "name", None)
        or f"Kandidat {candidate.id}"
    )


@router.get(
    "/jobs/{job_id}/interviews",
    response_model=list[InterviewOut],
)
def list_job_interviews(
    job_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
) -> list[Interview]:
    """Daftar sesi interview pada lowongan yang dapat diakses pengguna."""
    job = _get_job_or_404(db, job_id, current_user)
    return list(
        db.scalars(
            select(Interview)
            .where(Interview.job_id == job.id)
            .order_by(Interview.created_at.desc())
        )
    )


@router.post(
    "/candidates/{candidate_id}/interviews",
    response_model=InterviewOut,
    status_code=status.HTTP_201_CREATED,
)
def create_candidate_interview(
    candidate_id: int,
    payload: InterviewCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
) -> Interview:
    """Buat sesi interview baru untuk kandidat."""
    _require_interview_role(current_user)
    candidate = db.get(Candidate, candidate_id)
    if candidate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Kandidat tidak ditemukan",
        )

    job = _get_job_or_404(db, candidate.job_id, current_user)
    interview = Interview(
        job_id=job.id,
        candidate_id=candidate.id,
        interviewer_id=current_user.id,
        scheduled_at=payload.scheduled_at,
        status="scheduled",
        recording_consent=False,
    )
    db.add(interview)
    db.commit()
    db.refresh(interview)
    return interview


@router.get("/interviews/{interview_id}", response_model=InterviewOut)
def get_interview(
    interview_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
) -> InterviewOut:
    """Ambil detail sesi interview beserta scorecard terbaru jika ada."""
    interview = _get_interview_or_404(db, interview_id, current_user)
    out = InterviewOut.model_validate(interview)
    latest_sc = db.scalar(
        select(Scorecard)
        .where(Scorecard.interview_id == interview.id)
        .order_by(Scorecard.created_at.desc())
        .limit(1)
    )
    if latest_sc is not None:
        out.scorecard = ScorecardOut.model_validate(latest_sc)
    return out


@router.patch("/interviews/{interview_id}", response_model=InterviewOut)
def update_interview(
    interview_id: int,
    payload: InterviewUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
) -> Interview:
    """Perbarui jadwal, status, transkrip, atau catatan sesi interview."""
    interview = _get_interview_or_404(db, interview_id, current_user)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(interview, field, value)

    db.commit()
    db.refresh(interview)
    return interview


@router.post(
    "/interviews/{interview_id}/audio",
    response_model=InterviewAudioOut,
)
async def upload_interview_audio(
    interview_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
    file: Annotated[UploadFile, File()],
    recording_consent: Annotated[bool, Form()],
) -> InterviewAudioOut:
    """Simpan dan transkripsikan audio setelah persetujuan diberikan."""
    interview = _get_interview_or_404(db, interview_id, current_user)

    if not recording_consent:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Persetujuan perekaman wajib diberikan sebelum audio diunggah",
        )
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nama berkas audio tidak valid",
        )

    content = await file.read()
    try:
        storage_path = save_interview_audio(
            db=db,
            interview=interview,
            filename=file.filename,
            content=content,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    interview.recording_consent = True
    try:
        provider = get_stt_provider(db)
        transcript = provider.transcribe(storage_path, file.content_type)
        if not transcript.strip():
            raise ValueError("Transkripsi audio kosong")
    except Exception as exc:  # noqa: BLE001
        storage_path.unlink(missing_ok=True)
        interview.audio_filename = None
        interview.audio_storage_path = None
        interview.audio_expires_at = None
        interview.recording_consent = False
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Gagal mentranskripsikan audio: {exc}",
        ) from exc

    interview.transcript_text = transcript
    db.commit()
    db.refresh(interview)

    return InterviewAudioOut(
        interview_id=interview.id,
        transcript_text=transcript,
        recording_consent=interview.recording_consent,
        audio_expires_at=interview.audio_expires_at,
    )


@router.post(
    "/interviews/{interview_id}/scorecard/generate",
    response_model=ScorecardGenerateOut,
)
def generate_interview_scorecard(
    interview_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
) -> ScorecardGenerateOut:
    """Buat draf scorecard dari transkrip atau catatan interview."""
    interview = _get_interview_or_404(db, interview_id, current_user)
    source = "\n\n".join(
        value.strip()
        for value in (interview.transcript_text, interview.raw_notes)
        if value and value.strip()
    )
    if not source:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Transkrip atau catatan mentah wajib tersedia untuk membuat scorecard",
        )

    existing = _get_scorecard(db, interview.id)
    if existing is not None and existing.status == "finalized":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Scorecard sudah difinalisasi dan tidak dapat diubah",
        )

    job = db.get(Job, interview.job_id)
    candidate = db.get(Candidate, interview.candidate_id)
    rubric = _get_latest_rubric(db, interview.job_id)
    if job is None or candidate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Data lowongan atau kandidat tidak ditemukan",
        )
    if rubric is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rubrik untuk lowongan ini belum tersedia",
        )

    provider = get_ai_provider(db)
    try:
        generated = provider.generate_scorecard(
            transcript_or_notes=source,
            rubric=rubric,
            job_title=job.title,
            candidate_label=_candidate_label(candidate),
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Gagal membuat scorecard: {exc}",
        ) from exc

    scores = [item.model_dump() for item in generated.criteria_scores]
    overall_score, recommendation = compute_scorecard_score(rubric, scores)

    if existing is None:
        scorecard = Scorecard(
            interview_id=interview.id,
            rubric_id=rubric.id,
            status="draft",
        )
        db.add(scorecard)
    else:
        scorecard = existing
        scorecard.rubric_id = rubric.id

    scorecard.scores_json = scores
    scorecard.overall_notes = generated.overall_notes
    scorecard.overall_score = overall_score
    scorecard.recommendation = recommendation
    scorecard.strengths_json = generated.strengths
    scorecard.red_flags_json = generated.red_flags
    scorecard.feedback_email_draft = generated.feedback_email_draft
    scorecard.provider_used = getattr(provider, "provider_name", None)
    scorecard.status = "draft"

    db.commit()
    db.refresh(scorecard)
    return ScorecardGenerateOut(
        scorecard=ScorecardOut.model_validate(scorecard),
        generated=True,
        provider_used=scorecard.provider_used,
    )


@router.put(
    "/interviews/{interview_id}/scorecard",
    response_model=ScorecardOut,
)
def update_interview_scorecard(
    interview_id: int,
    payload: ScorecardUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
) -> Scorecard:
    """Simpan suntingan manusia dan hitung ulang skor secara deterministik."""
    interview = _get_interview_or_404(db, interview_id, current_user)
    scorecard = _get_scorecard(db, interview.id)
    if scorecard is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scorecard belum tersedia",
        )
    if scorecard.status == "finalized":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Scorecard sudah difinalisasi dan terkunci",
        )

    rubric = db.get(Rubric, scorecard.rubric_id)
    if rubric is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rubrik scorecard tidak ditemukan",
        )

    scorecard.scores_json = payload.scores_json
    scorecard.overall_notes = payload.overall_notes
    scorecard.strengths_json = payload.strengths_json
    scorecard.red_flags_json = payload.red_flags_json
    scorecard.feedback_email_draft = payload.feedback_email_draft
    scorecard.overall_score, scorecard.recommendation = compute_scorecard_score(
        rubric,
        payload.scores_json,
    )

    db.commit()
    db.refresh(scorecard)
    return scorecard


@router.post(
    "/interviews/{interview_id}/scorecard/finalize",
    response_model=ScorecardOut,
)
def finalize_interview_scorecard(
    interview_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
) -> Scorecard:
    """Finalisasi scorecard dan catat aktivitasnya pada audit log."""
    interview = _get_interview_or_404(db, interview_id, current_user)
    scorecard = _get_scorecard(db, interview.id)
    if scorecard is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scorecard belum tersedia",
        )
    if scorecard.status == "finalized":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Scorecard sudah difinalisasi",
        )

    scorecard.status = "finalized"
    scorecard.finalized_by = current_user.id
    scorecard.finalized_at = utcnow()
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action=AuditAction.SCORECARD_FINALIZE,
            target_type="scorecard",
            target_id=scorecard.id,
            details_json={"interview_id": interview.id},
        )
    )
    db.commit()
    db.refresh(scorecard)
    return scorecard


@router.get("/interviews/{interview_id}/scorecard.pdf")
def download_interview_scorecard_pdf(
    interview_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
) -> Response:
    """Unduh scorecard interview dalam format PDF."""
    interview = _get_interview_or_404(db, interview_id, current_user)
    scorecard = _get_scorecard(db, interview.id)
    if scorecard is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scorecard belum tersedia",
        )

    job = db.get(Job, interview.job_id)
    candidate = db.get(Candidate, interview.candidate_id)
    if job is None or candidate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Data lowongan atau kandidat tidak ditemukan",
        )

    pdf_bytes = export_scorecard_pdf(
        job=job,
        interview=interview,
        scorecard=scorecard,
        candidate_label=_candidate_label(candidate),
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="scorecard-interview-{interview.id}.pdf"'
            )
        },
    )
