"""Screening, batch upload/SSE, candidate review, and export endpoints."""

from __future__ import annotations

import asyncio
import json
from typing import Annotated, AsyncGenerator

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    AuditAction,
    AuditLog,
    BatchJob,
    CVFile,
    Candidate,
    HMReview,
    Job,
    Rubric,
    Screening,
    User,
    UserRole,
)
from app.routers.jobs import _check_job_access, _get_job_or_404, _get_latest_rubric
from app.schemas import (
    BatchJobOut,
    CandidateDetailOut,
    CandidateOut,
    HMReviewIn,
    HMReviewOut,
    RevealPIIIn,
    StageUpdateIn,
)
from app.security import CurrentUser, require_roles
from app.services.ai_provider import get_ai_provider
from app.services.privacy import serialize_candidate, should_hide_pii
from app.services.worker import process_single_candidate, run_batch_async, subscribe_batch_events
from app.services.export import export_interview_guide_pdf, export_shortlist_xlsx
from app.services.ingestion import ingest_uploads


router = APIRouter(tags=["screening"])


def _get_candidate_or_404(db: Session, candidate_id: int, current_user: User) -> Candidate:
    cand = db.get(Candidate, candidate_id)
    if cand is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kandidat tidak ditemukan")
    job = db.get(Job, cand.job_id)
    if job is not None:
        _check_job_access(job, current_user)
    return cand


def _latest_screening(db: Session, candidate_id: int) -> Screening | None:
    return db.scalar(
        select(Screening)
        .where(Screening.candidate_id == candidate_id)
        .order_by(Screening.id.desc())
        .limit(1)
    )


def _candidate_reviews(db: Session, candidate_id: int) -> list[HMReview]:
    return list(
        db.scalars(
            select(HMReview)
            .where(HMReview.candidate_id == candidate_id)
            .order_by(HMReview.updated_at.desc())
        )
    )


@router.post("/jobs/{job_id}/upload", response_model=BatchJobOut, status_code=status.HTTP_202_ACCEPTED)
async def upload_cvs(
    job_id: int,
    files: Annotated[list[UploadFile], File(...)],
    background_tasks: BackgroundTasks,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
) -> BatchJob:
    """Bulk upload PDF/DOCX/image CVs or .zip archive for a job (HR admin only)."""
    job = _get_job_or_404(db, job_id)
    rubric = _get_latest_rubric(db, job)
    if rubric is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Buat rubrik lowongan terlebih dahulu sebelum mengunggah CV",
        )

    uploads: list[tuple[str, bytes]] = []
    for f in files:
        content = await f.read()
        uploads.append((f.filename or "cv.pdf", content))

    batch = ingest_uploads(db, job.id, uploads)
    background_tasks.add_task(run_batch_async, batch.id)
    return batch


@router.get("/candidates/{candidate_id}/cv", response_class=Response)
def get_candidate_cv(
    candidate_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
    blind: bool = Query(False, description="Hide PII in CV file"),
    inline: bool = Query(False, description="Return file inline instead of attachment"),
) -> Response:
    """Get candidate's CV file with PII handling options."""
    # Check blind parameter
    if blind:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="HR admin tidak boleh menggunakan parameter blind=true",
        )

    # Get candidate and verify access
    cand = _get_candidate_or_404(db, candidate_id, current_user)
    job = db.get(Job, cand.job_id)
    _check_job_access(job, current_user)

    # Get latest CV file
    cv_file = db.scalar(
        select(CVFile)
        .where(CVFile.candidate_id == cand.id)
        .order_by(CVFile.id.desc())
        .limit(1)
    )
    if cv_file is None or not cv_file.storage_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="CV file tidak ditemukan",
        )

    # Check if file is purged or path doesn't exist
    if cv_file.purged_at is not None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="CV file telah dihapus",
        )

    import os
    if not os.path.exists(cv_file.storage_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="CV file tidak dapat diakses di sistem",
        )

    # Write audit log
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action=AuditAction.REVEAL_PII,
            target_type="cv_file",
            target_id=cv_file.id,
            details_json={"action": "download_original_cv"},
        )
    )
    db.commit()

    # Determine content type and disposition
    media_type = (
        "application/pdf"
        if cv_file.mime_type == "application/pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        if cv_file.mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        else "application/octet-stream"
    )
    content_disposition = (
        "inline; filename="
        if inline
        else "attachment; filename="
    )
    filename = cv_file.original_filename or "cv_file"

    return Response(
        content=open(cv_file.storage_path, "rb").read(),
        media_type=media_type,
        headers={"Content-Disposition": f"{content_disposition}{filename}"},
    )


