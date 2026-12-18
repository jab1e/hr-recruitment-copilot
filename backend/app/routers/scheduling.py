"""Endpoint penjadwalan interview, undangan, dan follow-up kandidat (Phase 3)."""

from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    AuditAction,
    AuditLog,
    AvailabilitySlot,
    Candidate,
    FollowupMessageLog,
    Interview,
    Job,
    ScheduleInvite,
    User,
    UserRole,
)
from app.routers.jobs import _get_job_or_404
from app.schemas import (
    AvailabilitySlotCreate,
    AvailabilitySlotOut,
    BookSlotIn,
    CandidateMessageIn,
    InviteReplyOut,
    PublicBookingOut,
    ReminderRunOut,
    ScheduleInviteCreate,
    ScheduleInviteOut,
)
from app.security import CurrentUser, require_roles
from app.services.scheduling_service import (
    book_or_reschedule_slot,
    booking_url,
    detect_sensitive_topic,
    generate_ics_bytes,
    get_notification_provider,
    handle_candidate_message,
    run_due_reminders,
    send_followup_reminder,
)

router = APIRouter(tags=["scheduling"])

HR_ADMIN = Depends(require_roles(UserRole.HR_ADMIN))


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _require_scheduling_role(current_user: User) -> None:
    if current_user.role not in {UserRole.HR_ADMIN, UserRole.HIRING_MANAGER}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Anda tidak memiliki akses ke penjadwalan interview",
        )


def _get_slot_or_404(db: Session, slot_id: int) -> AvailabilitySlot:
    slot = db.get(AvailabilitySlot, slot_id)
    if slot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Slot jadwal tidak ditemukan",
        )
    return slot


def _get_invite_or_404(db: Session, invite_id: int) -> ScheduleInvite:
    invite = db.get(ScheduleInvite, invite_id)
    if invite is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Undangan jadwal tidak ditemukan",
        )
    return invite


def _get_invite_by_token_or_404(db: Session, token: str) -> ScheduleInvite:
    invite = db.scalar(select(ScheduleInvite).where(ScheduleInvite.token == token))
    if invite is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tautan undangan tidak valid atau telah kedaluwarsa",
        )
    return invite


def _serialize_slot(db: Session, slot: AvailabilitySlot) -> AvailabilitySlotOut:
    out = AvailabilitySlotOut.model_validate(slot)
    interviewer = db.get(User, slot.interviewer_id)
    out.interviewer_name = interviewer.name if interviewer else None
    return out


def _serialize_invite(db: Session, invite: ScheduleInvite) -> ScheduleInviteOut:
    """Gabungkan undangan dengan anon code kandidat, slot, dan log pesan."""
    result = ScheduleInviteOut.model_validate(invite)
    candidate = db.get(Candidate, invite.candidate_id)
    result.candidate_anon_code = candidate.anon_code if candidate is not None else None

    slot = (
        db.get(AvailabilitySlot, invite.booked_slot_id)
        if invite.booked_slot_id is not None
        else None
    )
    result.booked_slot = _serialize_slot(db, slot) if slot else None
    result.messages = list(
        db.scalars(
            select(FollowupMessageLog)
            .where(FollowupMessageLog.invite_id == invite.id)
            .order_by(FollowupMessageLog.id)
        )
    )
    return result


def _invite_reply_out(
    db: Session,
    invite: ScheduleInvite,
    message_text: str,
) -> InviteReplyOut:
    detected = detect_sensitive_topic(message_text)
    payload = _serialize_invite(db, invite).model_dump()
    payload["detected_topic"] = detected
    payload["escalation_notice"] = (
        f"Pertanyaan seputar {detected} akan ditangani langsung oleh HR."
        if detected
        else None
    )
    return InviteReplyOut(**payload)


def _calendar_response(db: Session, invite: ScheduleInvite) -> Response:
    if invite.booked_slot_id is None or invite.interview_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Jadwal interview belum dikonfirmasi",
        )

    slot = db.get(AvailabilitySlot, invite.booked_slot_id)
    interview = db.get(Interview, invite.interview_id)
    job = db.get(Job, invite.job_id)
    candidate = db.get(Candidate, invite.candidate_id)
    if slot is None or interview is None or job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Data jadwal interview tidak lengkap",
        )

    ics = generate_ics_bytes(
        job=job,
        interview=interview,
        slot=slot,
        candidate_label=candidate.anon_code if candidate else f"Kandidat {invite.candidate_id}",
    )
    return Response(
        content=ics,
        media_type="text/calendar",
        headers={"Content-Disposition": f'attachment; filename="interview-{invite.id}.ics"'},
    )


