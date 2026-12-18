"""HR Policy Copilot router (/api/policies)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AuditAction, AuditLog, PolicyDocument, User, UserRole
from app.security import require_roles
from app.services.policy_rag import answer_policy_question, ingest_policy_document

router = APIRouter(prefix="/policies", tags=["policies"])
hr_or_hm_dep = Depends(require_roles(UserRole.HR_ADMIN, UserRole.HIRING_MANAGER))
hr_admin_dep = Depends(require_roles(UserRole.HR_ADMIN))


class PolicyDocumentOut(BaseModel):
    id: int
    title: str
    category: str
    original_filename: str
    file_hash: str
    chunk_count: int
    uploaded_by: int
    created_at: Any

    model_config = {"from_attributes": True}


class PolicyAskRequest(BaseModel):
    question: str = Field(..., min_length=2)


class PolicyCitationOut(BaseModel):
    document_id: int
    document_title: str
    section_label: str
    excerpt: str
    score: float


class PolicyAskResponse(BaseModel):
    answer: str
    citations: list[PolicyCitationOut]
    provider_used: str


@router.get("", response_model=list[PolicyDocumentOut])
def list_policies(
    db: Session = Depends(get_db),
    current_user: User = hr_or_hm_dep,
) -> list[PolicyDocument]:
    return db.query(PolicyDocument).order_by(PolicyDocument.id.desc()).all()


@router.post("/upload", response_model=PolicyDocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_policy(
    file: UploadFile = File(...),
    title: str = Form(...),
    category: str = Form("Peraturan Perusahaan"),
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> PolicyDocument:
    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File dokumen kosong.",
        )

    doc = ingest_policy_document(
        db=db,
        title=title,
        category=category,
        filename=file.filename or "policy.txt",
        content=content,
        user_id=current_user.id,
    )
    db.add(
        AuditLog(
            actor_id=current_user.id,
            action=AuditAction.POLICY_UPLOADED,
            target_type="policy_document",
            target_id=doc.id,
            details_json={"title": doc.title, "category": doc.category, "chunk_count": doc.chunk_count},
        )
    )
    db.commit()
    db.refresh(doc)
    return doc


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_policy(
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: User = hr_admin_dep,
) -> None:
    doc = db.get(PolicyDocument, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Dokumen kebijakan tidak ditemukan.")
    storage_path = Path(doc.storage_path)
    if storage_path.exists():
        storage_path.unlink(missing_ok=True)
    db.delete(doc)
    db.commit()


@router.post("/ask", response_model=PolicyAskResponse)
def ask_policy(
    body: PolicyAskRequest,
    db: Session = Depends(get_db),
    current_user: User = hr_or_hm_dep,
) -> dict[str, Any]:
    return answer_policy_question(db, body.question)
