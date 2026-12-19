"""Active Employee Directory & PKWT/Probation reminder router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AuditAction, AuditLog, Employee, OnboardingCase, User, UserRole
from app.schemas import (
    ContractReminderRunOut,
    ConvertOnboardingIn,
    EmployeeCreate,
    EmployeeOut,
    EmployeeUpdate,
)
from app.security import require_roles
from app.services.employee_service import (
    convert_onboarding_to_employee,
    generate_employee_code,
    run_contract_reminders,
    serialize_employee,
)

router = APIRouter(prefix="/employees", tags=["employees"])
hr_admin_dep = Depends(require_roles(UserRole.HR_ADMIN))
hr_or_hm_dep = Depends(require_roles(UserRole.HR_ADMIN, UserRole.HIRING_MANAGER))


@router.get("", response_model=list[EmployeeOut])
def list_employees(
    emp_status: str | None = Query(default=None, alias="status"),
    employment_type: str | None = Query(default=None),
    expiring_within_days: int | None = Query(default=None, ge=0, le=365),
    db: Session = Depends(get_db),
    current_user: User = hr_or_hm_dep,
) -> list[EmployeeOut]:
    query = db.query(Employee)
    if current_user.role == UserRole.HIRING_MANAGER:
        query = query.filter(Employee.manager_id == current_user.id)
    if emp_status:
        query = query.filter(Employee.status == emp_status)
    if employment_type:
        query = query.filter(Employee.employment_type == employment_type)
    rows = query.order_by(Employee.id.desc()).all()
    serialized = [EmployeeOut(**serialize_employee(r)) for r in rows]
    if expiring_within_days is not None:
        filtered: list[EmployeeOut] = []
        for item in serialized:
            days = [
                d
                for d in (item.days_to_contract_end, item.days_to_probation_end)
                if d is not None and 0 <= d <= expiring_within_days
            ]
            if days:
                filtered.append(item)
        return filtered
    return serialized


@router.post("", response_model=EmployeeOut, status_code=status.HTTP_201_CREATED)
def create_employee(
    payload: EmployeeCreate,
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> EmployeeOut:
    emp = Employee(
        employee_code=generate_employee_code(db),
        full_name=payload.full_name.strip(),
        email=payload.email,
        phone=payload.phone,
        position_title=payload.position_title.strip(),
        department=payload.department,
        employment_type=payload.employment_type,
        status=payload.status,
        start_date=payload.start_date,
        probation_end_date=payload.probation_end_date,
        contract_end_date=payload.contract_end_date,
        annual_leave_quota=payload.annual_leave_quota,
        manager_id=payload.manager_id,
        created_by=current_user.id,
    )
    db.add(emp)
    db.flush()
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action=AuditAction.EMPLOYEE_CREATED,
            target_type="employee",
            target_id=emp.id,
            details_json={"employee_code": emp.employee_code, "full_name": emp.full_name},
        )
    )
    db.commit()
    db.refresh(emp)
    return EmployeeOut(**serialize_employee(emp))


@router.patch("/{employee_id}", response_model=EmployeeOut)
def update_employee(
    employee_id: int,
    payload: EmployeeUpdate,
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> EmployeeOut:
    emp = db.get(Employee, employee_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Karyawan tidak ditemukan.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(emp, field, val)
    db.commit()
    db.refresh(emp)
    return EmployeeOut(**serialize_employee(emp))


@router.post(
    "/from-onboarding/{case_id}",
    response_model=EmployeeOut,
    status_code=status.HTTP_201_CREATED,
)
def convert_from_onboarding(
    case_id: int,
    payload: ConvertOnboardingIn,
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> EmployeeOut:
    case = db.get(OnboardingCase, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Kasus onboarding tidak ditemukan.")
    try:
        emp = convert_onboarding_to_employee(
            db,
            case,
            employment_type=payload.employment_type,
            department=payload.department,
            probation_end_date=payload.probation_end_date,
            contract_end_date=payload.contract_end_date,
            manager_id=payload.manager_id,
            annual_leave_quota=payload.annual_leave_quota,
            actor_id=current_user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return EmployeeOut(**serialize_employee(emp))


@router.post("/reminders/run", response_model=ContractReminderRunOut)
def trigger_contract_reminders(
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> ContractReminderRunOut:
    return ContractReminderRunOut(**run_contract_reminders(db, actor_id=current_user.id))
