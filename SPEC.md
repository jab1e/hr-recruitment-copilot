# SPEC.md — Internal AI Recruitment Copilot (Phase 1 MVP)

**Project Root:** `d:\AI Agent\Antigravity\hr-recruitment-copilot\`  
**Design Reference:** `d:\AI Agent\Antigravity\docs\superpowers\specs\2026-12-18-hr-recruitment-copilot-design.md`  
**Language:** All user-facing UI, AI outputs, and exports in **Bahasa Indonesia** (supports mixed ID/EN CV inputs).

---

## 1. Directory Layout

```text
hr-recruitment-copilot/
├── SPEC.md
├── README.md
├── .env.example
├── docker-compose.yml
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── security.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   ├── routers/
│   │   │   ├── __init__.py
│   │   │   ├── auth.py
│   │   │   ├── jobs.py
│   │   │   ├── screening.py
│   │   │   └── settings.py
│   │   └── services/
│   │       ├── __init__.py
│   │       ├── ai_provider.py
│   │       ├── ingestion.py
│   │       ├── parser.py
│   │       ├── privacy.py
│   │       ├── scoring.py
│   │       ├── worker.py
│   │       ├── export.py
│   │       └── retention.py
│   └── tests/
│       ├── __init__.py
│       ├── conftest.py
│       ├── test_auth_rbac.py
│       ├── test_privacy_blind.py
│       ├── test_scoring_ingestion.py
│       └── test_exports_retention.py
└── frontend/
    ├── Dockerfile
    ├── nginx.conf
    ├── package.json
    ├── tsconfig.json
    ├── vite.config.ts
    ├── index.html
    └── src/
        ├── main.tsx
        ├── App.tsx
        ├── index.css
        ├── api/
        │   └── client.ts
        ├── types/
        │   └── index.ts
        ├── hooks/
        │   └── useAuth.tsx
        ├── components/
        │   ├── Layout.tsx
        │   ├── CandidateDrawer.tsx
        │   └── UploadZone.tsx
        └── pages/
            ├── LoginPage.tsx
            ├── JobsDashboardPage.tsx
            ├── RubricBuilderPage.tsx
            ├── ScreeningWorkspacePage.tsx
            └── SettingsPage.tsx
