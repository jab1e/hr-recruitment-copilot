# SPEC_PHASE3.md — Phase 3: Auto-Scheduling & Follow-up Kandidat

**Project Root:** `d:\AI Agent\Antigravity\hr-recruitment-copilot\`  
**Language:** All user-facing UI, notifications, escalation reasons, and `.ics` descriptions in **Bahasa Indonesia**.  
**Zero Regressions:** Do NOT overwrite `backend/app/routers/screening.py` or `backend/app/routers/interviews.py`. All 19 existing Phase 1 + Phase 2 tests MUST continue to pass.

---

## 1. Models (`backend/app/models.py`)

### 1.1 `AuditAction` Additions
- `INVITE_SENT = "invite_sent"`
- `SLOT_BOOKED = "slot_booked"`
- `ESCALATED_TO_HR = "escalated_to_hr"`

### 1.2 New Tables
- `AvailabilitySlot` (`__tablename__ = "availability_slots"`):
  - `id`: `Mapped[int]` PK
  - `job_id`: `Mapped[int]` (`ForeignKey("jobs.id")`, index)
  - `interviewer_id`: `Mapped[int]` (`ForeignKey("users.id")`)
  - `start_time`: `Mapped[datetime]` (`DateTime(timezone=True)`)
  - `end_time`: `Mapped[datetime]` (`DateTime(timezone=True)`)
  - `location_or_link`: `Mapped[str]` (`String(500)`, default `"Google Meet / Kantor"`)
  - `is_booked`: `Mapped[bool]` (`Boolean`, default `False`, nullable=False)
  - `booked_interview_id`: `Mapped[int | None]` (`ForeignKey("interviews.id")`, nullable)
  - `created_at`: `Mapped[datetime]` (`DateTime(timezone=True)`, default `utcnow`)
- `ScheduleInvite` (`__tablename__ = "schedule_invites"`):
  - `id`: `Mapped[int]` PK
  - `job_id`: `Mapped[int]` (`ForeignKey("jobs.id")`, index)
  - `candidate_id`: `Mapped[int]` (`ForeignKey("candidates.id")`, index)
  - `token`: `Mapped[str]` (`String(64)`, unique, index)
  - `channel`: `Mapped[str]` (`String(30)`, default `"email"`) — `"email" | "whatsapp" | "both"`
  - `status`: `Mapped[str]` (`String(50)`, default `"sent"`) — `"sent" | "booked" | "rescheduled" | "escalated_to_hr" | "expired"`
  - `followup_count`: `Mapped[int]` (`Integer`, default `0`, nullable=False)
  - `escalation_reason`: `Mapped[str | None]` (`Text`, nullable)
  - `booked_slot_id`: `Mapped[int | None]` (`ForeignKey("availability_slots.id")`, nullable)
  - `interview_id`: `Mapped[int | None]` (`ForeignKey("interviews.id")`, nullable)
  - `reminder_h1_sent_at`: `Mapped[datetime | None]` (`DateTime(timezone=True)`, nullable)
  - `reminder_h2h_sent_at`: `Mapped[datetime | None]` (`DateTime(timezone=True)`, nullable)
  - `created_at`: `Mapped[datetime]` (`DateTime(timezone=True)`, default `utcnow`)
  - `updated_at`: `Mapped[datetime]` (`DateTime(timezone=True)`, default `utcnow`, onupdate `utcnow`)
- `FollowupMessageLog` (`__tablename__ = "followup_message_logs"`):
  - `id`: `Mapped[int]` PK
  - `invite_id`: `Mapped[int]` (`ForeignKey("schedule_invites.id")`, index)
  - `direction`: `Mapped[str]` (`String(20)`) — `"outbound" | "inbound"`
  - `channel`: `Mapped[str]` (`String(20)`) — `"email" | "whatsapp"`
  - `message_type`: `Mapped[str]` (`String(40)`) — `"invitation" | "reminder_h1" | "reminder_h2h" | "reschedule" | "candidate_reply" | "escalation"`
  - `content_text`: `Mapped[str]` (`Text`)
  - `delivery_status`: `Mapped[str]` (`String(30)`, default `"sent_mock"`) — `"sent_mock" | "sent_smtp" | "received" | "failed"`
  - `created_at`: `Mapped[datetime]` (`DateTime(timezone=True)`, default `utcnow`)

---

## 2. Service (`backend/app/services/scheduling_service.py`)
- `detect_sensitive_topic(text: str) -> str | None`: detects Indonesian/English sensitive keywords (`gaji`, `salary`, `tunjangan`, `benefit`, `bpjs`, `thr`, `kompensasi`, `negosiasi`, `kontrak`, `pkwt`, `pkwtt`, `offering`, `bonus`).
- `NotificationProvider` ABC + `MockNotificationProvider` (default dry-run logging to `followup_message_logs`) + `SMTPNotificationProvider` (optional if SMTP env vars configured).
- `book_or_reschedule_slot(db: Session, invite: ScheduleInvite, slot_id: int) -> ScheduleInvite`:
  - Releases previous `booked_slot_id` (`is_booked=False`, `booked_interview_id=None`) if rescheduling.
  - Marks new slot `is_booked=True`.
  - Creates or updates linked `Interview` (`scheduled_at=slot.start_time`, `status="scheduled"`), links `slot.booked_interview_id` & `invite.interview_id`.
  - Updates `Candidate.stage = CandidateStage.INTERVIEW` if currently `new`, `screened`, or `shortlisted`.
  - Sets `invite.status = "rescheduled"` if previously booked, else `"booked"`.
  - Logs `AuditLog(action=AuditAction.SLOT_BOOKED)` + outbound confirmation message.
- `send_followup_reminder(db: Session, invite: ScheduleInvite, actor_id: int | None = None) -> ScheduleInvite`:
  - Increments `invite.followup_count += 1`.
  - If `invite.followup_count >= 2` and `invite.status not in {"booked", "rescheduled"}`: auto-escalates `invite.status = "escalated_to_hr"`, sets `escalation_reason = "Kandidat belum mengonfirmasi jadwal setelah 2x follow-up."`, logs `AuditLog(action=AuditAction.ESCALATED_TO_HR)` + escalation log.
- `handle_candidate_message(db: Session, invite: ScheduleInvite, message_text: str) -> ScheduleInvite`:
  - Logs inbound `candidate_reply`.
  - If `detect_sensitive_topic(message_text)` returns a keyword: auto-escalates `invite.status = "escalated_to_hr"`, sets `escalation_reason = f"Kandidat menanyakan topik sensitif ({kw}) — perlu penanganan HR."`, logs `AuditLog(action=AuditAction.ESCALATED_TO_HR)`.
- `run_due_reminders(db: Session) -> dict[str, int]`:
  - For booked/rescheduled invites with `booked_slot_id`: sends H-1 (`<= 24h` before `start_time`, `reminder_h1_sent_at is None`) and H-2h (`<= 2h` before `start_time`, `reminder_h2h_sent_at is None`), once each.
- `generate_ics_bytes(job: Job, interview: Interview, slot: AvailabilitySlot, candidate_label: str) -> bytes`:
  - Valid RFC 5545 `text/calendar` (`BEGIN:VCALENDAR` ... `BEGIN:VEVENT` ... `END:VEVENT` ... `END:VCALENDAR`).

---

## 3. Router (`backend/app/routers/scheduling.py`) + Schemas (`schemas.py`)
Mount `scheduling.router` in `backend/app/main.py` with `prefix=settings.API_PREFIX`.
- **Authenticated** (HR Admin or assigned HM via `_check_job_access`):
  - `GET /api/jobs/{job_id}/slots`
  - `POST /api/jobs/{job_id}/slots`
  - `DELETE /api/slots/{slot_id}` (rejects 409 if `is_booked`)
  - `GET /api/jobs/{job_id}/invites` (returns `candidate_anon_code`, `booked_slot`, `messages`)
  - `POST /api/candidates/{candidate_id}/invite` (HR only; creates invite with `secrets.token_urlsafe(24)`, logs `AuditLog(INVITE_SENT)`)
  - `POST /api/invites/{invite_id}/followup` (HR only)
  - `POST /api/invites/{invite_id}/reply` (HR only)
  - `POST /api/scheduling/reminders/run` (HR only)
  - `GET /api/invites/{invite_id}/calendar.ics` (`media_type="text/calendar"`)
- **Public Token-Secured** (NO login required):
  - `GET /api/public/booking/{token}` (returns job title, available unbooked slots, current invite status & booked slot; never leaks internal scores/PII of other candidates)
  - `POST /api/public/booking/{token}/book` (`{"slot_id": int}`)
  - `POST /api/public/booking/{token}/message` (`{"message": str}`)
  - `GET /api/public/booking/{token}/calendar.ics`

---

## 4. Frontend (`frontend/src/`)
- Add Phase 3 types in `src/types/index.ts`.
- Create `src/pages/SchedulingWorkspacePage.tsx` at `/jobs/:id/scheduling`:
  - Panel **Slot Tersedia Interviewer** (add/list/delete slots).
  - Panel **Undangan & Follow-up Kandidat** ("+ Kirim Undangan Jadwal" modal, status badges including red `Eskalasi ke HR` + reason, "Salin Link Booking", "Kirim Follow-up", "Simulasi Balasan Kandidat", "Unduh .ICS", "Jalankan Reminder H-1 / H-2 Jam", expandable message log).
- Create `src/pages/PublicBookingPage.tsx` at public route `/booking/:token` (mounted in `App.tsx` BEFORE the auth gate so candidates can access without login):
  - Displays job title, clickable available slot cards, **"Konfirmasi / Ubah Jadwal"** button, **"Unduh Kalender (.ics)"** button when booked, and **"Ajukan Pertanyaan ke HR"** form showing clear Indonesian escalation notice when salary/benefit is detected.
- Add navigation links to `/jobs/:id/scheduling` in `App.tsx`, `JobsDashboardPage.tsx`, `ScreeningWorkspacePage.tsx`, and `CandidateDrawer.tsx`.
