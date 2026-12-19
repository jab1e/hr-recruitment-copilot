"""Module 4: Performance, Engagement & People Analytics router."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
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
from app.services.export import (
    export_executive_overview_pdf,
    export_executive_overview_xlsx,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])
hr_admin_dep = Depends(require_roles(UserRole.HR_ADMIN))
hr_or_hm_dep = Depends(require_roles(UserRole.HR_ADMIN, UserRole.HIRING_MANAGER))


# ---------------------------------------------------------------------------
# 0. Executive Dashboard Overview (HR Admin & Hiring Manager)
# ---------------------------------------------------------------------------


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _parse_iso_date(value: str | None, *, end_of_day: bool = False) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.strptime(value.strip(), "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Format tanggal tidak valid: '{value}'. Gunakan YYYY-MM-DD.") from exc
    if end_of_day:
        return parsed.replace(hour=23, minute=59, second=59, microsecond=999999)
    return parsed


def _in_date_range(value: datetime | None, dt_from: datetime | None, dt_to: datetime | None) -> bool:
    if dt_from is None and dt_to is None:
        return True
    norm = _as_utc(value)
    if norm is None:
        return False
    if dt_from is not None and norm < dt_from:
        return False
    if dt_to is not None and norm > dt_to:
        return False
    return True


def _build_dashboard_overview(
    db: Session,
    current_user: User,
    department: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> DashboardOverviewOut:
    dt_from = _parse_iso_date(date_from, end_of_day=False)
    dt_to = _parse_iso_date(date_to, end_of_day=True)
    dept_filter = department.strip() if department and department.strip() else None

    is_hm = current_user.role == UserRole.HIRING_MANAGER
    job_query = db.query(Job)
    if is_hm:
        job_query = job_query.filter(Job.assigned_hm_id == current_user.id)
    all_scoped_jobs = job_query.all()
    departments = sorted({(j.department or "").strip() for j in all_scoped_jobs if (j.department or "").strip()})

    jobs = [
        j
        for j in all_scoped_jobs
        if not dept_filter or (j.department or "").strip().lower() == dept_filter.lower()
    ]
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
        candidates = [
            c
            for c in db.query(Candidate).filter(Candidate.job_id.in_(job_ids)).all()
            if _in_date_range(c.created_at, dt_from, dt_to)
        ]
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

        interviews = [
            iv
            for iv in db.query(Interview).filter(Interview.job_id.in_(job_ids)).all()
            if _in_date_range(iv.created_at, dt_from, dt_to)
        ]
        total_interviews = len(interviews)
        interview_ids = [iv.id for iv in interviews]
        if interview_ids:
            finalized_scorecards = (
                db.query(Scorecard).filter(Scorecard.interview_id.in_(interview_ids)).count()
            )

        invites = [
            inv
            for inv in db.query(ScheduleInvite).filter(ScheduleInvite.job_id.in_(job_ids)).all()
            if _in_date_range(inv.created_at, dt_from, dt_to)
        ]
        for inv in invites:
            inv_status = str(inv.status)
            if inv_status in {"sent", "pending", "reminded", "followup_1", "followup_2"}:
                active_invites += 1
            elif inv_status in {"escalated", "escalated_to_hr"}:
                escalated_invites += 1

    total_policy_docs = db.query(PolicyDocument).count()

    if is_hm:
        total_letters = 0
        onboarding_active = 0
        onboarding_completed = 0
        high_risk_attendance_anomalies = 0
    else:
        total_letters = sum(
            1
            for l in db.query(HRLetter).all()
            if _in_date_range(l.created_at, dt_from, dt_to)
        )
        onboarding_cases = [
            oc
            for oc in db.query(OnboardingCase).all()
            if _in_date_range(oc.created_at, dt_from, dt_to)
        ]
        onboarding_completed = sum(1 for oc in onboarding_cases if oc.status == "completed")
        onboarding_active = len(onboarding_cases) - onboarding_completed
        attendance_reports = [
            ar
            for ar in db.query(AttendanceReport).order_by(AttendanceReport.id.desc()).all()
            if _in_date_range(ar.created_at, dt_from, dt_to)
        ]
        latest_attendance = attendance_reports[0] if attendance_reports else None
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
        departments=departments,
        applied_filters={
            "department": dept_filter,
            "date_from": date_from.strip() if date_from and date_from.strip() else None,
            "date_to": date_to.strip() if date_to and date_to.strip() else None,
        },
    )


@router.get("/overview", response_model=DashboardOverviewOut)
def get_dashboard_overview(
    department: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = hr_or_hm_dep,
) -> DashboardOverviewOut:
    return _build_dashboard_overview(db, current_user, department=department, date_from=date_from, date_to=date_to)


@router.get("/overview/export/xlsx")
def export_overview_xlsx(
    department: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = hr_or_hm_dep,
) -> Response:
    overview = _build_dashboard_overview(db, current_user, department=department, date_from=date_from, date_to=date_to)
    content = export_executive_overview_xlsx(overview, generated_by=current_user.name)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="laporan_eksekutif_hr.xlsx"'},
    )


@router.get("/overview/export/pdf")
def export_overview_pdf(
    department: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = hr_or_hm_dep,
) -> Response:
    from app.services.company_profile import get_company_logo_path, get_company_profile

    overview = _build_dashboard_overview(db, current_user, department=department, date_from=date_from, date_to=date_to)
    content = export_executive_overview_pdf(
        overview,
        generated_by=current_user.name,
        company_profile=get_company_profile(db),
        logo_path=get_company_logo_path(db),
    )
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="laporan_eksekutif_hr.pdf"'},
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