```

---

## 2. Backend Contract (`backend/app/`)

### 2.1 `config.py`
Use `pydantic_settings.BaseSettings` (or `os.getenv` + Pydantic `BaseModel`) with:
- `DATABASE_URL`: default `"sqlite:///./data/hr_copilot.db"`
- `STORAGE_DIR`: default `"./data/cv_files"`
- `APP_SECRET_KEY`: default `"dev-secret-change-in-production"`
- `AI_PROVIDER`: `"mock" | "gemini" | "openai_compatible"` (default `"mock"` so first boot works without API keys)
- `AI_BASE_URL`: default `""`
- `AI_API_KEY`: default `""`
- `AI_MODEL`: default `"gemini-2.5-flash"`
- `MAX_CONCURRENCY_CLOUD`: `3`
- `MAX_CONCURRENCY_LOCAL`: `1`
- `DEFAULT_RETENTION_DAYS`: `90`

### 2.2 `security.py`
- **Password hashing**: `hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)` + `hmac.compare_digest` (no `passlib`/`bcrypt` native wheel issues on Python 3.13).
- **JWT**: `PyJWT` (`HS256`, 24h expiry).
- **PII Encryption**: `cryptography.fernet.Fernet` using `base64.urlsafe_b64encode(hashlib.sha256(APP_SECRET_KEY.encode()).digest())`.

### 2.3 `models.py` (SQLAlchemy 2.0)
- `users`: `id`, `email` (unique), `password_hash`, `name`, `role` (`hr_admin` | `hiring_manager`), `is_active`, `created_at`
- `jobs`: `id`, `title`, `department`, `level`, `jd_markdown`, `status` (`draft` | `open` | `closed`), `blind_screening_default` (bool, default True), `created_by` (FK `users.id`), `assigned_hm_id` (FK `users.id`, nullable), `created_at`
- `rubrics`: `id`, `job_id` (FK `jobs.id`), `version` (int), `must_haves_json` (JSON list of `{id, label, description, weight}`), `nice_to_haves_json` (JSON list of `{id, label, description, weight}`), `interview_questions_json` (JSON list of `{question, competency, star_hint}`), `status` (`draft` | `approved_by_hm` | `locked`), `created_at`
- `candidates`: `id`, `job_id` (FK `jobs.id`), `anon_code` (e.g. `CAND-001`), `pii_vault_encrypted_json` (text), `pii_revealed_to_hm` (bool, default False), `parsed_profile_json` (JSON), `stage` (`new` | `screened` | `shortlisted` | `interview` | `offer` | `rejected` | `on_hold`), `created_at`
- `cv_files`: `id`, `candidate_id` (FK `candidates.id`), `original_filename`, `file_hash` (SHA-256), `storage_path`, `mime_type`, `ocr_text`, `expires_at`, `purged_at` (nullable), `created_at`
- `screenings`: `id`, `candidate_id` (FK `candidates.id`), `rubric_id` (FK `rubrics.id`), `provider_used`, `criteria_scores_json`, `weighted_score` (float 0–100), `match_tier` (`strong_match` | `potential` | `needs_review`), `gap_summary_id` (text), `suggested_questions_json`, `parse_status` (`pending` | `completed` | `parse_error` | `needs_manual_check`), `error_message` (nullable), `created_at`
- `hm_reviews`: `id`, `candidate_id` (FK `candidates.id`), `reviewer_id` (FK `users.id`), `vote` (`yes` | `maybe` | `no`), `comment`, `updated_at`
- `audit_logs`: `id`, `actor_id` (FK `users.id`, nullable), `action` (`reveal_pii` | `stage_change` | `rubric_lock` | `auto_purge` | `ai_settings_update`), `target_type`, `target_id`, `details_json`, `timestamp`
- `system_settings`: `key` (PK), `value_json`, `updated_at`
- `batch_jobs`: `id`, `job_id` (FK `jobs.id`), `status` (`queued` | `processing` | `completed` | `completed_with_errors`), `total_files`, `processed_files`, `failed_files`, `skipped_duplicates`, `created_at`
- `batch_job_items`: `id`, `batch_id` (FK `batch_jobs.id`), `candidate_id` (nullable), `filename`, `status`, `message`
- **Phase 2 & 3 Schema Hooks**:
  - `interviews`: `id`, `job_id` (FK `jobs.id`), `candidate_id` (FK `candidates.id`), `scheduled_at`, `status`, `transcript_text`, `created_at`
  - `scorecards`: `id`, `interview_id` (FK `interviews.id`), `rubric_id` (FK `rubrics.id`), `scores_json`, `overall_notes`, `created_at`

### 2.4 Services (`backend/app/services/`)
- `ingestion.py`: `IngestionAdapter` ABC + `UploadIngestionAdapter`. Supports PDF, DOCX, JPG, PNG, and `.zip`.
  - **Zip-slip protection**: reject any archive member with `..`, absolute path, or symlink.
  - Size limits: 10 MB per file, 100 MB per ZIP.
  - SHA-256 deduplication per `job_id` (skip duplicates, increment `skipped_duplicates`).
  - Non-CV / unreadable files flagged `needs_manual_check`.
- `parser.py`: `PyMuPDF` (`fitz`) for PDF, `python-docx` for DOCX. If extracted PDF text `< 150` chars, route to Vision LLM (if `gemini`) or optional local OCR (`rapidocr_onnxruntime` if installed), else mark `needs_manual_check`.
- `privacy.py`: Regex + heuristic PII extractor (`name`, `email`, `phone`, `address`, `age_or_dob`, `gender`) → encrypted `pii_vault` + `redacted_text`. API serializer **MUST** omit all PII when Blind Mode is active (`blind=true`) or when user is `hiring_manager` and `pii_revealed_to_hm == False`.
- `ai_provider.py`: `AIProvider` ABC with `MockProvider`, `GeminiProvider` (REST via `httpx`), `OpenAICompatibleProvider` (REST via `httpx` for OpenAI/Ollama/`llama-server`). Strict `Pydantic v2` validation + **1x self-healing retry** on invalid JSON before returning `parse_error`.
- `scoring.py`: Deterministic Python weighted score calculation (0–100) from rubric weights (`must_haves` + `nice_to_haves`). Never trust LLM arithmetic. Every criterion requires `evidence_quote` (or `"Tidak ditemukan di CV"`). Tier mapping: `>= 75` → `strong_match`, `50–74.9` → `potential`, `< 50` → `needs_review` (never `auto_reject`).
- `worker.py`: Asyncio DB-backed background worker started in FastAPI lifespan, `asyncio.Semaphore(3)` for cloud / `Semaphore(1)` for local/mock, broadcasting progress to `GET /api/batches/{batch_id}/events` via SSE.
- `export.py`: `.xlsx` shortlist export (`openpyxl`) + `.pdf` Interview Guide (`reportlab`) in Bahasa Indonesia, respecting Blind Mode.
- `retention.py`: Daily background check + manual trigger purging `cv_files` where `expires_at <= now` and `purged_at is None`, deleting disk file, clearing `ocr_text`, setting `purged_at`, and writing `audit_logs(action="auto_purge")`.

### 2.5 API Routers (`backend/app/routers/`)
- `auth.py`: `POST /api/auth/login`, `GET /api/auth/me`, `GET/POST/PATCH /api/users` (HR Admin only). Seed on empty DB: `hr@kantor.local` / `hradmin123` (`hr_admin`) and `hm@kantor.local` / `hm123456` (`hiring_manager`).
- `jobs.py`: `GET/POST /api/jobs`, `GET/PATCH /api/jobs/{id}`, `POST /api/jobs/{id}/rubric/generate`, `PUT /api/jobs/{id}/rubric`, `POST /api/jobs/{id}/rubric/approve` (HM/HR), `POST /api/jobs/{id}/rubric/lock` (HR only).
- `screening.py`: `POST /api/jobs/{id}/upload` (HR only), `GET /api/batches/{batch_id}`, `GET /api/batches/{batch_id}/events` (SSE), `GET /api/jobs/{id}/candidates` (`?blind=true|false&tier=...&stage=...`), `GET /api/candidates/{id}`, `POST /api/candidates/{id}/reveal-pii` (HR only + audit log), `PATCH /api/candidates/{id}/stage` (HR only + audit log), `POST /api/candidates/{id}/review` (HM/HR), `POST /api/candidates/{id}/retry` (HR only), `GET /api/jobs/{id}/export/xlsx`, `GET /api/candidates/{id}/interview-guide.pdf`.
- `settings.py`: `GET/PUT /api/settings/ai`, `POST /api/settings/ai/test`, `GET/PUT /api/settings/retention`, `POST /api/settings/retention/run`, `GET /api/audit-logs` (all HR Admin only).

---

## 3. Frontend Contract (`frontend/`)
- React + Vite + TypeScript + Tailwind CSS + `lucide-react` + `react-router-dom`.
- `vite.config.ts`: proxy `/api` to `http://127.0.0.1:8000`.
- 5 Views in Bahasa Indonesia:
  1. `LoginPage`: Login form + quick hint for demo accounts in dev.
  2. `JobsDashboardPage` (`/`): List of jobs, pipeline counts, create job modal (HR only).
  3. `RubricBuilderPage` (`/jobs/:id/rubric`): Brief input + AI Generate, JD markdown editor, Must-Have & Nice-to-Have weighted table, STAR questions, Approve (HM) & Lock (HR).
  4. `ScreeningWorkspacePage` (`/jobs/:id/screening`): Drag-and-drop bulk upload + live SSE progress bar, tier/stage filters, **Blind Screening** toggle, candidate table, **CandidateDrawer** (evidence quotes, clarification questions, HM vote/comment, HR stage/PII reveal), `.xlsx` & `.pdf` export buttons.
  5. `SettingsPage` (`/settings`, HR only): AI Provider switcher (`Mock` / `Gemini` / `OpenAI-Compatible`), Test Connection, retention days config + manual purge button, user management, audit logs.
