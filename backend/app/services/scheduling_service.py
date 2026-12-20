"""Layanan penjadwalan interview, undangan, dan follow-up kandidat (Phase 3).

Seluruh teks yang dikirim ke kandidat maupun HR ditulis dalam Bahasa Indonesia.
Provider notifikasi bawaan adalah mock (dry-run) yang tetap mencatat setiap pesan
ke tabel ``followup_message_logs``.
"""

from __future__ import annotations

import json
import os
import smtplib
from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import (
    AuditAction,
    AuditLog,
    AvailabilitySlot,
    Candidate,
    CandidateStage,
    FollowupMessageLog,
    Interview,
    Job,
    ScheduleInvite,
    utcnow,
)
from app.security import decrypt_pii

# Kata kunci sensitif yang auto-eskalasi ke HR (Bahasa Indonesia & Inggris).
SENSITIVE_KEYWORDS: tuple[str, ...] = (
    "gaji",
    "salary",
    "tunjangan",
    "benefit",
    "bpjs",
    "thr",
    "kompensasi",
    "negosiasi",
    "kontrak",
    "pkwt",
    "pkwtt",
    "offering",
    "bonus",
)

ESCALATION_REASON_FOLLOWUP = "Kandidat belum mengonfirmasi jadwal setelah 2x follow-up."
BOOKED_STATUSES = frozenset({"booked", "rescheduled"})
STAGE_BEFORE_INTERVIEW = frozenset(
    {CandidateStage.NEW, CandidateStage.SCREENED, CandidateStage.SHORTLISTED}
)

_MONTHS_ID = (
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
)
_WIB = timezone(timedelta(hours=7))


def _notification_settings(db: Session | None) -> dict:
    if db is None:
        return {}
    try:
        from app.models import SystemSetting

        row = db.get(SystemSetting, "notifications")
        return dict((row.value_json if row and row.value_json else {}) or {})
    except Exception:  # noqa: BLE001
        return {}


def _booking_base_url(db: Session | None = None) -> str:
    saved = _notification_settings(db)
    configured = str(saved.get("public_booking_base_url") or "").strip()
    if configured:
        return configured.rstrip("/")
    return os.getenv(
        "PUBLIC_BOOKING_BASE_URL", "http://127.0.0.1:5173/booking"
    ).rstrip("/")


def booking_url(invite: ScheduleInvite, db: Session | None = None) -> str:
    """Tautan booking publik untuk satu undangan."""
    return f"{_booking_base_url(db)}/{invite.token}"


