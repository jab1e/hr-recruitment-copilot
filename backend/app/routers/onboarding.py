"""Onboarding checklist & public document upload portal router."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    AuditAction,
    AuditLog,
    Candidate,
    Job,
    OnboardingCase,
    OnboardingDocument,
    User,
    UserRole,
)
from app.security import decrypt_pii, require_roles
from app.services.onboarding_service import create_onboarding_case, save_onboarding_upload

router = APIRouter(tags=["onboarding"])
hr_admin_dep = Depends(require_roles(UserRole.HR_ADMIN))


class OnboardingDocumentOut(BaseModel):
    id: int
    case_id: int
    doc_type: str
    label: str
    is_required: bool
    status: str
    original_filename: str | None
    auto_check_notes: str | None
    uploaded_at: Any
    purged_at: Any

    model_config = {"from_attributes": True}


class OnboardingCaseOut(BaseModel):
    id: int
    candidate_id: int | None
    job_id: int | None
    employee_name: str
    position_title: str
    start_date: str | None
    portal_token: str
    status: str
    milestones_json: list[dict[str, Any]]
    created_by: int
    created_at: Any
    documents: list[OnboardingDocumentOut] = []

    model_config = {"from_attributes": True}


class OnboardingCreate(BaseModel):
    candidate_id: int | None = None
    job_id: int | None = None
    employee_name: str | None = None
    position_title: str | None = None
    start_date: str | None = None


class DocumentVerifyPatch(BaseModel):
    status: str = Field(..., description="verified | needs_reupload")
    auto_check_notes: str | None = None


class MilestonesPatch(BaseModel):
    milestones_json: list[dict[str, Any]]


@router.get("/onboarding", response_model=list[OnboardingCaseOut])
def list_onboarding_cases(
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> list[OnboardingCase]:
    return db.query(OnboardingCase).order_by(OnboardingCase.id.desc()).all()


@router.post("/onboarding", response_model=OnboardingCaseOut, status_code=status.HTTP_201_CREATED)
def create_onboarding(
    body: OnboardingCreate,
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> OnboardingCase:
    employee_name = body.employee_name
    position_title = body.position_title
    job_id = body.job_id

    if body.candidate_id is not None:
        candidate = db.get(Candidate, body.candidate_id)
        if not candidate:
            raise HTTPException(status_code=404, detail="Kandidat tidak ditemukan.")
        if not employee_name and candidate.pii_vault_encrypted_json:
            try:
                pii = json.loads(decrypt_pii(candidate.pii_vault_encrypted_json))
                employee_name = pii.get("name") or pii.get("full_name") or employee_name
            except Exception:
                pass
        if job_id is None:
            job_id = candidate.job_id

    if job_id is not None and not position_title:
        job = db.get(Job, job_id)
        if job:
            position_title = job.title

    if not employee_name or not employee_name.strip():
        raise HTTPException(status_code=400, detail="Nama karyawan (employee_name) wajib diisi.")
    if not position_title or not position_title.strip():
        raise HTTPException(status_code=400, detail="Jabatan (position_title) wajib diisi.")

    case = create_onboarding_case(
        db,
        employee_name=employee_name,
        position_title=position_title,
        start_date=body.start_date,
        candidate_id=body.candidate_id,
        job_id=job_id,
        created_by=current_user.id,
    )
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action=AuditAction.ONBOARDING_CREATED,
            target_type="onboarding_case",
            target_id=case.id,
            details_json={"employee_name": case.employee_name, "position_title": case.position_title},
        )
    )
    db.commit()
    db.refresh(case)
    return case


@router.get("/onboarding/{case_id}", response_model=OnboardingCaseOut)
def get_onboarding_case(
    case_id: int,
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> OnboardingCase:
    case = db.get(OnboardingCase, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Kasus onboarding tidak ditemukan.")
    return case


@router.patch("/onboarding/{case_id}/documents/{doc_id}", response_model=OnboardingCaseOut)
def verify_onboarding_document(
    case_id: int,
    doc_id: int,
    body: DocumentVerifyPatch,
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> OnboardingCase:
    if body.status not in {"verified", "needs_reupload"}:
        raise HTTPException(status_code=400, detail="Status harus 'verified' atau 'needs_reupload'.")

    case = db.get(OnboardingCase, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Kasus onboarding tidak ditemukan.")
    doc = db.get(OnboardingDocument, doc_id)
    if not doc or doc.case_id != case.id:
        raise HTTPException(status_code=404, detail="Dokumen onboarding tidak ditemukan.")

    doc.status = body.status
    if body.auto_check_notes is not None:
        doc.auto_check_notes = body.auto_check_notes
    if body.status == "verified":
        doc.verified_by = current_user.id

    db.flush()
    required_docs = [d for d in case.documents if d.is_required]
    if required_docs and all(d.status == "verified" for d in required_docs):
        case.status = "completed"
    elif case.status == "completed":
        case.status = "in_review"

    db.add(
        AuditLog(
            actor_id=current_user.id,
            action=AuditAction.ONBOARDING_DOC_VERIFIED,
            target_type="onboarding_document",
            target_id=doc.id,
            details_json={"case_id": case.id, "doc_type": doc.doc_type, "status": doc.status},
        )
    )
    db.commit()
    db.refresh(case)
    return case


@router.patch("/onboarding/{case_id}/milestones", response_model=OnboardingCaseOut)
def update_onboarding_milestones(
    case_id: int,
    body: MilestonesPatch,
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> OnboardingCase:
    case = db.get(OnboardingCase, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Kasus onboarding tidak ditemukan.")
    case.milestones_json = body.milestones_json
    db.commit()
    db.refresh(case)
    return case


@router.get("/public/onboarding/{token}", response_model=OnboardingCaseOut)
def public_get_onboarding(
    token: str,
    db: Session = Depends(get_db),
) -> OnboardingCase:
    case = db.query(OnboardingCase).filter(OnboardingCase.portal_token == token).first()
    if not case:
        raise HTTPException(status_code=404, detail="Portal onboarding tidak ditemukan.")
    return case


@router.post("/public/onboarding/{token}/upload/{doc_type}", response_model=OnboardingDocumentOut)
async def public_upload_onboarding_doc(
    token: str,
    doc_type: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> OnboardingDocument:
    case = db.query(OnboardingCase).filter(OnboardingCase.portal_token == token).first()
    if not case:
        raise HTTPException(status_code=404, detail="Portal onboarding tidak ditemukan.")
    doc = (
        db.query(OnboardingDocument)
        .filter(OnboardingDocument.case_id == case.id, OnboardingDocument.doc_type == doc_type)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Tipe dokumen tidak ditemukan.")
    content = await file.read()
    return save_onboarding_upload(db, case, doc, file.filename or f"{doc_type}.pdf", content)
