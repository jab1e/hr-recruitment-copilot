"""Module 4: Performance, Engagement & People Analytics router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    AttendanceReport,
    FeedbackReviewDraft,
    SurveyAnalysis,
    User,
    UserRole,
)
from app.schemas import (
    AttendanceReportOut,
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
