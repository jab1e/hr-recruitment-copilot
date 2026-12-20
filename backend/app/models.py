"""SQLAlchemy 2.0 ORM models for the HR Recruitment Copilot (SPEC §2.3)."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UserRole:
    HR_ADMIN = "hr_admin"
    HIRING_MANAGER = "hiring_manager"


class JobStatus:
    DRAFT = "draft"
    OPEN = "open"
    CLOSED = "closed"


class RubricStatus:
    DRAFT = "draft"
    APPROVED_BY_HM = "approved_by_hm"
    LOCKED = "locked"


class CandidateStage:
    NEW = "new"
    SCREENED = "screened"
    SHORTLISTED = "shortlisted"
    INTERVIEW = "interview"
    OFFER = "offer"
    REJECTED = "rejected"
    ON_HOLD = "on_hold"


class MatchTier:
    STRONG_MATCH = "strong_match"
    POTENTIAL = "potential"
    NEEDS_REVIEW = "needs_review"


class ParseStatus:
    PENDING = "pending"
    COMPLETED = "completed"
    PARSE_ERROR = "parse_error"
    NEEDS_MANUAL_CHECK = "needs_manual_check"


class ReviewVote:
    YES = "yes"
    MAYBE = "maybe"
    NO = "no"


class BatchStatus:
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    COMPLETED_WITH_ERRORS = "completed_with_errors"


class AuditAction:
    REVEAL_PII = "reveal_pii"
    STAGE_CHANGE = "stage_change"
    RUBRIC_LOCK = "rubric_lock"
    AUTO_PURGE = "auto_purge"
    AI_SETTINGS_UPDATE = "ai_settings_update"
    SCORECARD_FINALIZE = "scorecard_finalize"
    AUDIO_PURGE = "audio_purge"
    INVITE_SENT = "invite_sent"
    SLOT_BOOKED = "slot_booked"
    ESCALATED_TO_HR = "escalated_to_hr"
    HR_LETTER_GENERATED = "hr_letter_generated"
    POLICY_UPLOADED = "policy_uploaded"
    ONBOARDING_CREATED = "onboarding_created"
    ONBOARDING_DOC_VERIFIED = "onboarding_doc_verified"
    ONBOARDING_PURGE = "onboarding_purge"
    SURVEY_ANALYZED = "survey_analyzed"
    FEEDBACK_ASSISTED = "feedback_assisted"
    ATTENDANCE_ANALYZED = "attendance_analyzed"
    EMPLOYEE_CREATED = "employee_created"
    EMPLOYEE_CONVERTED = "employee_converted"
    CONTRACT_REMINDER_SENT = "contract_reminder_sent"
    LEAVE_REQUESTED = "leave_requested"
    LEAVE_DECIDED = "leave_decided"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(50), nullable=False, default=UserRole.HIRING_MANAGER)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    token_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    created_jobs: Mapped[list[Job]] = relationship(
        back_populates="creator", foreign_keys="Job.created_by"
    )
    assigned_jobs: Mapped[list[Job]] = relationship(
        back_populates="assigned_hm", foreign_keys="Job.assigned_hm_id"
    )
    reviews: Mapped[list[HMReview]] = relationship(back_populates="reviewer")


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    department: Mapped[str | None] = mapped_column(String(255), nullable=True)
    level: Mapped[str | None] = mapped_column(String(100), nullable=True)
    jd_markdown: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default=JobStatus.DRAFT)
    blind_screening_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    assigned_hm_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    creator: Mapped[User | None] = relationship(back_populates="created_jobs", foreign_keys=[created_by])
    assigned_hm: Mapped[User | None] = relationship(back_populates="assigned_jobs", foreign_keys=[assigned_hm_id])
    rubrics: Mapped[list[Rubric]] = relationship(back_populates="job", cascade="all, delete-orphan")
    candidates: Mapped[list[Candidate]] = relationship(back_populates="job", cascade="all, delete-orphan")
    batch_jobs: Mapped[list[BatchJob]] = relationship(back_populates="job", cascade="all, delete-orphan")
    interviews: Mapped[list[Interview]] = relationship(back_populates="job", cascade="all, delete-orphan")


class Rubric(Base):
    __tablename__ = "rubrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    must_haves_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    nice_to_haves_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    interview_questions_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default=RubricStatus.DRAFT)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    job: Mapped[Job] = relationship(back_populates="rubrics")
    screenings: Mapped[list[Screening]] = relationship(back_populates="rubric")
    scorecards: Mapped[list[Scorecard]] = relationship(back_populates="rubric")


class Candidate(Base):
    __tablename__ = "candidates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"), nullable=False, index=True)
    anon_code: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    pii_vault_encrypted_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    pii_revealed_to_hm: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    parsed_profile_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    stage: Mapped[str] = mapped_column(String(50), nullable=False, default=CandidateStage.NEW)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    job: Mapped[Job] = relationship(back_populates="candidates")
    cv_files: Mapped[list[CVFile]] = relationship(back_populates="candidate", cascade="all, delete-orphan")
    screenings: Mapped[list[Screening]] = relationship(back_populates="candidate", cascade="all, delete-orphan")
    reviews: Mapped[list[HMReview]] = relationship(back_populates="candidate", cascade="all, delete-orphan")
    interviews: Mapped[list[Interview]] = relationship(back_populates="candidate", cascade="all, delete-orphan")


class CVFile(Base):
    __tablename__ = "cv_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id"), nullable=False, index=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    storage_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    mime_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    ocr_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    purged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    candidate: Mapped[Candidate] = relationship(back_populates="cv_files")


class Screening(Base):
    __tablename__ = "screenings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id"), nullable=False, index=True)
    rubric_id: Mapped[int] = mapped_column(ForeignKey("rubrics.id"), nullable=False, index=True)
    provider_used: Mapped[str | None] = mapped_column(String(100), nullable=True)
    criteria_scores_json: Mapped[list | dict | None] = mapped_column(JSON, nullable=True)
    weighted_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    match_tier: Mapped[str | None] = mapped_column(String(50), nullable=True)
    gap_summary_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    suggested_questions_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    parse_status: Mapped[str] = mapped_column(String(50), nullable=False, default=ParseStatus.PENDING)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    candidate: Mapped[Candidate] = relationship(back_populates="screenings")
    rubric: Mapped[Rubric] = relationship(back_populates="screenings")


class HMReview(Base):
    __tablename__ = "hm_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id"), nullable=False, index=True)
    reviewer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    vote: Mapped[str] = mapped_column(String(20), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    candidate: Mapped[Candidate] = relationship(back_populates="reviews")
    reviewer: Mapped[User] = relationship(back_populates="reviews")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    target_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    target_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    details_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    actor: Mapped[User | None] = relationship()


class SystemSetting(Base):
    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(255), primary_key=True)
    value_json: Mapped[dict | list | str | None] = mapped_column(JSON, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class BatchJob(Base):
    __tablename__ = "batch_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default=BatchStatus.QUEUED)
    total_files: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    processed_files: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_files: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skipped_duplicates: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    job: Mapped[Job] = relationship(back_populates="batch_jobs")
    items: Mapped[list[BatchJobItem]] = relationship(back_populates="batch", cascade="all, delete-orphan")


class BatchJobItem(Base):
    __tablename__ = "batch_job_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("batch_jobs.id"), nullable=False, index=True)
    candidate_id: Mapped[int | None] = mapped_column(ForeignKey("candidates.id"), nullable=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default=ParseStatus.PENDING)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)

    batch: Mapped[BatchJob] = relationship(back_populates="items")


# Phase 2 & 3 schema hooks


class Interview(Base):
    __tablename__ = "interviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"), nullable=False, index=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id"), nullable=False, index=True)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="scheduled")
    transcript_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    interviewer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    recording_consent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    raw_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    audio_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    audio_storage_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    audio_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    audio_purged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    job: Mapped[Job] = relationship(back_populates="interviews")
    candidate: Mapped[Candidate] = relationship(back_populates="interviews")
    scorecards: Mapped[list[Scorecard]] = relationship(back_populates="interview", cascade="all, delete-orphan")


class Scorecard(Base):
    __tablename__ = "scorecards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    interview_id: Mapped[int] = mapped_column(ForeignKey("interviews.id"), nullable=False, index=True)
    rubric_id: Mapped[int] = mapped_column(ForeignKey("rubrics.id"), nullable=False, index=True)
    scores_json: Mapped[list | dict | None] = mapped_column(JSON, nullable=True)
    overall_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    overall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    recommendation: Mapped[str | None] = mapped_column(String(50), nullable=True)
    strengths_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    red_flags_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    feedback_email_draft: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="draft", nullable=False)
    provider_used: Mapped[str | None] = mapped_column(String(100), nullable=True)
    finalized_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    interview: Mapped[Interview] = relationship(back_populates="scorecards")
    rubric: Mapped[Rubric] = relationship(back_populates="scorecards")


# Phase 3: Penjadwalan, undangan, dan follow-up kandidat


class AvailabilitySlot(Base):
    """Slot jadwal interview yang ditawarkan oleh pewawancara."""

    __tablename__ = "availability_slots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"), nullable=False, index=True)
    interviewer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    location_or_link: Mapped[str] = mapped_column(
        String(500), nullable=False, default="Google Meet / Kantor"
    )
    is_booked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    booked_interview_id: Mapped[int | None] = mapped_column(
        ForeignKey("interviews.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class ScheduleInvite(Base):
    """Undangan pemesanan jadwal yang dikirim kepada satu kandidat."""

    __tablename__ = "schedule_invites"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"), nullable=False, index=True)
    candidate_id: Mapped[int] = mapped_column(
        ForeignKey("candidates.id"), nullable=False, index=True
    )
    token: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    channel: Mapped[str] = mapped_column(String(30), nullable=False, default="email")
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="sent")
    followup_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    escalation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    booked_slot_id: Mapped[int | None] = mapped_column(
        ForeignKey("availability_slots.id"), nullable=True
    )
    interview_id: Mapped[int | None] = mapped_column(
        ForeignKey("interviews.id"), nullable=True
    )
    reminder_h1_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    reminder_h2h_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class FollowupMessageLog(Base):
    """Riwayat pesan undangan, pengingat, balasan, dan eskalasi."""

    __tablename__ = "followup_message_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    invite_id: Mapped[int] = mapped_column(
        ForeignKey("schedule_invites.id"), nullable=False, index=True
    )
    direction: Mapped[str] = mapped_column(String(20), nullable=False)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    message_type: Mapped[str] = mapped_column(String(40), nullable=False)
    content_text: Mapped[str] = mapped_column(Text, nullable=False)
    delivery_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="sent_mock"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class HRLetter(Base):
    __tablename__ = "hr_letters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    letter_type: Mapped[str] = mapped_column(String(50), nullable=False)
    letter_number: Mapped[str] = mapped_column(String(100), nullable=False)
    candidate_id: Mapped[int | None] = mapped_column(
        ForeignKey("candidates.id"), nullable=True
    )
    job_id: Mapped[int | None] = mapped_column(ForeignKey("jobs.id"), nullable=True)
    recipient_name: Mapped[str] = mapped_column(String(255), nullable=False)
    position_title: Mapped[str] = mapped_column(String(255), nullable=False)
    department: Mapped[str | None] = mapped_column(String(255), nullable=True)
    start_date: Mapped[str | None] = mapped_column(String(50), nullable=True)
    end_date: Mapped[str | None] = mapped_column(String(50), nullable=True)
    salary_idr: Mapped[int | None] = mapped_column(Integer, nullable=True)
    payload_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    rendered_markdown: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class PolicyDocument(Base):
    __tablename__ = "policy_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    chunks: Mapped[list[PolicyChunk]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class PolicyChunk(Base):
    __tablename__ = "policy_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("policy_documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    section_label: Mapped[str] = mapped_column(String(255), nullable=False)
    content_text: Mapped[str] = mapped_column(Text, nullable=False)

    document: Mapped[PolicyDocument] = relationship(back_populates="chunks")


class OnboardingCase(Base):
    __tablename__ = "onboarding_cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    candidate_id: Mapped[int | None] = mapped_column(
        ForeignKey("candidates.id"), nullable=True
    )
    job_id: Mapped[int | None] = mapped_column(ForeignKey("jobs.id"), nullable=True)
    employee_name: Mapped[str] = mapped_column(String(255), nullable=False)
    position_title: Mapped[str] = mapped_column(String(255), nullable=False)
    start_date: Mapped[str | None] = mapped_column(String(50), nullable=True)
    portal_token: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="pending_docs"
    )
    milestones_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    documents: Mapped[list[OnboardingDocument]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )


class OnboardingDocument(Base):
    __tablename__ = "onboarding_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_id: Mapped[int] = mapped_column(
        ForeignKey("onboarding_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    doc_type: Mapped[str] = mapped_column(String(30), nullable=False)
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    is_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="missing")
    original_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    storage_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    auto_check_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    purged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    uploaded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    verified_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )

    case: Mapped[OnboardingCase] = relationship(back_populates="documents")


class SurveyAnalysis(Base):
    __tablename__ = "survey_analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    survey_type: Mapped[str] = mapped_column(String(50), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    total_responses: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sentiment_breakdown_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    themes_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    division_breakdown_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    actionable_insights_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    summary_id: Mapped[str] = mapped_column(Text, nullable=False, default="")
    provider_used: Mapped[str] = mapped_column(String(100), nullable=False, default="deterministic")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class FeedbackReviewDraft(Base):
    __tablename__ = "feedback_review_drafts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employee_name: Mapped[str] = mapped_column(String(255), nullable=False)
    department: Mapped[str | None] = mapped_column(String(255), nullable=True)
    review_period: Mapped[str] = mapped_column(String(100), nullable=False)
    mode: Mapped[str] = mapped_column(String(50), nullable=False)
    raw_notes: Mapped[str] = mapped_column(Text, nullable=False)
    polished_feedback_id: Mapped[str] = mapped_column(Text, nullable=False, default="")
    bias_flags_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    suggested_okrs_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    provider_used: Mapped[str] = mapped_column(String(100), nullable=False, default="mock")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class AttendanceReport(Base):
    __tablename__ = "attendance_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    period_label: Mapped[str] = mapped_column(String(100), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    total_employees: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    anomalies_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    high_risk_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    anomalies_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    summary_id: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employee_code: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    onboarding_case_id: Mapped[int | None] = mapped_column(
        ForeignKey("onboarding_cases.id"), nullable=True
    )
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    position_title: Mapped[str] = mapped_column(String(255), nullable=False)
    department: Mapped[str | None] = mapped_column(String(255), nullable=True)
    employment_type: Mapped[str] = mapped_column(String(30), nullable=False, default="pkwt")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="active")
    start_date: Mapped[str] = mapped_column(String(50), nullable=False)
    probation_end_date: Mapped[str | None] = mapped_column(String(50), nullable=True)
    contract_end_date: Mapped[str | None] = mapped_column(String(50), nullable=True)
    annual_leave_quota: Mapped[int] = mapped_column(Integer, nullable=False, default=12)
    manager_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reminder_h30_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    reminder_h7_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class LeaveRequest(Base):
    __tablename__ = "leave_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    leave_type: Mapped[str] = mapped_column(String(30), nullable=False)
    start_date: Mapped[str] = mapped_column(String(50), nullable=False)
    end_date: Mapped[str] = mapped_column(String(50), nullable=False)
    days_count: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


__all__ = [
    "AttendanceReport",
    "AuditAction",
    "AuditLog",
    "AvailabilitySlot",
    "Base",
    "BatchJob",
    "BatchJobItem",
    "BatchStatus",
    "CVFile",
    "Candidate",
    "CandidateStage",
    "Employee",
    "FeedbackReviewDraft",
    "FollowupMessageLog",
    "HMReview",
    "HRLetter",
    "Interview",
    "Job",
    "JobStatus",
    "LeaveRequest",
    "MatchTier",
    "OnboardingCase",
    "OnboardingDocument",
    "ParseStatus",
    "PolicyChunk",
    "PolicyDocument",
    "ReviewVote",
    "Rubric",
    "RubricStatus",
    "ScheduleInvite",
    "Scorecard",
    "Screening",
    "SurveyAnalysis",
    "SystemSetting",
    "User",
    "UserRole",
]
