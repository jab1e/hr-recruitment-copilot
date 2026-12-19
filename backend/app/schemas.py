"""Pydantic request/response schemas for the API."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

Role = Literal["hr_admin", "hiring_manager"]


def _validate_email(value: str) -> str:
    value = value.strip().lower()
    local, sep, domain = value.partition("@")
    if not sep or not local or "." not in domain or " " in value:
        raise ValueError("Invalid email address")
    return value


# ---- Auth ----


class LoginRequest(BaseModel):
    email: str
    password: str = Field(min_length=1)

    _email = field_validator("email")(_validate_email)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserCreate(BaseModel):
    email: str
    password: str = Field(min_length=8)
    name: str = Field(min_length=1, max_length=255)
    role: Role = "hiring_manager"

    _email = field_validator("email")(_validate_email)


class UserUpdate(BaseModel):
    password: str | None = Field(default=None, min_length=8)
    name: str | None = Field(default=None, min_length=1, max_length=255)
    role: Role | None = None
    is_active: bool | None = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    role: str
    is_active: bool
    created_at: datetime


# ---- Jobs ----


class JobCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    department: str | None = None
    level: str | None = None
    jd_markdown: str | None = None
    blind_screening_default: bool = True
    assigned_hm_id: int | None = None


class JobUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    department: str | None = None
    level: str | None = None
    jd_markdown: str | None = None
    status: Literal["draft", "open", "closed"] | None = None
    blind_screening_default: bool | None = None
    assigned_hm_id: int | None = None


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    department: str | None
    level: str | None
    jd_markdown: str | None
    status: str
    blind_screening_default: bool
    created_by: int | None
    assigned_hm_id: int | None
    created_at: datetime


# ---- Rubrics ----


class RubricGenerateRequest(BaseModel):
    jd_markdown: str | None = Field(
        default=None, description="Override the job description sent to the AI provider."
    )


class RubricCreate(BaseModel):
    must_haves_json: list[Any] = Field(default_factory=list)
    nice_to_haves_json: list[Any] = Field(default_factory=list)
    interview_questions_json: list[Any] = Field(default_factory=list)


class RubricOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    version: int
    must_haves_json: list[Any]
    nice_to_haves_json: list[Any]
    interview_questions_json: list[Any]
    status: str
    created_at: datetime


class RubricGenerateResponse(BaseModel):
    rubric: RubricOut | None
    generated: bool
    provider_used: str | None = None
    jd_markdown: str | None = None


# ---- Screening & Candidates ----


class CandidatePIIOut(BaseModel):
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    address: str | None = None
    age_or_dob: str | None = None
    gender: str | None = None


class HMReviewIn(BaseModel):
    vote: Literal["yes", "maybe", "no"]
    comment: str | None = None


class HMReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    candidate_id: int
    reviewer_id: int
    reviewer_name: str | None = None
    vote: str
    comment: str | None = None
    updated_at: datetime


class ScreeningOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    candidate_id: int
    rubric_id: int
    provider_used: str | None
    criteria_scores_json: list[Any] | dict[str, Any] | None
    weighted_score: float | None
    match_tier: str | None
    gap_summary_id: str | None
    suggested_questions_json: list[Any] | None
    parse_status: str
    error_message: str | None
    created_at: datetime


class CandidateOut(BaseModel):
    id: int
    job_id: int
    anon_code: str
    stage: str
    pii_revealed_to_hm: bool
    blind_active: bool
    pii: CandidatePIIOut | None = None
    weighted_score: float | None = None
    match_tier: str | None = None
    parse_status: str | None = None
    gap_summary_id: str | None = None
    hm_vote_summary: dict[str, int] = Field(default_factory=dict)
    created_at: datetime


class CandidateDetailOut(CandidateOut):
    parsed_profile_json: dict[str, Any] | None = None
    screening: ScreeningOut | None = None
    reviews: list[HMReviewOut] = Field(default_factory=list)


class StageUpdateIn(BaseModel):
    stage: Literal["new", "screened", "shortlisted", "interview", "offer", "rejected", "on_hold"]


class RevealPIIIn(BaseModel):
    reveal_to_hm: bool = False


class BatchJobItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    batch_id: int
    candidate_id: int | None
    filename: str
    status: str
    message: str | None


class BatchJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    status: str
    total_files: int
    processed_files: int
    failed_files: int
    skipped_duplicates: int
    created_at: datetime
    items: list[BatchJobItemOut] = Field(default_factory=list)


class JobWithStatsOut(JobOut):
    candidate_count: int = 0
    strong_match_count: int = 0
    shortlisted_count: int = 0
    rubric_status: str | None = None


# ---- Settings ----


class AISettingsOut(BaseModel):
    provider: str
    base_url: str
    model: str
    api_key_configured: bool


class AISettingsUpdate(BaseModel):
    provider: Literal["mock", "gemini", "openai_compatible"] | None = None
    base_url: str | None = None
    model: str | None = None
    api_key: str | None = None


class RetentionSettings(BaseModel):
    retention_days: int = Field(ge=1, le=3650)


class RetentionPreviewItemOut(BaseModel):
    category: Literal["cv_file", "interview_audio", "onboarding_document"]
    record_id: int
    label: str
    expires_at: datetime
    days_remaining: int
    is_expired: bool


class RetentionPreviewOut(BaseModel):
    retention_days: int
    expired_count: int
    expiring_soon_count: int
    active_tracked_count: int
    items: list[RetentionPreviewItemOut] = Field(default_factory=list)


class NotificationSettingsOut(BaseModel):
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_from: str = ""
    smtp_password_configured: bool = False
    public_booking_base_url: str = "http://127.0.0.1:5173/booking"
    webhook_url: str = ""
    webhook_enabled: bool = False
    webhook_events: list[str] = Field(
        default_factory=lambda: [
            "escalation",
            "burnout_high_risk",
            "onboarding_upload",
            "contract_reminder",
        ]
    )


class NotificationSettingsUpdate(BaseModel):
    smtp_host: str | None = None
    smtp_port: int | None = Field(default=None, ge=1, le=65535)
    smtp_user: str | None = None
    smtp_from: str | None = None
    smtp_password: str | None = None
    public_booking_base_url: str | None = None
    webhook_url: str | None = None
    webhook_enabled: bool | None = None
    webhook_events: list[str] | None = None


class TestEmailIn(BaseModel):
    to_email: str = Field(min_length=3, max_length=255)


class NotificationTestOut(BaseModel):
    ok: bool
    channel: str
    mode: str
    message: str


# ---- Audit ----

class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_id: int | None
    action: str
    target_type: str | None
    target_id: int | None
    details_json: dict[str, Any] | None
    timestamp: datetime


# ---- Health ----


class HealthOut(BaseModel):
    status: Literal["ok"]
    app: str
    version: str

# ---- Interview & Scorecard (Phase 2) ----


class InterviewCreate(BaseModel):
    scheduled_at: datetime | None = None


class InterviewUpdate(BaseModel):
    scheduled_at: datetime | None = None
    status: str | None = None
    transcript_text: str | None = None
    raw_notes: str | None = None


class InterviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    candidate_id: int
    interviewer_id: int | None
    scheduled_at: datetime | None
    status: str
    recording_consent: bool
    transcript_text: str | None
    raw_notes: str | None
    audio_filename: str | None
    audio_expires_at: datetime | None
    audio_purged_at: datetime | None
    created_at: datetime
    scorecard: ScorecardOut | None = None


class ScorecardCriterionOut(BaseModel):
    criterion_id: str
    label: str
    category: Literal["must_have", "nice_to_have"]
    score: int = Field(ge=1, le=5)
    evidence_quote: str
    notes_id: str


class ScorecardOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    interview_id: int
    rubric_id: int
    scores_json: list[Any] | dict[str, Any] | None
    overall_notes: str | None
    overall_score: float | None
    recommendation: str | None
    strengths_json: list[Any] | None
    red_flags_json: list[Any] | None
    feedback_email_draft: str | None
    status: str
    provider_used: str | None
    finalized_by: int | None
    finalized_at: datetime | None
    created_at: datetime


class ScorecardUpdate(BaseModel):
    scores_json: list[dict[str, Any]] = Field(default_factory=list)
    overall_notes: str | None = None
    strengths_json: list[str] = Field(default_factory=list)
    red_flags_json: list[str] = Field(default_factory=list)
    feedback_email_draft: str | None = None


class ScorecardGenerateOut(BaseModel):
    scorecard: ScorecardOut
    generated: bool
    provider_used: str | None = None


InterviewOut.model_rebuild()


class InterviewAudioOut(BaseModel):
    interview_id: int
    transcript_text: str
    recording_consent: bool
    audio_expires_at: datetime | None = None


# ---- Scheduling & Follow-up (Phase 3) ----

InviteChannel = Literal["email", "whatsapp", "both"]
InviteStatus = Literal["sent", "booked", "rescheduled", "escalated_to_hr", "expired"]


class AvailabilitySlotCreate(BaseModel):
    """Permintaan pembuatan slot jadwal interview."""

    interviewer_id: int | None = None
    start_time: datetime
    end_time: datetime
    location_or_link: str = Field(
        default="Google Meet / Kantor", min_length=1, max_length=500
    )


class AvailabilitySlotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    interviewer_id: int
    interviewer_name: str | None = None
    start_time: datetime
    end_time: datetime
    location_or_link: str
    is_booked: bool
    booked_interview_id: int | None = None
    created_at: datetime

    @field_serializer("start_time", "end_time", "created_at")
    def _serialize_utc(self, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class ScheduleInviteCreate(BaseModel):
    """Kanal awal yang dipakai untuk mengirim undangan jadwal."""

    channel: InviteChannel = "email"


class FollowupMessageLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    invite_id: int
    direction: str
    channel: str
    message_type: str
    content_text: str
    delivery_status: str
    created_at: datetime


class ScheduleInviteOut(BaseModel):
    """Undangan jadwal beserta slot dan riwayat pesannya."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    candidate_id: int
    candidate_anon_code: str | None = None
    token: str
    channel: str
    status: str
    followup_count: int = 0
    escalation_reason: str | None = None
    booked_slot_id: int | None = None
    interview_id: int | None = None
    booked_slot: AvailabilitySlotOut | None = None
    messages: list[FollowupMessageLogOut] = Field(default_factory=list)
    reminder_h1_sent_at: datetime | None = None
    reminder_h2h_sent_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class InviteReplyOut(ScheduleInviteOut):
    """Hasil simulasi balasan kandidat, termasuk notifikasi eskalasi."""

    detected_topic: str | None = None
    escalation_notice: str | None = None