# ---- Endpoint terautentikasi: HR Admin / Hiring Manager yang ditugaskan ----


@router.get("/jobs/{job_id}/slots", response_model=list[AvailabilitySlotOut])
def list_slots(
    job_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
) -> list[AvailabilitySlotOut]:
    """Daftar slot interview untuk lowongan yang dapat diakses pengguna."""
    _require_scheduling_role(current_user)
    job = _get_job_or_404(db, job_id, current_user)
    slots = list(
        db.scalars(
            select(AvailabilitySlot)
            .where(AvailabilitySlot.job_id == job.id)
            .order_by(AvailabilitySlot.start_time, AvailabilitySlot.id)
        )
    )
    return [_serialize_slot(db, slot) for slot in slots]


@router.post(
    "/jobs/{job_id}/slots",
    response_model=AvailabilitySlotOut,
    status_code=status.HTTP_201_CREATED,
)
def create_slot(
    job_id: int,
    payload: AvailabilitySlotCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
) -> AvailabilitySlotOut:
    """Tambahkan slot jadwal interview baru pada lowongan."""
    _require_scheduling_role(current_user)
    job = _get_job_or_404(db, job_id, current_user)

    start_time = _utc(payload.start_time)
    end_time = _utc(payload.end_time)
    if end_time <= start_time:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Waktu selesai harus setelah waktu mulai",
        )

    interviewer_id = payload.interviewer_id or current_user.id
    interviewer = db.get(User, interviewer_id)
    if interviewer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pewawancara tidak ditemukan",
        )

    slot = AvailabilitySlot(
        job_id=job.id,
        interviewer_id=interviewer.id,
        start_time=start_time,
        end_time=end_time,
        location_or_link=payload.location_or_link,
        is_booked=False,
    )
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return _serialize_slot(db, slot)


@router.delete("/slots/{slot_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_slot(
    slot_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
) -> None:
    """Hapus slot yang belum dipesan."""
    _require_scheduling_role(current_user)
    slot = _get_slot_or_404(db, slot_id)
    _get_job_or_404(db, slot.job_id, current_user)
    if slot.is_booked:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Slot sudah dipesan dan tidak dapat dihapus",
        )
    db.delete(slot)
    db.commit()


@router.get("/jobs/{job_id}/invites", response_model=list[ScheduleInviteOut])
def list_invites(
    job_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
) -> list[ScheduleInviteOut]:
    """Daftar undangan beserta kode anonim, slot, dan log pesan."""
    _require_scheduling_role(current_user)
    job = _get_job_or_404(db, job_id, current_user)
    invites = db.scalars(
        select(ScheduleInvite)
        .where(ScheduleInvite.job_id == job.id)
        .order_by(ScheduleInvite.created_at.desc(), ScheduleInvite.id.desc())
    )
    return [_serialize_invite(db, invite) for invite in invites]


@router.post(
    "/candidates/{candidate_id}/invite",
    response_model=ScheduleInviteOut,
    status_code=status.HTTP_201_CREATED,
)
def create_invite(
    candidate_id: int,
    payload: ScheduleInviteCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, HR_ADMIN],
) -> ScheduleInviteOut:
    """Buat undangan bercapai-token untuk kandidat (HR Admin saja)."""
    candidate = db.get(Candidate, candidate_id)
    if candidate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Kandidat tidak ditemukan",
        )
    job = _get_job_or_404(db, candidate.job_id, current_user)

    token = secrets.token_urlsafe(24)
    while db.scalar(select(ScheduleInvite).where(ScheduleInvite.token == token)):
        token = secrets.token_urlsafe(24)

    invite = ScheduleInvite(
        job_id=job.id,
        candidate_id=candidate.id,
        token=token,
        channel=payload.channel,
        status="sent",
        followup_count=0,
    )
    db.add(invite)
    db.flush()

    db.add(
        AuditLog(
            actor_id=current_user.id,
            action=AuditAction.INVITE_SENT,
            target_type="schedule_invite",
            target_id=invite.id,
            details_json={"candidate_id": candidate.id, "job_id": job.id},
        )
    )
    get_notification_provider(db).send(
        db,
        invite,
        message_type="invitation",
        content_text=(
            f"Anda diundang untuk interview posisi {job.title}. "
            f"Silakan pilih jadwal yang tersedia melalui tautan: {booking_url(invite, db)}."
        ),
    )

    db.commit()
    db.refresh(invite)
    return _serialize_invite(db, invite)