@router.get("/batches/{batch_id}", response_model=BatchJobOut)
def get_batch_status(
    batch_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
) -> BatchJob:
    batch = db.get(BatchJob, batch_id)
    if batch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch tidak ditemukan")
    _get_job_or_404(db, batch.job_id, current_user)
    return batch


async def _batch_event_generator(batch_id: int, db: Session) -> AsyncGenerator[str, None]:
    """Generator that emits current status immediately, then subscribes to updates."""
    from app.models import BatchJob, BatchStatus

    # First, emit current status
    batch = db.get(BatchJob, batch_id)
    if batch is None:
        return
    status_data = {
        "batch_id": batch_id,
        "status": batch.status,
        "total_files": batch.total_files,
        "processed_files": batch.processed_files,
        "failed_files": batch.failed_files,
        "skipped_duplicates": batch.skipped_duplicates,
    }
    initial_data = json.dumps(status_data, ensure_ascii=False)
    yield f"data: {initial_data}\n\n"

    # If already completed, don't subscribe to further updates
    if batch.status in {BatchStatus.COMPLETED, BatchStatus.COMPLETED_WITH_ERRORS}:
        return

    # Otherwise, subscribe to future updates
    async for event in subscribe_batch_events(batch_id):
        yield event


@router.get("/batches/{batch_id}/events")
async def batch_events(
    batch_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
) -> StreamingResponse:
    """Improved batch events endpoint that emits current status immediately."""
    batch = db.get(BatchJob, batch_id)
    if batch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch tidak ditemukan")
    _get_job_or_404(db, batch.job_id, current_user)

    return StreamingResponse(
        _batch_event_generator(batch_id, db), 
        media_type="text/event-stream"
    )


@router.get("/jobs/{job_id}/candidates", response_model=list[CandidateOut])
def list_candidates(
    job_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
    blind: bool | None = Query(default=None),
    tier: str | None = Query(default=None),
    stage: str | None = Query(default=None),
) -> list[CandidateOut]:
    job = _get_job_or_404(db, job_id, current_user)
    blind_requested = job.blind_screening_default if blind is None else blind

    candidates = list(
        db.scalars(
            select(Candidate).where(Candidate.job_id == job.id).order_by(Candidate.id.desc())
        )
    )
    results: list[CandidateOut] = []
    for cand in candidates:
        if stage and cand.stage != stage:
            continue
        screening = _latest_screening(db, cand.id)
        if tier and (screening is None or screening.match_tier != tier):
            continue
        reviews = _candidate_reviews(db, cand.id)
        results.append(
            serialize_candidate(
                cand,
                current_user,
                blind_requested,
                screening,
                reviews,
                include_detail=False,
            )
        )
    results.sort(
        key=lambda c: c.weighted_score if c.weighted_score is not None else -1.0,
        reverse=True,
    )
    return results


@router.get("/candidates/{candidate_id}", response_model=CandidateDetailOut)
def get_candidate_detail(
    candidate_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
    blind: bool | None = Query(default=None),
) -> CandidateDetailOut:
    cand = _get_candidate_or_404(db, candidate_id, current_user)
    job = db.get(Job, cand.job_id)
    blind_requested = (job.blind_screening_default if job else True) if blind is None else blind
    screening = _latest_screening(db, cand.id)
    reviews = _candidate_reviews(db, cand.id)
    return serialize_candidate(
        cand,
        current_user,
        blind_requested,
        screening,
        reviews,
        include_detail=True,
    )  # type: ignore[return-value]


@router.post("/candidates/{candidate_id}/reveal-pii", response_model=CandidateDetailOut)
def reveal_candidate_pii(
    candidate_id: int,
    payload: RevealPIIIn,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
) -> CandidateDetailOut:
    """Reveal candidate PII (HR admin only) and optionally allow HM to see PII."""
    cand = _get_candidate_or_404(db, candidate_id, current_user)
    cand.pii_revealed_to_hm = payload.reveal_to_hm
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action=AuditAction.REVEAL_PII,
            target_type="candidate",
            target_id=cand.id,
            details_json={"reveal_to_hm": payload.reveal_to_hm},
        )
    )
    db.commit()
    db.refresh(cand)
    screening = _latest_screening(db, cand.id)
    reviews = _candidate_reviews(db, cand.id)
    return serialize_candidate(
        cand,
        current_user,
        False,
        screening,
        reviews,
        include_detail=True,
    )  # type: ignore[return-value]


