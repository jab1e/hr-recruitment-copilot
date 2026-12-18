# SPEC_PHASE2.md — Phase 2: Interview Notetaker & Scorecard

**Project Root:** `d:\AI Agent\Antigravity\hr-recruitment-copilot\`  
**Language:** All user-facing UI, AI outputs, transcripts, scorecards, feedback email drafts, and PDFs in **Bahasa Indonesia**.  
**Zero Regressions:** Do NOT overwrite `backend/app/routers/screening.py`. All 14 existing Phase 1 tests MUST continue to pass.

---

## 1. Database & Models (`backend/app/models.py` + `database.py`)

### 1.1 `AuditAction` Additions
- `SCORECARD_FINALIZE = "scorecard_finalize"`
- `AUDIO_PURGE = "audio_purge"`

### 1.2 Extend `Interview` Table (all new columns nullable or with defaults)
- `interviewer_id`: `Mapped[int | None]` (`ForeignKey("users.id")`, nullable)
- `recording_consent`: `Mapped[bool]` (`Boolean`, default `False`, nullable=False)
- `raw_notes`: `Mapped[str | None]` (`Text`, nullable)
- `audio_filename`: `Mapped[str | None]` (`String(255)`, nullable)
- `audio_storage_path`: `Mapped[str | None]` (`String(1024)`, nullable)
- `audio_expires_at`: `Mapped[datetime | None]` (`DateTime(timezone=True)`, nullable)
- `audio_purged_at`: `Mapped[datetime | None]` (`DateTime(timezone=True)`, nullable)

### 1.3 Extend `Scorecard` Table (all new columns nullable or with defaults)
- `overall_score`: `Mapped[float | None]` (`Float`, nullable)
- `recommendation`: `Mapped[str | None]` (`String(50)`, nullable: `"strong_hire" | "hire" | "consider" | "do_not_proceed"`)
- `strengths_json`: `Mapped[list | None]` (`JSON`, nullable)
- `red_flags_json`: `Mapped[list | None]` (`JSON`, nullable)
- `feedback_email_draft`: `Mapped[str | None]` (`Text`, nullable)
- `status`: `Mapped[str]` (`String(50)`, default `"draft"`, nullable=False: `"draft" | "finalized"`)
- `provider_used`: `Mapped[str | None]` (`String(100)`, nullable)
- `finalized_by`: `Mapped[int | None]` (`ForeignKey("users.id")`, nullable)
- `finalized_at`: `Mapped[datetime | None]` (`DateTime(timezone=True)`, nullable)

### 1.4 Idempotent Migration (`database.py`)
Add `_ensure_phase2_columns(engine)` called inside `init_db()` using `sqlalchemy.inspect(engine)` to check existing columns on `interviews` and `scorecards` and run `ALTER TABLE ... ADD COLUMN ...` for any missing columns on existing SQLite/PostgreSQL databases.

---

## 2. Backend Services (`backend/app/services/`)

### 2.1 `stt_provider.py`
- `STTProvider` ABC with `transcribe(file_path: Path, mime_type: str | None) -> str`.
- `MockSTTProvider`: returns realistic Bahasa Indonesia diarized transcript (`Pewawancara: ... / Kandidat: ...`).
- `OpenAICompatibleSTTProvider`: `POST {base_url}/audio/transcriptions` via `httpx`.
- `GeminiSTTProvider`: Gemini `generateContent` with `inline_data` audio transcription.
- `get_stt_provider(db: Session) -> STTProvider` reading `SystemSetting("ai")` / `settings`.

### 2.2 `ai_provider.py` (Extend Existing)
Add Pydantic v2 schemas:
- `ScorecardCriterionAI`: `criterion_id`, `label`, `category` (`"must_have" | "nice_to_have"`), `score` (int 1–5), `evidence_quote` (str), `notes_id` (str).
- `ScorecardAIOutput`: `criteria_scores` (`list[ScorecardCriterionAI]`), `strengths` (`list[str]`), `red_flags` (`list[str]`), `overall_notes` (`str`), `feedback_email_draft` (`str`).
Add `generate_scorecard(self, transcript_or_notes: str, rubric: Rubric, job_title: str, candidate_label: str) -> ScorecardAIOutput` on `AIProvider` (`MockProvider`, `GeminiProvider`, `OpenAICompatibleProvider`) using `parse_json_with_retry` (1x self-healing retry, Bahasa Indonesia output, verbatim transcript quotes).

### 2.3 `interview_service.py`
- `compute_scorecard_score(rubric: Rubric, scores: list[dict]) -> tuple[float, str]`:
  - Deterministic Python weighted score (0.0–100.0) using `rubric.must_haves_json` + `rubric.nice_to_haves_json` weights and 1–5 scores.
  - Deterministic advisory recommendation: `>= 80` → `"strong_hire"`, `>= 65` → `"hire"`, `>= 50` → `"consider"`, `< 50` → `"do_not_proceed"`.
- `save_interview_audio(db: Session, interview: Interview, filename: str, content: bytes) -> Path`:
  - Validates extension (`.mp3`, `.wav`, `.m4a`, `.webm`, `.ogg`) and size (max 50 MB).
  - Saves under `STORAGE_DIR/interviews/<interview_id>/` and sets `audio_expires_at = utcnow() + timedelta(days=retention_days)`.

### 2.4 `retention.py` & `export.py`
- `retention.py`: Extend `run_retention(db, actor_id)` to also purge expired `Interview` audio files (`audio_expires_at <= now` and `audio_purged_at IS NULL`), delete disk file, clear `audio_storage_path`, set `audio_purged_at`, and log `AuditLog(action=AuditAction.AUDIO_PURGE)`.
- `export.py`: Add `export_scorecard_pdf(job: Job, interview: Interview, scorecard: Scorecard, candidate_label: str) -> bytes` using `reportlab` in Bahasa Indonesia.

---

## 3. New Router (`backend/app/routers/interviews.py`) + Schemas (`schemas.py`)
Mount `interviews.router` in `backend/app/main.py` with `prefix=settings.API_PREFIX`.
All endpoints enforce RBAC (`HR Admin` or assigned `Hiring Manager` via `_check_job_access`):
- `GET /api/jobs/{job_id}/interviews`
- `POST /api/candidates/{candidate_id}/interviews`
- `GET /api/interviews/{interview_id}`
- `PATCH /api/interviews/{interview_id}`
- `POST /api/interviews/{interview_id}/audio` (multipart `file` + `recording_consent: bool` form field; **MUST reject 400 if `recording_consent` is False**; saves audio, transcribes via `get_stt_provider(db)`, updates `transcript_text`).
- `POST /api/interviews/{interview_id}/scorecard/generate` (rejects 400 if both `transcript_text` and `raw_notes` are empty; generates draft scorecard).
- `PUT /api/interviews/{interview_id}/scorecard` (human edits draft scorecard & recalculates `overall_score` deterministically; rejects 409 if `status == "finalized"`).
- `POST /api/interviews/{interview_id}/scorecard/finalize` (locks scorecard, sets `finalized_by`/`finalized_at`, writes `AuditLog(action=AuditAction.SCORECARD_FINALIZE)`).
- `GET /api/interviews/{interview_id}/scorecard.pdf` (returns valid `%PDF-`).

---

## 4. Frontend (`frontend/src/`)
- Add Phase 2 TypeScript types in `src/types/index.ts`.
- Create `src/pages/InterviewWorkspacePage.tsx` at route `/jobs/:id/interviews` (Bahasa Indonesia):
  - Session list + **"+ Sesi Interview Baru"** modal (select candidate).
  - Audio upload with mandatory **Consent Checkbox** (upload button disabled until checked).
  - Editable **Transkrip & Catatan Mentah** panel.
  - **"Generate Scorecard dengan AI"** button.
  - Editable **Scorecard** panel (score badge, recommendation, strengths, red flags, per-rubric 1–5 scores + verbatim quote blocks, editable **Draft Email Feedback Kandidat** + "Salin Draft Email" button).
  - **"Simpan Draft"**, **"Finalisasi Scorecard"**, and **"Unduh Scorecard (.pdf)"**.
- Add navigation links to `/jobs/:id/interviews` in `App.tsx`, `JobsDashboardPage.tsx`, `ScreeningWorkspacePage.tsx`, and `CandidateDrawer.tsx`.