@router.post("/invites/{invite_id}/followup", response_model=ScheduleInviteOut)
def followup_invite(
    invite_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, HR_ADMIN],
) -> ScheduleInviteOut:
    """Kirim follow-up dan lakukan eskalasi otomatis setelah dua kali (HR saja)."""
    invite = _get_invite_or_404(db, invite_id)
    _get_job_or_404(db, invite.job_id, current_user)
    send_followup_reminder(db, invite, actor_id=current_user.id)
    return _serialize_invite(db, invite)


@router.post("/invites/{invite_id}/reply", response_model=InviteReplyOut)
def reply_as_candidate(
    invite_id: int,
    payload: CandidateMessageIn,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, HR_ADMIN],
) -> InviteReplyOut:
    """Simulasikan balasan kandidat untuk menguji deteksi topik sensitif."""
    invite = _get_invite_or_404(db, invite_id)
    _get_job_or_404(db, invite.job_id, current_user)
    handle_candidate_message(db, invite, payload.message)
    return _invite_reply_out(db, invite, payload.message)


@router.post("/scheduling/reminders/run", response_model=ReminderRunOut)
def run_reminders(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, HR_ADMIN],
) -> dict[str, int]:
    """Jalankan pengingat H-1 dan H-2 jam untuk semua undangan yang booked."""
    return run_due_reminders(db)


@router.get("/invites/{invite_id}/calendar.ics")
def invite_calendar(
    invite_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
) -> Response:
    """Unduh kalender .ics untuk undangan yang sudah dikonfirmasi."""
    _require_scheduling_role(current_user)
    invite = _get_invite_or_404(db, invite_id)
    _get_job_or_404(db, invite.job_id, current_user)
    return _calendar_response(db, invite)


# ---- Endpoint publik berbasis token (tanpa login) ----


@router.get("/public/booking/{token}", response_model=PublicBookingOut)
def public_booking(
    token: str,
    db: Annotated[Session, Depends(get_db)],
) -> PublicBookingOut:
    """Tampilkan lowongan dan slot yang tersedia untuk pemegang token."""
    invite = _get_invite_by_token_or_404(db, token)
    job = db.get(Job, invite.job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lowongan tidak ditemukan",
        )
    candidate = db.get(Candidate, invite.candidate_id)
    available_slots = list(
        db.scalars(
            select(AvailabilitySlot)
            .where(
                AvailabilitySlot.job_id == job.id,
                AvailabilitySlot.is_booked.is_(False),
            )
            .order_by(AvailabilitySlot.start_time, AvailabilitySlot.id)
        )
    )
    booked_slot = (
        db.get(AvailabilitySlot, invite.booked_slot_id)
        if invite.booked_slot_id is not None
        else None
    )
    return PublicBookingOut(
        token=invite.token,
        job_title=job.title,
        status=invite.status,
        candidate_anon_code=candidate.anon_code if candidate else None,
        available_slots=[_serialize_slot(db, slot) for slot in available_slots],
        booked_slot=_serialize_slot(db, booked_slot) if booked_slot else None,
        escalation_reason=invite.escalation_reason,
    )


@router.post("/public/booking/{token}/book", response_model=ScheduleInviteOut)
def public_book_slot(
    token: str,
    payload: BookSlotIn,
    db: Annotated[Session, Depends(get_db)],
) -> ScheduleInviteOut:
    """Kandidat mengonfirmasi atau mengubah jadwal sendiri lewat token."""
    invite = _get_invite_by_token_or_404(db, token)
    try:
        book_or_reschedule_slot(db, invite, payload.slot_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return _serialize_invite(db, invite)


@router.post("/public/booking/{token}/message", response_model=InviteReplyOut)
def public_message(
    token: str,
    payload: CandidateMessageIn,
    db: Annotated[Session, Depends(get_db)],
) -> InviteReplyOut:
    """Kandidat mengajukan pertanyaan; topik sensitif otomatis ke HR."""
    invite = _get_invite_by_token_or_404(db, token)
    handle_candidate_message(db, invite, payload.message)
    return _invite_reply_out(db, invite, payload.message)


@router.get("/public/booking/{token}/calendar.ics")
def public_calendar(
    token: str,
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Unduh kalender .ics melalui tautan publik bertoken."""
    invite = _get_invite_by_token_or_404(db, token)
    return _calendar_response(db, invite)