class PublicBookingOut(BaseModel):
    """Tampilan booking publik: hanya data yang boleh dilihat kandidat."""

    token: str
    job_title: str
    status: str
    candidate_anon_code: str | None = None
    available_slots: list[AvailabilitySlotOut] = Field(default_factory=list)
    booked_slot: AvailabilitySlotOut | None = None
    escalation_reason: str | None = None


class BookSlotIn(BaseModel):
    slot_id: int


class CandidateMessageIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class ReminderRunOut(BaseModel):
    """Ringkasan pengiriman reminder H-1 dan H-2 jam."""

    h1: int = 0
    h2h: int = 0
    h1_sent: int = 0
    h2h_sent: int = 0
    reminder_h1: int = 0
    reminder_h2h: int = 0
    scanned: int = 0
    total: int = 0


# ---------------------------------------------------------------------------
# Module 4: Performance, Engagement & People Analytics
# ---------------------------------------------------------------------------


class SurveyThemeOut(BaseModel):
    theme: str
    count: int
    sentiment: str
    sample_quotes: list[str] = Field(default_factory=list)


class SurveyDivisionOut(BaseModel):
    division: str
    count: int
    avg_score: float | None = None
    negative_count: int = 0


class SurveyAnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    survey_type: str
    original_filename: str
    total_responses: int
    sentiment_breakdown_json: dict[str, int]
    themes_json: list[dict[str, Any]]
    division_breakdown_json: list[dict[str, Any]]
    actionable_insights_json: list[str]
    summary_id: str
    provider_used: str
    created_by: int
    created_at: datetime


