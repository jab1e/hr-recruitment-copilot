"""Job and rubric endpoints (SPEC §2.5 jobs.py)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    AuditAction,
    AuditLog,
    Candidate,
    CandidateStage,
    Job,
    MatchTier,
    Rubric,
    RubricStatus,
    Screening,
    User,
    UserRole,
)
from app.schemas import (
    JobCreate,
    JobOut,
    JobUpdate,
    JobWithStatsOut,
    RubricCreate,
    RubricGenerateRequest,
    RubricGenerateResponse,
    RubricOut,
)
from app.security import CurrentUser, require_roles

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _check_job_access(job: Job, current_user: User) -> None:
    if current_user.role == UserRole.HIRING_MANAGER and job.assigned_hm_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Anda tidak ditugaskan pada lowongan ini",
        )


def _get_job_or_404(db: Session, job_id: int, current_user: User | None = None) -> Job:
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lowongan tidak ditemukan")
    if current_user is not None:
        _check_job_access(job, current_user)
    return job


def _get_latest_rubric(db: Session, job: Job) -> Rubric | None:
    return db.scalar(
        select(Rubric).where(Rubric.job_id == job.id).order_by(Rubric.version.desc()).limit(1)
    )


@router.get("", response_model=list[JobWithStatsOut])
def list_jobs(
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
) -> list[JobWithStatsOut]:
    """List jobs visible to the current user along with pipeline statistics."""
    stmt = select(Job).order_by(Job.created_at.desc())
    if current_user.role == UserRole.HIRING_MANAGER:
        stmt = stmt.where(Job.assigned_hm_id == current_user.id)
    jobs = list(db.scalars(stmt))

    result: list[JobWithStatsOut] = []
    for job in jobs:
        candidate_count = db.scalar(
            select(func.count(Candidate.id)).where(Candidate.job_id == job.id)
        ) or 0
        shortlisted_count = db.scalar(
            select(func.count(Candidate.id)).where(
                Candidate.job_id == job.id,
                Candidate.stage == CandidateStage.SHORTLISTED,
            )
        ) or 0
        strong_match_count = db.scalar(
            select(func.count(Screening.id))
            .join(Candidate, Screening.candidate_id == Candidate.id)
            .where(
                Candidate.job_id == job.id,
                Screening.match_tier == MatchTier.STRONG_MATCH,
            )
        ) or 0
        latest_rubric = _get_latest_rubric(db, job)
        base = JobOut.model_validate(job).model_dump()
        result.append(
            JobWithStatsOut(
                **base,
                candidate_count=candidate_count,
                strong_match_count=strong_match_count,
                shortlisted_count=shortlisted_count,
                rubric_status=latest_rubric.status if latest_rubric else None,
            )
        )
    return result


@router.post("", response_model=JobOut, status_code=status.HTTP_201_CREATED)
def create_job(
    payload: JobCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
) -> Job:
    """Create a new job posting (HR admin only)."""
    job = Job(
        title=payload.title,
        department=payload.department,
        level=payload.level,
        jd_markdown=payload.jd_markdown,
        blind_screening_default=payload.blind_screening_default,
        assigned_hm_id=payload.assigned_hm_id,
        created_by=current_user.id,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


@router.get("/{job_id}", response_model=JobOut)
def get_job(
    job_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
) -> Job:
    """Fetch a single job by id (HR or assigned HM)."""
    return _get_job_or_404(db, job_id, current_user)


@router.patch("/{job_id}", response_model=JobOut)
def update_job(
    job_id: int,
    payload: JobUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
) -> Job:
    """Update job fields (HR admin only)."""
    job = _get_job_or_404(db, job_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(job, field, value)
    db.commit()
    db.refresh(job)
    return job


@router.get("/{job_id}/rubric", response_model=RubricOut | None)
def get_job_rubric(
    job_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
) -> Rubric | None:
    """Get the latest rubric for a job (HR or assigned HM)."""
    job = _get_job_or_404(db, job_id, current_user)
    return _get_latest_rubric(db, job)


@router.post("/{job_id}/rubric/generate", response_model=RubricGenerateResponse)
def generate_job_rubric(
    job_id: int,
    payload: RubricGenerateRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
) -> RubricGenerateResponse:
    """Generate JD & structured rubric using the configured AI provider."""
    job = _get_job_or_404(db, job_id)

    if payload.jd_markdown:
        job.jd_markdown = payload.jd_markdown
        db.commit()
        db.refresh(job)

    from app.services.ai_provider import get_ai_provider

    provider = get_ai_provider(db)
    try:
        generated = provider.generate_rubric(
            title=job.title,
            department=job.department or "",
            level=job.level or "",
            brief_or_jd=job.jd_markdown or job.title,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Gagal menghasilkan rubrik AI: {exc}",
        ) from exc

    if generated.jd_markdown and not job.jd_markdown:
        job.jd_markdown = generated.jd_markdown

    latest = _get_latest_rubric(db, job)
    if latest is not None and latest.status != RubricStatus.LOCKED:
        latest.must_haves_json = [item.model_dump() for item in generated.must_haves]
        latest.nice_to_haves_json = [item.model_dump() for item in generated.nice_to_haves]
        latest.interview_questions_json = [item.model_dump() for item in generated.interview_questions]
        entity = latest
    else:
        entity = Rubric(
            job_id=job.id,
            version=(latest.version + 1) if latest is not None else 1,
            must_haves_json=[item.model_dump() for item in generated.must_haves],
            nice_to_haves_json=[item.model_dump() for item in generated.nice_to_haves],
            interview_questions_json=[item.model_dump() for item in generated.interview_questions],
            status=RubricStatus.DRAFT,
        )
        db.add(entity)

    db.commit()
    db.refresh(entity)
    return RubricGenerateResponse(
        rubric=RubricOut.model_validate(entity),
        generated=True,
        provider_used=provider.provider_name,
        jd_markdown=job.jd_markdown,
    )


@router.put("/{job_id}/rubric", response_model=RubricOut)
def upsert_job_rubric(
    job_id: int,
    payload: RubricCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN, UserRole.HIRING_MANAGER))],
) -> Rubric:
    """Create or update a draft rubric (HR or assigned HM)."""
    job = _get_job_or_404(db, job_id, current_user)
    rubric = _get_latest_rubric(db, job)

    if rubric is not None and rubric.status != RubricStatus.LOCKED:
        rubric.must_haves_json = payload.must_haves_json
        rubric.nice_to_haves_json = payload.nice_to_haves_json
        rubric.interview_questions_json = payload.interview_questions_json
        entity = rubric
    else:
        if current_user.role == UserRole.HIRING_MANAGER:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Rubrik sudah dikunci oleh HR; hanya HR yang dapat membuat versi baru",
            )
        entity = Rubric(
            job_id=job.id,
            version=(rubric.version + 1) if rubric is not None else 1,
            must_haves_json=payload.must_haves_json,
            nice_to_haves_json=payload.nice_to_haves_json,
            interview_questions_json=payload.interview_questions_json,
        )
        db.add(entity)
    db.commit()
    db.refresh(entity)
    return entity


@router.post("/{job_id}/rubric/approve", response_model=RubricOut)
def approve_job_rubric(
    job_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN, UserRole.HIRING_MANAGER))],
) -> Rubric:
    """Approve the latest rubric (HR admin or assigned hiring manager)."""
    job = _get_job_or_404(db, job_id, current_user)
    rubric = _get_latest_rubric(db, job)
    if rubric is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rubrik belum tersedia")
    if rubric.status == RubricStatus.LOCKED:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Rubrik sudah dikunci")
    rubric.status = RubricStatus.APPROVED_BY_HM
    db.commit()
    db.refresh(rubric)
    return rubric


@router.post("/{job_id}/rubric/lock", response_model=RubricOut)
def lock_job_rubric(
    job_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
) -> Rubric:
    """Lock the latest rubric (HR admin only). Writes an audit log entry."""
    job = _get_job_or_404(db, job_id)
    rubric = _get_latest_rubric(db, job)
    if rubric is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rubrik belum tersedia")
    if rubric.status == RubricStatus.LOCKED:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Rubrik sudah dikunci")
    rubric.status = RubricStatus.LOCKED
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action=AuditAction.RUBRIC_LOCK,
            target_type="rubric",
            target_id=rubric.id,
            details_json={"job_id": job.id, "version": rubric.version},
        )
    )
    db.commit()
    db.refresh(rubric)
    return rubric
