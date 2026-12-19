"""HR Letters router (HR Admin only): Offering, PKWT, PKWTT, Paklaring."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AuditAction, AuditLog, Candidate, HRLetter, Job, User, UserRole
from app.security import decrypt_pii, require_roles
from app.services.company_profile import get_company_logo_path, get_company_profile
from app.services.letters_service import (
    VALID_LETTER_TYPES,
    export_letter_docx,
    export_letter_pdf,
    generate_letter_number,
    render_letter_markdown,
)

router = APIRouter(prefix="/letters", tags=["letters"])
hr_admin_dep = Depends(require_roles(UserRole.HR_ADMIN))


class HRLetterCreate(BaseModel):
    letter_type: str = Field(..., description="offering_letter | pkwt | pkwtt | paklaring")
    candidate_id: int | None = None
    job_id: int | None = None
    recipient_name: str | None = None
    position_title: str | None = None
    department: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    salary_idr: int | None = None
    payload_json: dict[str, Any] = Field(default_factory=dict)


class HRLetterOut(BaseModel):
    id: int
    letter_type: str
    letter_number: str
    candidate_id: int | None
    job_id: int | None
    recipient_name: str
    position_title: str
    department: str | None
    start_date: str | None
    end_date: str | None
    salary_idr: int | None
    payload_json: dict[str, Any]
    rendered_markdown: str
    created_by: int
    created_at: Any

    model_config = {"from_attributes": True}


@router.get("", response_model=list[HRLetterOut])
def list_letters(
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> list[HRLetter]:
    return db.query(HRLetter).order_by(HRLetter.id.desc()).all()


@router.post("", response_model=HRLetterOut, status_code=status.HTTP_201_CREATED)
def create_letter(
    body: HRLetterCreate,
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> HRLetter:
    if body.letter_type not in VALID_LETTER_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Tipe surat tidak valid: {body.letter_type}",
        )

    recipient_name = body.recipient_name
    position_title = body.position_title
    department = body.department
    job_id = body.job_id

    if body.candidate_id is not None:
        candidate = db.get(Candidate, body.candidate_id)
        if not candidate:
            raise HTTPException(status_code=404, detail="Kandidat tidak ditemukan.")
        if not recipient_name and candidate.pii_vault_encrypted_json:
            try:
                pii = json.loads(decrypt_pii(candidate.pii_vault_encrypted_json))
                recipient_name = pii.get("name") or pii.get("full_name") or recipient_name
            except Exception:
                pass
        if job_id is None:
            job_id = candidate.job_id

    if job_id is not None:
        job = db.get(Job, job_id)
        if job:
            if not position_title:
                position_title = job.title
            if not department:
                department = job.department

    if not recipient_name or not recipient_name.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nama penerima (recipient_name) wajib diisi.",
        )
    if not position_title or not position_title.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Jabatan (position_title) wajib diisi.",
        )

    seq = db.query(HRLetter).count() + 1
    letter_number = generate_letter_number(body.letter_type, seq)

    payload_data = dict(body.payload_json or {})
    profile = get_company_profile(db)
    payload_data.setdefault("company_name", profile.get("company_name"))
    payload_data.setdefault("hr_signer_name", profile.get("hr_signer_name"))
    payload_data.setdefault("hr_signer_title", profile.get("hr_signer_title"))

    try:
        rendered_md = render_letter_markdown(
            letter_type=body.letter_type,
            letter_number=letter_number,
            recipient_name=recipient_name.strip(),
            position_title=position_title.strip(),
            department=department,
            start_date=body.start_date,
            end_date=body.end_date,
            salary_idr=body.salary_idr,
            payload=payload_data,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    letter = HRLetter(
        letter_type=body.letter_type,
        letter_number=letter_number,
        candidate_id=body.candidate_id,
        job_id=job_id,
        recipient_name=recipient_name.strip(),
        position_title=position_title.strip(),
        department=department,
        start_date=body.start_date,
        end_date=body.end_date,
        salary_idr=body.salary_idr,
        payload_json=payload_data,
        rendered_markdown=rendered_md,
        created_by=current_user.id,
    )
    db.add(letter)
    db.flush()

    db.add(
        AuditLog(
            actor_id=current_user.id,
            action=AuditAction.HR_LETTER_GENERATED,
            target_type="hr_letter",
            target_id=letter.id,
            details_json={
                "letter_type": letter.letter_type,
                "letter_number": letter.letter_number,
                "candidate_id": letter.candidate_id,
            },
        )
    )
    db.commit()
    db.refresh(letter)
    return letter


@router.get("/{letter_id}", response_model=HRLetterOut)
def get_letter(
    letter_id: int,
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> HRLetter:
    letter = db.get(HRLetter, letter_id)
    if not letter:
        raise HTTPException(status_code=404, detail="Surat HR tidak ditemukan.")
    return letter


@router.get("/{letter_id}/docx")
def download_letter_docx(
    letter_id: int,
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> Response:
    letter = db.get(HRLetter, letter_id)
    if not letter:
        raise HTTPException(status_code=404, detail="Surat HR tidak ditemukan.")
    content = export_letter_docx(letter)
    filename = f"surat-{letter.letter_type}-{letter.id}.docx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{letter_id}/pdf")
def download_letter_pdf(
    letter_id: int,
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> Response:
    letter = db.get(HRLetter, letter_id)
    if not letter:
        raise HTTPException(status_code=404, detail="Surat HR tidak ditemukan.")
    content = export_letter_pdf(
        letter,
        company_profile=get_company_profile(db),
        logo_path=get_company_logo_path(db),
    )
    filename = f"surat-{letter.letter_type}-{letter.id}.pdf"
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