class FeedbackAssistIn(BaseModel):
    employee_name: str = Field(min_length=1, max_length=255)
    department: str | None = Field(default=None, max_length=255)
    review_period: str = Field(min_length=1, max_length=100)
    mode: str = Field(default="feedback_polish", pattern="^(feedback_polish|okr_builder)$")
    raw_notes: str = Field(min_length=1, max_length=8000)


class OKRSuggestionOut(BaseModel):
    objective: str
    key_results: list[str] = Field(default_factory=list)


class FeedbackReviewDraftOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_name: str
    department: str | None = None
    review_period: str
    mode: str
    raw_notes: str
    polished_feedback_id: str
    bias_flags_json: list[str]
    suggested_okrs_json: list[dict[str, Any]]
    provider_used: str
    created_by: int
    created_at: datetime


class AttendanceAnomalyOut(BaseModel):
    employee_name: str
    division: str
    late_count: int
    total_overtime_hours: float
    absence_days: int
    risk_level: str
    flags: list[str] = Field(default_factory=list)


class AttendanceReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    period_label: str
    original_filename: str
    total_employees: int
    total_records: int
    anomalies_count: int
    high_risk_count: int
    anomalies_json: list[dict[str, Any]]
    summary_id: str
    created_by: int
    created_at: datetime


