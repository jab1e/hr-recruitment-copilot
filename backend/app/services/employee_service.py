"""Active Employee Directory & PKWT/Probation reminder service."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditAction, AuditLog, Employee, OnboardingCase, utcnow


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return datetime.strptime(value.strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _days_until(value: str | None, today: date | None = None) -> int | None:
    target = _parse_date(value)
    if target is None:
        return None
    ref = today or datetime.now(timezone.utc).date()
    return (target - ref).days


def serialize_employee(emp: Employee) -> dict[str, Any]:
    today = datetime.now(timezone.utc).date()
    days_contract = _days_until(emp.contract_end_date, today)
    days_probation = _days_until(emp.probation_end_date, today)

    candidates = [d for d in (days_contract, days_probation) if d is not None and d >= 0]
    nearest = min(candidates) if candidates else None
    alert_level: str | None = None
    if emp.status == "active" and nearest is not None:
        if nearest <= 7:
            alert_level = "h7"
        elif nearest <= 30:
            alert_level = "h30"

    return {
        "id": emp.id,
        "employee_code": emp.employee_code,
        "onboarding_case_id": emp.onboarding_case_id,
        "full_name": emp.full_name,
        "email": emp.email,
        "phone": emp.phone,
        "position_title": emp.position_title,
        "department": emp.department,
        "employment_type": emp.employment_type,
        "status": emp.status,
        "start_date": emp.start_date,
        "probation_end_date": emp.probation_end_date,
        "contract_end_date": emp.contract_end_date,
        "annual_leave_quota": emp.annual_leave_quota,
        "manager_id": emp.manager_id,
        "reminder_h30_sent_at": emp.reminder_h30_sent_at,
        "reminder_h7_sent_at": emp.reminder_h7_sent_at,
        "created_by": emp.created_by,
        "created_at": emp.created_at,
        "days_to_contract_end": days_contract,
        "days_to_probation_end": days_probation,
        "alert_level": alert_level,
    }


def generate_employee_code(db: Session) -> str:
    count = db.query(Employee).count()
    seq = count + 1
    while db.query(Employee).filter(Employee.employee_code == f"EMP-{seq:03d}").first():
        seq += 1
    return f"EMP-{seq:03d}"


def convert_onboarding_to_employee(
    db: Session,
    case: OnboardingCase,
    *,
    employment_type: str,
    department: str | None,
    probation_end_date: str | None,
    contract_end_date: str | None,
    manager_id: int | None,
    annual_leave_quota: int,
    actor_id: int,
) -> Employee:
    existing = db.query(Employee).filter(Employee.onboarding_case_id == case.id).first()
    if existing:
        raise ValueError("Kasus onboarding ini sudah dikonversi menjadi karyawan aktif.")

    start_str = (case.start_date or datetime.now(timezone.utc).date().isoformat())[:10]
    prob_end = probation_end_date
    if not prob_end and employment_type in {"probation", "pkwtt"}:
        parsed_start = _parse_date(start_str)
        if parsed_start:
            prob_end = (parsed_start + timedelta(days=90)).isoformat()

    emp = Employee(
        employee_code=generate_employee_code(db),
        onboarding_case_id=case.id,
        full_name=case.employee_name,
        position_title=case.position_title,
        department=department,
        employment_type=employment_type,
        status="active",
        start_date=start_str,
        probation_end_date=prob_end,
        contract_end_date=contract_end_date,
        annual_leave_quota=annual_leave_quota,
        manager_id=manager_id,
        created_by=actor_id,
    )
    db.add(emp)
    db.flush()
    db.add(
        AuditLog(
            actor_id=actor_id,
            action=AuditAction.EMPLOYEE_CONVERTED,
            target_type="employee",
            target_id=emp.id,
            details_json={"onboarding_case_id": case.id, "employee_code": emp.employee_code},
        )
    )
    db.commit()
    db.refresh(emp)
    return emp


def run_contract_reminders(db: Session, actor_id: int | None = None) -> dict[str, int]:
    """Scan active employees for contract/probation ending in <=30 or <=7 days."""
    now = utcnow()
    today = now.date()
    employees = db.query(Employee).filter(Employee.status == "active").all()
    h30_sent = 0
    h7_sent = 0

    for emp in employees:
        candidates = [
            d
            for d in (
                _days_until(emp.contract_end_date, today),
                _days_until(emp.probation_end_date, today),
            )
            if d is not None and d >= 0
        ]
        if not candidates:
            continue
        nearest = min(candidates)

        tier: str | None = None
        if nearest <= 7 and emp.reminder_h7_sent_at is None:
            emp.reminder_h7_sent_at = now
            h7_sent += 1
            tier = "H-7"
        elif 7 < nearest <= 30 and emp.reminder_h30_sent_at is None:
            emp.reminder_h30_sent_at = now
            h30_sent += 1
            tier = "H-30"

        if tier:
            db.add(
                AuditLog(
                    actor_id=actor_id,
                    action=AuditAction.CONTRACT_REMINDER_SENT,
                    target_type="employee",
                    target_id=emp.id,
                    details_json={
                        "employee_code": emp.employee_code,
                        "tier": tier,
                        "days_remaining": nearest,
                    },
                )
            )
            try:
                from app.services.notification_service import dispatch_webhook_event

                dispatch_webhook_event(
                    db,
                    "contract_reminder",
                    f"Reminder Kontrak/Probation ({tier})",
                    f"{emp.full_name} ({emp.employee_code}) - masa kontrak/probation berakhir dalam {nearest} hari.",
                    {"employee_id": emp.id, "tier": tier, "days_remaining": nearest},
                )
            except Exception:  # noqa: BLE001
                pass

    db.commit()
    return {"scanned": len(employees), "h30_sent": h30_sent, "h7_sent": h7_sent}
