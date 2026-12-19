"""Module 4: Performance, Engagement & People Analytics router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    AttendanceReport,
    Candidate,
    CandidateStage,
    FeedbackReviewDraft,
    HRLetter,
    Interview,
    Job,
    JobStatus,
    MatchTier,
    OnboardingCase,
    PolicyDocument,
    ScheduleInvite,
    Scorecard,
    Screening,
    SurveyAnalysis,
    User,
    UserRole,
)
from app.schemas import (
    AttendanceReportOut,
    DashboardOverviewOut,
    FeedbackAssistIn,
    FeedbackReviewDraftOut,
    SurveyAnalysisOut,
)
from app.security import get_current_user, require_roles
from app.services.analytics_service import (
    analyze_attendance_file,
    analyze_survey_file,
    export_survey_xlsx,
    generate_feedback_or_okr,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])
hr_admin_dep = Depends(require_roles(UserRole.HR_ADMIN))
hr_or_hm_dep = Depends(require_roles(UserRole.HR_ADMIN, UserRole.HIRING_MANAGER))


# ---------------------------------------------------------------------------
# 0. Executive Dashboard Overview (HR Admin & Hiring Manager)
# ---------------------------------------------------------------------------


@router.get("/overview", response_model=DashboardOverviewOut)
def get_dashboard_overview(
    db: Session = Depends(get_db),
    current_user: User = hr_or_hm_dep,
) -> DashboardOverviewOut:
    is_hm = current_user.role == UserRole.HIRING_MANAGER

    job_query = db.query(Job)
    if is_hm:
        job_query = job_query.filter(Job.assigned_hm_id == current_user.id)
    jobs = job_query.all()
    job_ids = [j.id for j in jobs]

    total_jobs = len(jobs)
    open_jobs = sum(1 for j in jobs if str(j.status) == JobStatus.OPEN or str(j.status) == "open")

    funnel_stages = [
        CandidateStage.NEW,
        CandidateStage.SCREENED,
        CandidateStage.SHORTLISTED,
        CandidateStage.INTERVIEW,
        CandidateStage.OFFER,
        CandidateStage.REJECTED,
        CandidateStage.ON_HOLD,
    ]
    pipeline_funnel = {str(s): 0 for s in funnel_stages}
    match_tiers = {
        str(MatchTier.STRONG_MATCH): 0,
        str(MatchTier.POTENTIAL): 0,
        str(MatchTier.NEEDS_REVIEW): 0,
    }

    total_candidates = 0
    total_interviews = 0
    finalized_scorecards = 0
    active_invites = 0
    escalated_invites = 0

    if job_ids:
        candidates = db.query(Candidate).filter(Candidate.job_id.in_(job_ids)).all()
        total_candidates = len(candidates)
        for c in candidates:
            stage_key = str(c.stage)
            pipeline_funnel[stage_key] = pipeline_funnel.get(stage_key, 0) + 1

        candidate_ids = [c.id for c in candidates]
        if candidate_ids:
            screenings = (
                db.query(Screening)
                .filter(Screening.candidate_id.in_(candidate_ids))
                .order_by(Screening.id.desc())
                .all()
            )
            seen_candidates: set[int] = set()
            for sc in screenings:
                if sc.candidate_id in seen_candidates:
                    continue
                seen_candidates.add(sc.candidate_id)
                tier_key = str(sc.match_tier)
                if tier_key in match_tiers:
                    match_tiers[tier_key] += 1

        interviews = db.query(Interview).filter(Interview.job_id.in_(job_ids)).all()
        total_interviews = len(interviews)
        interview_ids = [iv.id for iv in interviews]
        if interview_ids:
            finalized_scorecards = (
                db.query(Scorecard).filter(Scorecard.interview_id.in_(interview_ids)).count()
            )

        invites = db.query(ScheduleInvite).filter(ScheduleInvite.job_id.in_(job_ids)).all()
        for inv in invites:
            inv_status = str(inv.status)
            if inv_status in {"sent", "pending", "reminded", "followup_1", "followup_2"}:
                active_invites += 1
            elif inv_status == "escalated":
                escalated_invites += 1

    total_policy_docs = db.query(PolicyDocument).count()

    if is_hm:
        total_letters = 0
        onboarding_active = 0
        onboarding_completed = 0
        high_risk_attendance_anomalies = 0
    else:
        total_letters = db.query(HRLetter).count()
        onboarding_cases = db.query(OnboardingCase).all()
        onboarding_completed = sum(1 for oc in onboarding_cases if oc.status == "completed")
        onboarding_active = len(onboarding_cases) - onboarding_completed
        latest_attendance = (
            db.query(AttendanceReport).order_by(AttendanceReport.id.desc()).first()
        )
        high_risk_attendance_anomalies = (
            latest_attendance.high_risk_count if latest_attendance else 0
        )

    return DashboardOverviewOut(
        total_jobs=total_jobs,
        open_jobs=open_jobs,
        total_candidates=total_candidates,
        pipeline_funnel=pipeline_funnel,
        match_tiers=match_tiers,
        total_interviews=total_interviews,
        finalized_scorecards=finalized_scorecards,
        active_invites=active_invites,
        escalated_invites=escalated_invites,
        total_letters=total_letters,
        total_policy_docs=total_policy_docs,
        onboarding_active=onboarding_active,
        onboarding_completed=onboarding_completed,
        high_risk_attendance_anomalies=high_risk_attendance_anomalies,
    )


# ---------------------------------------------------------------------------
# 1. Surveys & Exit Interviews (HR Admin only)
# ---------------------------------------------------------------------------


@router.get("/surveys", response_model=list[SurveyAnalysisOut])
def list_surveys(
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> list[SurveyAnalysis]:
    return db.query(SurveyAnalysis).order_by(SurveyAnalysis.id.desc()).all()


@router.post("/surveys/analyze", response_model=SurveyAnalysisOut, status_code=status.HTTP_201_CREATED)
async def analyze_survey(
    title: str = Form(...),
    survey_type: str = Form("engagement"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> SurveyAnalysis:
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="File survei kosong.")
    return analyze_survey_file(
        db,
        title=title,
        survey_type=survey_type,
        filename=file.filename or "survey.csv",
        content_bytes=content,
        actor_id=current_user.id,
    )


@router.get("/surveys/{report_id}", response_model=SurveyAnalysisOut)
def get_survey(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> SurveyAnalysis:
    report = db.get(SurveyAnalysis, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Laporan survei tidak ditemukan.")
    return report


@router.get("/surveys/{report_id}/export/xlsx")
def export_survey(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> Response:
    report = db.get(SurveyAnalysis, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Laporan survei tidak ditemukan.")
    xlsx_bytes = export_survey_xlsx(report)
    filename = f"survei_{report.id}.xlsx"
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ---------------------------------------------------------------------------
# 2. Feedback & OKR Assistant (HR Admin & Hiring Manager)
# ---------------------------------------------------------------------------


@router.get("/feedback", response_model=list[FeedbackReviewDraftOut])
def list_feedback_drafts(
    db: Session = Depends(get_db),
    current_user: User = hr_or_hm_dep,
) -> list[FeedbackReviewDraft]:
    query = db.query(FeedbackReviewDraft)
    if current_user.role == UserRole.HIRING_MANAGER:
        query = query.filter(FeedbackReviewDraft.created_by == current_user.id)
    return query.order_by(FeedbackReviewDraft.id.desc()).all()


@router.post("/feedback/assist", response_model=FeedbackReviewDraftOut, status_code=status.HTTP_201_CREATED)
def assist_feedback(
    payload: FeedbackAssistIn,
    db: Session = Depends(get_db),
    current_user: User = hr_or_hm_dep,
) -> FeedbackReviewDraft:
    return generate_feedback_or_okr(db, payload, actor_id=current_user.id)


# ---------------------------------------------------------------------------
# 3. Attendance & Burnout Anomalies (HR Admin only)
# ---------------------------------------------------------------------------


@router.get("/attendance", response_model=list[AttendanceReportOut])
def list_attendance_reports(
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> list[AttendanceReport]:
    return db.query(AttendanceReport).order_by(AttendanceReport.id.desc()).all()


@router.post("/attendance/analyze", response_model=AttendanceReportOut, status_code=status.HTTP_201_CREATED)
async def analyze_attendance(
    title: str = Form(...),
    period_label: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> AttendanceReport:
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="File absensi kosong.")
    return analyze_attendance_file(
        db,
        title=title,
        period_label=period_label,
        filename=file.filename or "attendance.csv",
        content_bytes=content,
        actor_id=current_user.id,
    )


@router.get("/attendance/{report_id}", response_model=AttendanceReportOut)
def get_attendance_report(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> AttendanceReport:
    report = db.get(AttendanceReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Laporan absensi tidak ditemukan.")
    return report