@router.patch("/candidates/{candidate_id}/stage", response_model=CandidateOut)
def update_candidate_stage(
    candidate_id: int,
    payload: StageUpdateIn,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
) -> CandidateOut:
    cand = _get_candidate_or_404(db, candidate_id, current_user)
    old_stage = cand.stage
    cand.stage = payload.stage
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action=AuditAction.STAGE_CHANGE,
            target_type="candidate",
            target_id=cand.id,
            details_json={"from": old_stage, "to": payload.stage},
        )
    )
    db.commit()
    db.refresh(cand)
    screening = _latest_screening(db, cand.id)
    reviews = _candidate_reviews(db, cand.id)
    return serialize_candidate(cand, current_user, False, screening, reviews, include_detail=False)


@router.post("/candidates/{candidate_id}/review", response_model=HMReviewOut)
def submit_candidate_review(
    candidate_id: int,
    payload: HMReviewIn,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN, UserRole.HIRING_MANAGER))],
) -> HMReviewOut:
    cand = _get_candidate_or_404(db, candidate_id, current_user)
    existing = db.scalar(
        select(HMReview).where(
            HMReview.candidate_id == cand.id,
            HMReview.reviewer_id == current_user.id,
        )
    )
    if existing is None:
        existing = HMReview(
            candidate_id=cand.id,
            reviewer_id=current_user.id,
            vote=payload.vote,
            comment=payload.comment,
        )
        db.add(existing)
    else:
        existing.vote = payload.vote
        existing.comment = payload.comment
    db.commit()
    db.refresh(existing)
    return HMReviewOut(
        id=existing.id,
        candidate_id=existing.candidate_id,
        reviewer_id=existing.reviewer_id,
        reviewer_name=current_user.name,
        vote=existing.vote,
        comment=existing.comment,
        updated_at=existing.updated_at,
    )


@router.post("/candidates/{candidate_id}/retry", response_model=CandidateDetailOut)
def retry_candidate_screening(
    candidate_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
) -> CandidateDetailOut:
    cand = _get_candidate_or_404(db, candidate_id, current_user)
    screening = process_single_candidate(db, cand.id)
    reviews = _candidate_reviews(db, cand.id)
    return serialize_candidate(
        cand,
        current_user,
        False,
        screening,
        reviews,
        include_detail=True,
    )  # type: ignore[return-value]


@router.get("/jobs/{job_id}/export/xlsx")
def export_job_xlsx(
    job_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
    blind: bool | None = Query(default=None),
) -> Response:
    job = _get_job_or_404(db, job_id, current_user)
    blind_requested = job.blind_screening_default if blind is None else blind
    candidates = list(db.scalars(select(Candidate).where(Candidate.job_id == job.id)))
    serialized: list[CandidateOut] = []
    effective_blind = blind_requested
    for cand in candidates:
        if should_hide_pii(cand, current_user, blind_requested):
            effective_blind = True
        screening = _latest_screening(db, cand.id)
        reviews = _candidate_reviews(db, cand.id)
        serialized.append(
            serialize_candidate(cand, current_user, blind_requested, screening, reviews, include_detail=False)
        )
    serialized.sort(
        key=lambda c: c.weighted_score if c.weighted_score is not None else -1.0,
        reverse=True,
    )
    data = export_shortlist_xlsx(job, serialized, blind=effective_blind)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="shortlist-job-{job.id}.xlsx"'},
    )


@router.get("/candidates/{candidate_id}/interview-guide.pdf")
def export_candidate_pdf(
    candidate_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
    blind: bool | None = Query(default=None),
) -> Response:
    cand = _get_candidate_or_404(db, candidate_id, current_user)
    job = _get_job_or_404(db, cand.job_id, current_user)
    blind_requested = job.blind_screening_default if blind is None else blind
    effective_blind = should_hide_pii(cand, current_user, blind_requested)
    rubric = _get_latest_rubric(db, job)
    screening = _latest_screening(db, cand.id)
    reviews = _candidate_reviews(db, cand.id)
    detail = serialize_candidate(
        cand,
        current_user,
        blind_requested,
        screening,
        reviews,
        include_detail=True,
    )
    data = export_interview_guide_pdf(job, rubric, detail, blind=effective_blind)  # type: ignore[arg-type]
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="interview-guide-{cand.anon_code}.pdf"'},
    )