class DashboardOverviewOut(BaseModel):
    total_jobs: int = 0
    open_jobs: int = 0
    total_candidates: int = 0
    pipeline_funnel: dict[str, int] = Field(default_factory=dict)
    match_tiers: dict[str, int] = Field(default_factory=dict)
    total_interviews: int = 0
    finalized_scorecards: int = 0
    active_invites: int = 0
    escalated_invites: int = 0
    total_letters: int = 0
    total_policy_docs: int = 0
    onboarding_active: int = 0
    onboarding_completed: int = 0
    high_risk_attendance_anomalies: int = 0
    departments: list[str] = Field(default_factory=list)
    applied_filters: dict[str, str | None] = Field(default_factory=dict)


class CompanyProfileOut(BaseModel):
    company_name: str = "PT Nusantara Talenta Indonesia"
    company_address: str = ""
    company_phone: str = ""
    company_email: str = ""
    company_website: str = ""
    hr_signer_name: str = "Kepala Departemen HR"
    hr_signer_title: str = "HR Manager"
    logo_filename: str | None = None
    has_logo: bool = False


class CompanyProfileUpdate(BaseModel):
    company_name: str | None = None
    company_address: str | None = None
    company_phone: str | None = None
    company_email: str | None = None
    company_website: str | None = None
    hr_signer_name: str | None = None
    hr_signer_title: str | None = None


class EmployeeCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=255)
    email: str | None = None
    phone: str | None = None
    position_title: str = Field(min_length=1, max_length=255)
    department: str | None = None
    employment_type: Literal["pkwt", "pkwtt", "probation", "intern"] = "pkwt"
    status: Literal["active", "resigned", "terminated"] = "active"
    start_date: str = Field(min_length=10, max_length=50)
    probation_end_date: str | None = None
    contract_end_date: str | None = None
    annual_leave_quota: int = Field(default=12, ge=0, le=60)
    manager_id: int | None = None


class EmployeeUpdate(BaseModel):
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    position_title: str | None = None
    department: str | None = None
    employment_type: Literal["pkwt", "pkwtt", "probation", "intern"] | None = None
    status: Literal["active", "resigned", "terminated"] | None = None
    probation_end_date: str | None = None
    contract_end_date: str | None = None
    annual_leave_quota: int | None = Field(default=None, ge=0, le=60)
    manager_id: int | None = None


class EmployeeOut(BaseModel):
    id: int
    employee_code: str
    onboarding_case_id: int | None = None
    full_name: str
    email: str | None = None
    phone: str | None = None
    position_title: str
    department: str | None = None
    employment_type: str
    status: str
    start_date: str
    probation_end_date: str | None = None
    contract_end_date: str | None = None
    annual_leave_quota: int = 12
    manager_id: int | None = None
    reminder_h30_sent_at: datetime | None = None
    reminder_h7_sent_at: datetime | None = None
    created_by: int
    created_at: datetime
    days_to_contract_end: int | None = None
    days_to_probation_end: int | None = None
    alert_level: str | None = None


class ConvertOnboardingIn(BaseModel):
    employment_type: Literal["pkwt", "pkwtt", "probation", "intern"] = "pkwt"
    department: str | None = None
    probation_end_date: str | None = None
    contract_end_date: str | None = None
    manager_id: int | None = None
    annual_leave_quota: int = Field(default=12, ge=0, le=60)


class ContractReminderRunOut(BaseModel):
    scanned: int = 0
    h30_sent: int = 0
    h7_sent: int = 0


class LeaveRequestCreate(BaseModel):
    employee_id: int
    leave_type: Literal["annual", "sick", "unpaid", "special"]
    start_date: str = Field(min_length=10, max_length=50)
    end_date: str = Field(min_length=10, max_length=50)
    reason: str = Field(min_length=1, max_length=2000)


class LeaveDecisionIn(BaseModel):
    decision: Literal["approved", "rejected"]
    review_notes: str | None = None


class LeaveRequestOut(BaseModel):
    id: int
    employee_id: int
    employee_name: str = ""
    leave_type: str
    start_date: str
    end_date: str
    days_count: int
    reason: str
    status: str
    reviewed_by: int | None = None
    review_notes: str | None = None
    reviewed_at: datetime | None = None
    created_by: int
    created_at: datetime


class LeaveBalanceOut(BaseModel):
    employee_id: int
    employee_code: str
    employee_name: str
    year: int
    quota_days: int
    used_days: int
    pending_days: int
    remaining_days: int