def as_utc(value: datetime | None) -> datetime | None:
    """Normalisasi datetime SQLite yang naif menjadi UTC sadar-zona."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _format_id_datetime(value: datetime) -> str:
    moment = as_utc(value) or value
    local = moment.astimezone(_WIB)
    return (
        f"{local.day} {_MONTHS_ID[local.month - 1]} {local.year} "
        f"pukul {local.hour:02d}:{local.minute:02d} WIB (UTC+7)"
    )


def _candidate_label(candidate: Candidate | None) -> str:
    if candidate is None:
        return "Kandidat"
    return str(candidate.anon_code or f"Kandidat {candidate.id}")


def _outbound_channel(invite: ScheduleInvite, channel: str | None) -> str:
    chosen = channel or invite.channel or "email"
    return "email" if chosen == "both" else str(chosen)


def resolve_invite_recipient(db: Session, invite: ScheduleInvite) -> str | None:
    """Ambil alamat tujuan dari brankas PII bila tersedia (untuk SMTP)."""
    candidate = db.get(Candidate, invite.candidate_id)
    if candidate is None or not candidate.pii_vault_encrypted_json:
        return None
    try:
        payload = json.loads(decrypt_pii(candidate.pii_vault_encrypted_json))
    except Exception:  # noqa: BLE001 - brankas mungkin berisi data non-JSON.
        return None
    if not isinstance(payload, dict):
        return None
    email = payload.get("email")
    phone = payload.get("phone")
    if isinstance(email, str) and email.strip():
        return email.strip()
    if isinstance(phone, str) and phone.strip():
        return phone.strip()
    return None


def detect_sensitive_topic(text: str) -> str | None:
    """Kembalikan kata kunci sensitif pertama yang ditemukan (abaikan huruf)."""
    if not text:
        return None
    lowered = text.lower()
    for keyword in SENSITIVE_KEYWORDS:
        if keyword in lowered:
            return keyword
    return None


class NotificationProvider(ABC):
    """Antarmuka pengirim notifikasi yang selalu meninggalkan jejak log."""

    provider_name = "abstract"
    delivery_status = "sent_mock"

    @abstractmethod
    def send(
        self,
        db: Session,
        invite: ScheduleInvite,
        *,
        message_type: str,
        content_text: str,
        channel: str | None = None,
        recipient: str | None = None,
    ) -> FollowupMessageLog:
        """Kirim pesan dan simpan baris log keluaran."""


class MockNotificationProvider(NotificationProvider):
    """Dry-run: tidak mengirim apa pun, tetapi mencatat pesan sebagai terkirim."""

    provider_name = "mock"
    delivery_status = "sent_mock"

    def send(
        self,
        db: Session,
        invite: ScheduleInvite,
        *,
        message_type: str,
        content_text: str,
        channel: str | None = None,
        recipient: str | None = None,
    ) -> FollowupMessageLog:
        log = FollowupMessageLog(
            invite_id=invite.id,
            direction="outbound",
            channel=_outbound_channel(invite, channel),
            message_type=message_type,
            content_text=content_text,
            delivery_status=self.delivery_status,
        )
        db.add(log)
        db.flush()
        return log


class SMTPNotificationProvider(NotificationProvider):
    """Pengirim email opsional; aktif bila variabel SMTP_HOST & SMTP_FROM diisi."""

    provider_name = "smtp"
    delivery_status = "sent_smtp"

    def __init__(
        self,
        host: str,
        port: int = 587,
        username: str | None = None,
        password: str | None = None,
        from_address: str = "hr-copilot@localhost",
        use_tls: bool = True,
    ) -> None:
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.from_address = from_address
        self.use_tls = use_tls

    def send(
        self,
        db: Session,
        invite: ScheduleInvite,
        *,
        message_type: str,
        content_text: str,
        channel: str | None = None,
        recipient: str | None = None,
    ) -> FollowupMessageLog:
        log = FollowupMessageLog(
            invite_id=invite.id,
            direction="outbound",
            channel=_outbound_channel(invite, channel),
            message_type=message_type,
            content_text=content_text,
            delivery_status=self.delivery_status,
        )
        db.add(log)
        db.flush()

        destination = recipient or resolve_invite_recipient(db, invite)
        job = db.get(Job, invite.job_id)
        subject = f"Undangan Interview - {job.title if job else 'Lowongan'}"

        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = self.from_address
        message["To"] = destination or "undisclosed-recipients@localhost"
        message.set_content(content_text)

        try:
            if not destination:
                raise ValueError("Alamat penerima tidak tersedia")
            with smtplib.SMTP(self.host, self.port, timeout=10) as client:
                if self.use_tls:
                    client.starttls()
                if self.username and self.password:
                    client.login(self.username, self.password)
                client.send_message(message)
        except Exception as exc:  # noqa: BLE001 - kegagalan jaringan tidak boleh memblokir workflow.
            log.delivery_status = "failed"
            log.content_text = f"{content_text}\n\n[Gagal dikirim: {exc}]"

        return log


def get_notification_provider(db: Session | None = None) -> NotificationProvider:
    """Pilih SMTP bila dikonfigurasi, jika tidak gunakan provider mock."""
    saved = _notification_settings(db)
    host = str(saved.get("smtp_host") or os.getenv("SMTP_HOST", "")).strip()
    from_address = str(saved.get("smtp_from") or os.getenv("SMTP_FROM", "")).strip()
    if not host or not from_address:
        return MockNotificationProvider()
    port_raw = saved.get("smtp_port", os.getenv("SMTP_PORT", "587"))
    try:
        port = int(port_raw)
    except (TypeError, ValueError):
        port = 587
    username = str(saved.get("smtp_user") or os.getenv("SMTP_USER", "")).strip() or None
    password = str(saved.get("smtp_password") or os.getenv("SMTP_PASSWORD", "")).strip() or None
    return SMTPNotificationProvider(
        host=host,
        port=port,
        username=username,
        password=password,
        from_address=from_address,
    )


def log_inbound_message(
    db: Session,
    invite: ScheduleInvite,
    content_text: str,
    *,
    channel: str | None = None,
) -> FollowupMessageLog:
    """Simpan pesan balasan kandidat yang diterima sistem."""
    log = FollowupMessageLog(
        invite_id=invite.id,
        direction="inbound",
        channel=_outbound_channel(invite, channel),
        message_type="candidate_reply",
        content_text=content_text,
        delivery_status="received",
    )
    db.add(log)
    db.flush()
    return log


def _audit(
    db: Session,
    action: str,
    invite: ScheduleInvite,
    actor_id: int | None,
    details: dict | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor_id,
        action=action,
        target_type="schedule_invite",
        target_id=invite.id,
        details_json=details or {},
    )
    db.add(entry)
    return entry


def book_or_reschedule_slot(
    db: Session,
    invite: ScheduleInvite,
    slot_id: int,
    *,
    actor_id: int | None = None,
    provider: NotificationProvider | None = None,
) -> ScheduleInvite:
    """Pesan slot baru atau pindahkan pemesanan undangan ke slot lain."""
    slot = db.scalar(
        select(AvailabilitySlot)
        .where(AvailabilitySlot.id == slot_id)
        .with_for_update()
    )
    if slot is None:
        raise ValueError("Slot interview tidak ditemukan")
    if slot.job_id != invite.job_id:
        raise ValueError("Slot tidak tersedia untuk lowongan ini")

    previous_slot_id = invite.booked_slot_id
    was_booked = invite.status in BOOKED_STATUSES or previous_slot_id is not None

    if previous_slot_id != slot.id:
        claimed = db.execute(
            update(AvailabilitySlot)
            .where(AvailabilitySlot.id == slot.id, AvailabilitySlot.is_booked.is_(False))
            .values(is_booked=True)
        )
        if claimed.rowcount != 1:
            raise ValueError("Slot sudah dipesan kandidat lain")

    if previous_slot_id and previous_slot_id != slot.id:
        previous = db.get(AvailabilitySlot, previous_slot_id)
        if previous is not None:
            previous.is_booked = False
            previous.booked_interview_id = None

    interview = db.get(Interview, invite.interview_id) if invite.interview_id else None
    if interview is None:
        interview = Interview(
            job_id=invite.job_id,
            candidate_id=invite.candidate_id,
            interviewer_id=slot.interviewer_id,
            scheduled_at=slot.start_time,
            status="scheduled",
            recording_consent=False,
        )
        db.add(interview)
        db.flush()
    else:
        interview.scheduled_at = slot.start_time
        interview.status = "scheduled"
        interview.interviewer_id = slot.interviewer_id

    slot.is_booked = True
    slot.booked_interview_id = interview.id

    invite.booked_slot_id = slot.id
    invite.interview_id = interview.id
    invite.status = "rescheduled" if was_booked else "booked"
    if was_booked:
        # Jadwal baru berarti pengingat lama tidak relevan lagi.
        invite.reminder_h1_sent_at = None
        invite.reminder_h2h_sent_at = None

    candidate = db.get(Candidate, invite.candidate_id)
    if candidate is not None and candidate.stage in STAGE_BEFORE_INTERVIEW:
        candidate.stage = CandidateStage.INTERVIEW

    _audit(
        db,
        AuditAction.SLOT_BOOKED,
        invite,
        actor_id,
        {
            "slot_id": slot.id,
            "interview_id": interview.id,
            "candidate_id": invite.candidate_id,
            "rescheduled": was_booked,
        },
    )

    job = db.get(Job, invite.job_id)
    title = job.title if job else "Lowongan"
    when = _format_id_datetime(slot.start_time)
    confirmation = (
        f"Jadwal interview Anda untuk posisi {title} telah diubah menjadi {when}. "
        f"Lokasi atau tautan: {slot.location_or_link}. "
        f"Detail dan kalender: {booking_url(invite, db)}."
        if was_booked
        else f"Jadwal interview Anda untuk posisi {title} dikonfirmasi pada {when}. "
        f"Lokasi atau tautan: {slot.location_or_link}. "
        f"Detail dan kalender: {booking_url(invite, db)}."
    )
    (provider or get_notification_provider(db)).send(
        db,
        invite,
        message_type="reschedule" if was_booked else "invitation",
        content_text=confirmation,
    )

    db.commit()
    db.refresh(invite)
    return invite


def send_followup_reminder(
    db: Session,
    invite: ScheduleInvite,
    actor_id: int | None = None,
    *,
    provider: NotificationProvider | None = None,
) -> ScheduleInvite:
    """Kirim follow-up; otomatis eskalasi ke HR setelah dua kali follow-up."""
    invite.followup_count = int(invite.followup_count or 0) + 1
    sender = provider or get_notification_provider(db)

    job = db.get(Job, invite.job_id)
    title = job.title if job else "Lowongan"
    sender.send(
        db,
        invite,
        message_type="followup",
        content_text=(
            f"Halo, kami mengingatkan kembali undangan interview untuk posisi {title}. "
            f"Silakan konfirmasi atau ubah jadwal Anda melalui tautan: {booking_url(invite, db)}."
        ),
    )

    if invite.followup_count >= 2 and invite.status not in BOOKED_STATUSES:
        invite.status = "escalated_to_hr"
        invite.escalation_reason = ESCALATION_REASON_FOLLOWUP
        _audit(db, AuditAction.ESCALATED_TO_HR, invite, actor_id, {"source": "followup"})
        try:
            from app.services.notification_service import dispatch_webhook_event

            dispatch_webhook_event(
                db,
                "escalation",
                "Eskalasi Undangan Interview",
                f"Undangan #{invite.id} dieskalasi ke HR: {ESCALATION_REASON_FOLLOWUP}",
                {"invite_id": invite.id, "job_id": invite.job_id, "source": "followup"},
            )
        except Exception:  # noqa: BLE001
            pass
        candidate = db.get(Candidate, invite.candidate_id)
        sender.send(
            db,
            invite,
            message_type="escalation",
            channel="email",
            content_text=(
                f"Eskalasi ke HR: {ESCALATION_REASON_FOLLOWUP} "
                f"Kandidat: {_candidate_label(candidate)}. "
                f"Undangan: {booking_url(invite, db)}."
            ),
        )

    db.commit()
    db.refresh(invite)
    return invite


def handle_candidate_message(
    db: Session,
    invite: ScheduleInvite,
    message_text: str,
    *,
    provider: NotificationProvider | None = None,
) -> ScheduleInvite:
    """Catat balasan kandidat dan eskalasi bila menyangkut topik sensitif."""
    log_inbound_message(db, invite, message_text)
    keyword = detect_sensitive_topic(message_text)

    if keyword is not None:
        invite.status = "escalated_to_hr"
        invite.escalation_reason = (
            f"Kandidat menanyakan topik sensitif ({keyword}) - perlu penanganan HR."
        )
        _audit(
            db,
            AuditAction.ESCALATED_TO_HR,
            invite,
            None,
            {"source": "candidate_message", "topic": keyword},
        )
        try:
            from app.services.notification_service import dispatch_webhook_event

            dispatch_webhook_event(
                db,
                "escalation",
                "Eskalasi Topik Sensitif",
                f"Undangan #{invite.id} dieskalasi ke HR karena topik '{keyword}'.",
                {"invite_id": invite.id, "job_id": invite.job_id, "topic": keyword},
            )
        except Exception:  # noqa: BLE001
            pass
        (provider or get_notification_provider(db)).send(
            db,
            invite,
            message_type="escalation",
            channel="email",
            content_text=(
                f"Notifikasi eskalasi ke HR: {invite.escalation_reason} "
                f"Undangan: {booking_url(invite, db)}."
            ),
        )

    db.commit()
    db.refresh(invite)
    return invite


def run_due_reminders(
    db: Session,
    *,
    provider: NotificationProvider | None = None,
) -> dict[str, int]:
    """Kirim pengingat H-1 dan H-2 jam sekali per undangan yang sudah booked."""
    sender = provider or get_notification_provider(db)
    now = as_utc(utcnow())
    counts = {
        "h1": 0,
        "h2h": 0,
        "h1_sent": 0,
        "h2h_sent": 0,
        "reminder_h1": 0,
        "reminder_h2h": 0,
        "scanned": 0,
        "total": 0,
    }

    invites = list(
        db.scalars(
            select(ScheduleInvite)
            .where(
                ScheduleInvite.status.in_(sorted(BOOKED_STATUSES)),
                ScheduleInvite.booked_slot_id.is_not(None),
            )
            .order_by(ScheduleInvite.id)
        )
    )

    for invite in invites:
        counts["scanned"] += 1
        slot = db.get(AvailabilitySlot, invite.booked_slot_id)
        if slot is None:
            continue
        start = as_utc(slot.start_time)
        if start is None:
            continue
        remaining = start - now
        if remaining <= timedelta(0):
            continue

        job = db.get(Job, invite.job_id)
        title = job.title if job else "Lowongan"
        when = _format_id_datetime(start)

        if invite.reminder_h1_sent_at is None and remaining <= timedelta(hours=24):
            sender.send(
                db,
                invite,
                message_type="reminder_h1",
                content_text=(
                    f"Pengingat 1 hari: interview Anda untuk posisi {title} "
                    f"akan dilaksanakan pada {when}. "
                    f"Lokasi atau tautan: {slot.location_or_link}. "
                    f"Detail: {booking_url(invite, db)}."
                ),
            )
            invite.reminder_h1_sent_at = now
            counts["h1"] += 1

        if invite.reminder_h2h_sent_at is None and remaining <= timedelta(hours=2):
            sender.send(
                db,
                invite,
                message_type="reminder_h2h",
                content_text=(
                    f"Pengingat 2 jam: interview Anda untuk posisi {title} "
                    f"dimulai pada {when}. "
                    f"Lokasi atau tautan: {slot.location_or_link}. "
                    f"Detail: {booking_url(invite, db)}."
                ),
            )
            invite.reminder_h2h_sent_at = now
            counts["h2h"] += 1

    counts["h1_sent"] = counts["reminder_h1"] = counts["h1"]
    counts["h2h_sent"] = counts["reminder_h2h"] = counts["h2h"]
    counts["total"] = counts["h1"] + counts["h2h"]

    db.commit()
    return counts


def _ics_escape(value: object) -> str:
    return (
        str(value)
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def _ics_fold(line: str) -> list[str]:
    """Lipat baris agar tiap baris fisik tidak melebihi 75 oktet (RFC 5545)."""
    pieces: list[str] = []
    current = ""
    for character in line:
        if len((current + character).encode("utf-8")) > 75:
            pieces.append(current)
            current = " " + character
        else:
            current += character
    pieces.append(current)
    return pieces


def generate_ics_bytes(
    job: Job,
    interview: Interview,
    slot: AvailabilitySlot,
    candidate_label: str,
) -> bytes:
    """Buat kalender ICS RFC 5545 untuk sesi interview yang telah dipesan."""
    start = as_utc(slot.start_time)
    end = as_utc(slot.end_time) or start
    if start is None or end is None:
        raise ValueError("Slot interview tidak memiliki waktu mulai yang valid")
    if end <= start:
        end = start + timedelta(hours=1)

    def stamp(value: datetime) -> str:
        return value.strftime("%Y%m%dT%H%M%SZ")

    title = str(job.title or "Lowongan")
    label = str(candidate_label or "Kandidat")
    location = str(slot.location_or_link or "Google Meet / Kantor")

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//HR Recruitment Copilot//Penjadwalan//ID",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:interview-{interview.id}@hr-recruitment-copilot.local",
        f"DTSTAMP:{stamp(as_utc(utcnow()) or start)}",
        f"DTSTART:{stamp(start)}",
        f"DTEND:{stamp(end)}",
        f"SUMMARY:{_ics_escape(f'Interview {title} - {label}')}",
        (
            "DESCRIPTION:"
            + _ics_escape(
                "Interview rekrutmen untuk posisi "
                + title
                + ". Kandidat: "
                + label
                + ". Lokasi atau tautan: "
                + location
                + ". Mohon hadir tepat waktu."
            )
        ),
        f"LOCATION:{_ics_escape(location)}",
        "STATUS:CONFIRMED",
        "END:VEVENT",
        "END:VCALENDAR",
    ]

    folded: list[str] = []
    for line in lines:
        folded.extend(_ics_fold(line))
    return ("\r\n".join(folded) + "\r\n").encode("utf-8")


__all__ = [
    "ESCALATION_REASON_FOLLOWUP",
    "MockNotificationProvider",
    "NotificationProvider",
    "SMTPNotificationProvider",
    "SENSITIVE_KEYWORDS",
    "book_or_reschedule_slot",
    "booking_url",
    "detect_sensitive_topic",
    "generate_ics_bytes",
    "get_notification_provider",
    "handle_candidate_message",
    "log_inbound_message",
    "resolve_invite_recipient",
    "run_due_reminders",
    "send_followup_reminder",
]
