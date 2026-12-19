"""Lightweight Leave & Permission Tracker router."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AuditAction, AuditLog, Employee, LeaveRequest, User, UserRole, utcnow
from app.schemas import LeaveBalanceOut, LeaveDecisionIn, LeaveRequestCreate, LeaveRequestOut
from app.security import require_roles

router = APIRouter(prefix="/leaves", tags=["leaves"])
hr_or_hm_dep = Depends(require_roles(UserRole.HR_ADMIN, UserRole.HIRING_MANAGER))


def _calculate_business_days(start_str: str, end_str: str) -> int:
    try:
        start = datetime.strptime(start_str.strip()[:10], "%Y-%m-%d").date()
        end = datetime.strptime(end_str.strip()[:10], "%Y-%m-%d").date()
    except ValueError as exc:
        raise HTTPException(
            status_code=400, detail="Format tanggal harus YYYY-MM-DD."
        ) from exc
    if end < start:
        raise HTTPException(
            status_code=400, detail="Tanggal selesai tidak boleh sebelum tanggal mulai."
        )
    days = 0
    cur = start
    while cur <= end:
        if cur.weekday() < 5:
            days += 1
        cur += timedelta(days=1)
    return max(1, days)


def _compute_balance(db: Session, emp: Employee, year: int) -> LeaveBalanceOut:
    year_prefix = f"{year}-"
    requests = (
        db.query(LeaveRequest)
        .filter(
            LeaveRequest.employee_id == emp.id,
            LeaveRequest.leave_type == "annual",
        )
        .all()
    )
    used_days = sum(
        r.days_count
        for r in requests
        if r.status == "approved" and r.start_date.startswith(year_prefix)
    )
    pending_days = sum(
        r.days_count
        for r in requests
        if r.status == "pending" and r.start_date.startswith(year_prefix)
    )
    return LeaveBalanceOut(
        employee_id=emp.id,
        employee_code=emp.employee_code,
        employee_name=emp.full_name,
        year=year,
        quota_days=emp.annual_leave_quota,
        used_days=used_days,
        pending_days=pending_days,
        remaining_days=max(0, emp.annual_leave_quota - used_days),
    )


def _check_employee_access(user: User, emp: Employee) -> None:
    if user.role == UserRole.HIRING_MANAGER and emp.manager_id != user.id:
        raise HTTPException(
            status_code=403, detail="Anda tidak memiliki akses ke karyawan ini."
        )


@router.get("", response_model=list[LeaveRequestOut])
def list_leaves(
    leave_status: str | None = Query(default=None, alias="status"),
    employee_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = hr_or_hm_dep,
) -> list[LeaveRequestOut]:
    emp_query = db.query(Employee)
    if current_user.role == UserRole.HIRING_MANAGER:
        emp_query = emp_query.filter(Employee.manager_id == current_user.id)
    employees = {e.id: e for e in emp_query.all()}
    if not employees:
        return []

    query = db.query(LeaveRequest).filter(LeaveRequest.employee_id.in_(list(employees.keys())))
    if leave_status:
        query = query.filter(LeaveRequest.status == leave_status)
    if employee_id is not None:
        query = query.filter(LeaveRequest.employee_id == employee_id)
    rows = query.order_by(LeaveRequest.id.desc()).all()
    return [
        LeaveRequestOut(
            id=r.id,
            employee_id=r.employee_id,
            employee_name=employees[r.employee_id].full_name if r.employee_id in employees else "",
            leave_type=r.leave_type,
            start_date=r.start_date,
            end_date=r.end_date,
            days_count=r.days_count,
            reason=r.reason,
            status=r.status,
            reviewed_by=r.reviewed_by,
            review_notes=r.review_notes,
            reviewed_at=r.reviewed_at,
            created_by=r.created_by,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/balances", response_model=list[LeaveBalanceOut])
def list_leave_balances(
    year: int | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = hr_or_hm_dep,
) -> list[LeaveBalanceOut]:
    target_year = year or datetime.now(timezone.utc).year
    emp_query = db.query(Employee).filter(Employee.status == "active")
    if current_user.role == UserRole.HIRING_MANAGER:
        emp_query = emp_query.filter(Employee.manager_id == current_user.id)
    return [_compute_balance(db, e, target_year) for e in emp_query.order_by(Employee.id.asc()).all()]


@router.post("", response_model=LeaveRequestOut, status_code=status.HTTP_201_CREATED)
def create_leave_request(
    payload: LeaveRequestCreate,
    db: Session = Depends(get_db),
    current_user: User = hr_or_hm_dep,
) -> LeaveRequestOut:
    emp = db.get(Employee, payload.employee_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Karyawan tidak ditemukan.")
    _check_employee_access(current_user, emp)

    days_count = _calculate_business_days(payload.start_date, payload.end_date)
    req_year = int(payload.start_date[:4])
    if payload.leave_type == "annual":
        bal = _compute_balance(db, emp, req_year)
        if days_count > bal.remaining_days:
            raise HTTPException(
                status_code=400,
                detail=f"Sisa cuti tahunan tidak mencukupi ({bal.remaining_days} hari tersisa, diajukan {days_count} hari).",
            )

    req = LeaveRequest(
        employee_id=emp.id,
        leave_type=payload.leave_type,
        start_date=payload.start_date[:10],
        end_date=payload.end_date[:10],
        days_count=days_count,
        reason=payload.reason.strip(),
        status="pending",
        created_by=current_user.id,
    )
    db.add(req)
    db.flush()
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action=AuditAction.LEAVE_REQUESTED,
            target_type="leave_request",
            target_id=req.id,
            details_json={
                "employee_id": emp.id,
                "leave_type": req.leave_type,
                "days_count": days_count,
            },
        )
    )
    db.commit()
    db.refresh(req)
    return LeaveRequestOut(
        id=req.id,
        employee_id=req.employee_id,
        employee_name=emp.full_name,
        leave_type=req.leave_type,
        start_date=req.start_date,
        end_date=req.end_date,
        days_count=req.days_count,
        reason=req.reason,
        status=req.status,
        reviewed_by=req.reviewed_by,
        review_notes=req.review_notes,
        reviewed_at=req.reviewed_at,
        created_by=req.created_by,
        created_at=req.created_at,
    )


@router.patch("/{leave_id}/decision", response_model=LeaveRequestOut)
def decide_leave_request(
    leave_id: int,
    payload: LeaveDecisionIn,
    db: Session = Depends(get_db),
    current_user: User = hr_or_hm_dep,
) -> LeaveRequestOut:
    req = db.get(LeaveRequest, leave_id)
    if not req:
        raise HTTPException(status_code=404, detail="Pengajuan cuti tidak ditemukan.")
    emp = db.get(Employee, req.employee_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Karyawan tidak ditemukan.")
    _check_employee_access(current_user, emp)

    if req.status != "pending":
        raise HTTPException(
            status_code=400, detail="Pengajuan cuti ini sudah diputuskan sebelumnya."
        )

    if payload.decision == "approved" and req.leave_type == "annual":
        req_year = int(req.start_date[:4])
        bal = _compute_balance(db, emp, req_year)
        if req.days_count > bal.remaining_days:
            raise HTTPException(
                status_code=400,
                detail=f"Sisa cuti tahunan tidak mencukupi ({bal.remaining_days} hari tersisa).",
            )

    req.status = payload.decision
    req.reviewed_by = current_user.id
    req.review_notes = payload.review_notes
    req.reviewed_at = utcnow()
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action=AuditAction.LEAVE_DECIDED,
            target_type="leave_request",
            target_id=req.id,
            details_json={"decision": req.status, "employee_id": emp.id},
        )
    )
    db.commit()
    db.refresh(req)
    return LeaveRequestOut(
        id=req.id,
        employee_id=req.employee_id,
        employee_name=emp.full_name,
        leave_type=req.leave_type,
        start_date=req.start_date,
        end_date=req.end_date,
        days_count=req.days_count,
        reason=req.reason,
        status=req.status,
        reviewed_by=req.reviewed_by,
        review_notes=req.review_notes,
        reviewed_at=req.reviewed_at,
        created_by=req.created_by,
        created_at=req.created_at,
    )
