"""PII extraction, redaction, encrypted vault, and strict Blind Mode serialization."""

from __future__ import annotations

import json
import re
from typing import Any

from app.models import Candidate, HMReview, Screening, User, UserRole
from app.schemas import (
    CandidateDetailOut,
    CandidateOut,
    CandidatePIIOut,
    HMReviewOut,
    ScreeningOut,
)
from app.security import decrypt_pii, encrypt_pii

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?:\+?62|0)[\s\-]?(?:8\d{1,3}|2\d{1,2})[\s\-]?\d{3,4}[\s\-]?\d{3,5}\b")
_DOB_RE = re.compile(
    r"(?:tanggal\s+lahir|tgl\.?\s*lahir|dob|birth\s*date)\s*[:\-]?\s*([0-9]{1,2}[\s/\-][A-Za-z0-9]+[\s/\-][0-9]{2,4})",
    flags=re.IGNORECASE,
)
_AGE_RE = re.compile(r"(?:usia|umur|age)\s*[:\-]?\s*(\d{2})\s*(?:tahun|thn|years)?", flags=re.IGNORECASE)
_GENDER_RE = re.compile(
    r"(?:jenis\s+kelamin|gender|sex)\s*[:\-]?\s*(laki-laki|perempuan|pria|wanita|male|female)",
    flags=re.IGNORECASE,
)
_ADDRESS_RE = re.compile(
    r"(?:alamat|address|domisili)\s*[:\-]\s*(.+)",
    flags=re.IGNORECASE,
)


def extract_and_redact_pii(raw_text: str) -> tuple[dict[str, str | None], str]:
    """Extract common PII fields and return (pii_dict, redacted_text)."""
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    email_m = _EMAIL_RE.search(raw_text)
    phone_m = _PHONE_RE.search(raw_text)
    dob_m = _DOB_RE.search(raw_text)
    age_m = _AGE_RE.search(raw_text)
    gender_m = _GENDER_RE.search(raw_text)
    addr_m = _ADDRESS_RE.search(raw_text)

    # Heuristic: first non-empty line without @ or digits that looks like a name
    name_val: str | None = None
    for ln in lines[:4]:
        if "@" not in ln and not re.search(r"\d{4,}", ln) and 2 <= len(ln.split()) <= 5 and len(ln) <= 60:
            cleaned_ln = re.sub(r"^(?:curriculum\s+vitae|resume|cv)\s*[:\-]?\s*", "", ln, flags=re.IGNORECASE).strip()
            if cleaned_ln and not any(k in cleaned_ln.lower() for k in ["alamat", "no ", "profil"]):
                name_val = cleaned_ln
                break

    pii: dict[str, str | None] = {
        "name": name_val,
        "email": email_m.group(0) if email_m else None,
        "phone": phone_m.group(0) if phone_m else None,
        "address": addr_m.group(1).strip()[:160] if addr_m else None,
        "age_or_dob": (dob_m.group(1) if dob_m else (f"{age_m.group(1)} tahun" if age_m else None)),
        "gender": gender_m.group(1) if gender_m else None,
    }

    redacted = raw_text
    if name_val:
        redacted = redacted.replace(name_val, "[NAMA]")
    redacted = _EMAIL_RE.sub("[EMAIL]", redacted)
    redacted = _PHONE_RE.sub("[TELEPON]", redacted)
    redacted = _DOB_RE.sub("[TANGGAL_LAHIR]", redacted)
    redacted = _AGE_RE.sub("[USIA]", redacted)
    redacted = _GENDER_RE.sub("[GENDER]", redacted)
    redacted = _ADDRESS_RE.sub("Alamat: [ALAMAT]", redacted)
    return pii, redacted


def encrypt_pii_dict(pii: dict[str, Any]) -> str:
    return encrypt_pii(json.dumps(pii, ensure_ascii=False))


def decrypt_pii_dict(ciphertext: str | None) -> dict[str, Any] | None:
    if not ciphertext:
        return None
    try:
        return json.loads(decrypt_pii(ciphertext))
    except Exception:  # noqa: BLE001
        return None


def should_hide_pii(candidate: Candidate, user: User, blind_requested: bool) -> bool:
    """Enforce zero PII leakage for Blind Screening and Hiring Manager RBAC."""
    if blind_requested:
        return True
    if user.role == UserRole.HIRING_MANAGER and not candidate.pii_revealed_to_hm:
        return True
    return False


def _vote_summary(reviews: list[HMReview]) -> dict[str, int]:
    counts = {"yes": 0, "maybe": 0, "no": 0}
    for rev in reviews:
        if rev.vote in counts:
            counts[rev.vote] += 1
    return counts


def serialize_candidate(
    candidate: Candidate,
    user: User,
    blind_requested: bool,
    latest_screening: Screening | None,
    reviews: list[HMReview],
    include_detail: bool = False,
) -> CandidateOut | CandidateDetailOut:
    hide_pii = should_hide_pii(candidate, user, blind_requested)
    pii_out: CandidatePIIOut | None = None
    if not hide_pii:
        raw_pii = decrypt_pii_dict(candidate.pii_vault_encrypted_json)
        if raw_pii:
            pii_out = CandidatePIIOut(**{k: raw_pii.get(k) for k in CandidatePIIOut.model_fields})

    base_kwargs: dict[str, Any] = {
        "id": candidate.id,
        "job_id": candidate.job_id,
        "anon_code": candidate.anon_code,
        "stage": candidate.stage,
        "pii_revealed_to_hm": candidate.pii_revealed_to_hm,
        "blind_active": hide_pii,
        "pii": pii_out,
        "weighted_score": latest_screening.weighted_score if latest_screening else None,
        "match_tier": latest_screening.match_tier if latest_screening else None,
        "parse_status": latest_screening.parse_status if latest_screening else None,
        "gap_summary_id": latest_screening.gap_summary_id if latest_screening else None,
        "hm_vote_summary": _vote_summary(reviews),
        "created_at": candidate.created_at,
    }
    if not include_detail:
        return CandidateOut(**base_kwargs)

    review_outs = [
        HMReviewOut(
            id=r.id,
            candidate_id=r.candidate_id,
            reviewer_id=r.reviewer_id,
            reviewer_name=r.reviewer.name if r.reviewer else None,
            vote=r.vote,
            comment=r.comment,
            updated_at=r.updated_at,
        )
        for r in reviews
    ]
    return CandidateDetailOut(
        **base_kwargs,
        parsed_profile_json=candidate.parsed_profile_json,
        screening=ScreeningOut.model_validate(latest_screening) if latest_screening else None,
        reviews=review_outs,
    )
