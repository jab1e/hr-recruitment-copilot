# Threat model: HR Recruitment & Operations Copilot
<!-- threat-model-format: 1 -->

## System
Internal HR web application: FastAPI backend (`backend/app/**`, SQLAlchemy, SQLite by default or PostgreSQL via `docker-compose.yml`) plus a React/Vite SPA (`frontend/src/**`) served by nginx (`frontend/nginx.conf`). It is single-tenant and run by one company's IT/HR team, typically on an office server or VPS (assumed).
Deployment: docker compose publishes the frontend on `${APP_PORT:-3000}:80` and the backend on `127.0.0.1:8000`. The README shows TLS terminated by Caddy (`deploy/Caddyfile`) or nginx in front of port 3000 (assumed in production). nginx proxies `/api/` and `/health` to the backend.
Two unauthenticated, token-addressed portals face candidates and new hires: `/api/public/booking/{token}*` and `/api/public/onboarding/{token}*`. Everything else needs a bearer JWT.
Files that do not ship to production: `scripts/start-dev.ps1`, `scripts/seed_demo.py`, `docs/**`, `.github/**`, and test directories (assumed `backend/tests/**`, `frontend/e2e/**`).

## Principals
- P1 Anonymous internet client: anyone who can reach the proxy. Controls: URL path and query, login form, the `{token}` and `{doc_type}` path values, JSON bodies and uploaded files on `/api/public/**`, `X-Forwarded-For`. Trusted for: nothing.
- P2 Token holder (candidate or new hire): holds one `ScheduleInvite.token` or one `OnboardingCase.portal_token`. Controls: `slot_id`, free-text `message`, uploaded onboarding file bytes and filename. Trusted for: acting on that single invite or case only.
- P3 Hiring Manager (`UserRole.HIRING_MANAGER`): authenticated employee. Controls: all authenticated request fields they may call, review votes and comments, interview notes and audio, leave decisions. Trusted for: reading and acting only on jobs where `Job.assigned_hm_id` is their id and employees where `Employee.manager_id` is their id. Not trusted for: PII unless `Candidate.pii_revealed_to_hm`, admin settings, users.
- P4 HR Admin (`UserRole.HR_ADMIN`): authenticated HR staff. Controls: CV and ZIP uploads, policy documents, survey and attendance files, logo, notification, AI and retention settings, user management. Trusted for: all application data and configuration. Integration destinations they set (webhook URL, SMTP host, AI base URL) are operator-level (assumed).
- P5 Deployment operator: sets `.env`, compose, proxy config. Trusted for: everything in this section's configuration.
- P6 External AI/STT provider or webhook receiver: receives candidate-derived text when `AI_PROVIDER` is not `mock` (assumed off by default). Returned text is untrusted input to scorecards, screening and transcripts.

## Assets
- A1 Candidate PII vault (`Candidate.pii_vault_encrypted_json`: name, email, phone, address, age or DOB, gender) and original CV files under `STORAGE_DIR`. Disclosure breaks UU PDP obligations and Blind Screening fairness.
- A2 Onboarding documents (KTP, NPWP, ijazah, bank account, BPJS) in `STORAGE_DIR/onboarding/<case_id>/`.
- A3 Employee, leave and contract data, HR letters (salary), interview audio, transcripts and scorecards, survey and attendance analytics.
- A4 `APP_SECRET_KEY` (signs HS256 JWTs and, if `PII_ENCRYPTION_KEY` is empty, derives the Fernet key), `PII_ENCRYPTION_KEY`, SMTP password, AI API key, DB credentials, in `.env` and `SystemSetting` rows.
- A5 User accounts and role assignments (`User.role`); audit trail (`AuditLog`) integrity.
- A6 Integrity of hiring decisions: stage, tier, scorecard, blind mode flags, `pii_revealed_to_hm`.
- A7 Availability of the host: disk (`STORAGE_DIR`), CPU, DB.

## Wanted
- W1 Any access to another candidate's or case's data, or any write, by an anonymous or token-holding principal beyond the one invite or case the token names. Where: S3. Why: tokens are the only credential on public routes.
- W2 A Hiring Manager (or any non-admin) reading PII, CVs, other HMs' jobs, employees or admin-only data, or revealing PII while Blind Screening is on. Where: S2, S5, S6. Why: RBAC and blind mode are core product promises.
- W3 Authentication bypass, JWT forgery or replay beyond `exp`, privilege escalation through `/auth/users`, mass login brute force that evades `_enforce_login_rate_limit`. Where: S1.
- W4 Disclosure of the PII vault key or decrypted PII outside the intended serializers, including in logs, exports, error text, backups or the audit CSV. Where: S2, S5, S8, S11.
- W5 Unauthenticated or low-privilege file upload abuse: path traversal or zip-slip, overwriting other files, oversize or decompression exhaustion from `/api/public/onboarding/**`, ZIP upload. Where: S3, S4.
- W6 A non-admin triggering outbound requests (webhook, SMTP, AI base URL) or learning stored secrets. Where: S7.
- W7 Injection into generated PDF, XLSX, ICS, CSV, DOCX, email or webhook payloads from attacker-controlled text. Where: S5, S6, S7.
- W8 Deployment exposure: backend or Postgres reachable from outside, secrets in images, unsafe production defaults. Where: S9, S11.
(All Wanted entries are (assumed); no owner priority list exists in the repository.)

## Not wanted
- N1 Default seeded accounts `hr@kantor.local` and `hm@kantor.local` from `seed_default_users`. Reason: documented dev and first-boot accounts that must be changed. Source: README.md "Akun Default" and "Security Checklist (Produksi)".
- N2 Findings in dev-only tooling (`scripts/start-dev.ps1`, `scripts/seed_demo.py`, Vite dev server). Reason: README scopes them to local Windows development. Source: README.md "Menjalankan Secara Lokal".

## Validation
- V1 A finding names the request (method, path, principal), the handler and dependency chain to the sink (for example `require_roles` then service function), and the data or action gained. Authorization findings must show the missing or wrong check by symbol.
- V2 Public-surface and DoS findings count only if one request from P1 or P2 causes them. Findings that need P4 or P5 are not accepted unless they cross into a lower principal's data.
- V3 Cryptographic or token findings must show the concrete key, claim or algorithm path in `backend/app/security.py`.
- V4 Check with `cd backend; ..\.venv\Scripts\python.exe -m pytest` (CI per README); frontend with `cd frontend; npx tsc --noEmit; npm run build`; E2E with `npm run test:e2e`. Test locations (assumed) `backend/tests/**`.
- V5 Upload findings give the filename, bytes (or ZIP member entries) and the check in `ingestion.py` or `onboarding_service.py` they pass.

## Surfaces
### S1 Authentication, JWT, user admin
- paths: `backend/app/routers/auth.py`, `backend/app/security.py`, `backend/app/config.py`, `backend/app/main.py`
- reached by: P1, P3, P4
- input: `OAuth2PasswordRequestForm` username and password, bearer token, `X-Forwarded-For` header, `UserCreate` and `UserUpdate` bodies.
- invariants:
  - I1 Every non-public route depends on `get_current_user` (`CurrentUser`) or `require_roles(...)`; `/auth/users*` is `require_roles(UserRole.HR_ADMIN)`. Enforced: `backend/app/security.py` `get_current_user`, `require_roles`; `backend/app/routers/auth.py` `list_users`, `create_user`, `update_user`.
  - I2 JWTs are verified with a fixed algorithm list and an `exp` claim, the subject must map to an existing `User` with `is_active`. Enforced: `backend/app/security.py` `decode_access_token`, `create_access_token`, `get_current_user`.
  - I3 Passwords are stored as salted PBKDF2-HMAC-SHA256 and compared in constant time. Enforced: `hash_password`, `verify_password` (`hmac.compare_digest`).
  - I4 Production refuses to start with the default or a short `APP_SECRET_KEY`, and an invalid `PII_ENCRYPTION_KEY` is rejected. Enforced: `backend/app/config.py` `validate_production_security`, called from `lifespan` in `backend/app/main.py`.
  - I5 Login failures are counted per (client IP, email) and blocked after `_LOGIN_MAX_FAILURES`. Enforced: `backend/app/routers/auth.py` `_enforce_login_rate_limit`, `_record_login_failure`.
- sinks: JWT signing, password hashing, `User.role` writes, in-memory `_LOGIN_ATTEMPTS`.

### S2 Authenticated recruiting API (jobs, screening, candidates, interviews, scorecards)
- paths: `backend/app/routers/jobs.py`, `backend/app/routers/screening.py`, `backend/app/routers/interviews.py`, `backend/app/services/privacy.py`, `backend/app/services/worker.py`, `backend/app/services/ai_provider.py`, `backend/app/services/stt_provider.py`, `backend/app/services/interview_service.py`
- reached by: P3, P4 (P6 for provider output)
- input: path ids, `blind` query flag, `HMReviewIn`, `RevealPIIIn`, `StageUpdateIn`, interview notes and transcript, audio upload, AI/STT responses.
- invariants:
  - I6 A Hiring Manager only reaches jobs where `assigned_hm_id` equals their id, and objects reached through them (candidates, interviews, batches, invites). Enforced: `backend/app/routers/jobs.py` `_check_job_access`, `_get_job_or_404`; `backend/app/routers/screening.py` `_get_candidate_or_404`; `backend/app/routers/interviews.py` `_check_job_access`, `_get_interview_or_404`.
  - I7 PII is returned only when `should_hide_pii` is false; every candidate response goes through `serialize_candidate`; a Hiring Manager sees PII only when `pii_revealed_to_hm` is set. Enforced: `backend/app/services/privacy.py` `should_hide_pii`, `serialize_candidate`.
  - I8 Revealing PII, setting `pii_revealed_to_hm`, changing stage and downloading the original CV are HR-admin only and write an `AuditLog`. Enforced: `backend/app/routers/screening.py` `reveal_candidate_pii`, `update_candidate_stage`, `get_candidate_cv` (rejects `blind=true`).
  - I9 Audio upload requires `recording_consent`, an extension allowlist, a 50 MB cap and a server-generated file name. Enforced: `backend/app/services/interview_service.py` `save_interview_audio` (`ALLOWED_AUDIO_EXTENSIONS`, `MAX_AUDIO_SIZE_BYTES`, `uuid4`).
  - I10 Scorecard score and recommendation are recomputed server side and a finalized scorecard is immutable. Enforced: `compute_scorecard_score`; `update_interview_scorecard`, `generate_interview_scorecard` (409 on `finalized`).
- sinks: Fernet decryption of the vault, `open(cv_file.storage_path)`, `Content-Disposition` built from `original_filename`, AI/STT provider calls, SSE stream `batch_events`.

### S3 Public booking and onboarding portals
- paths: `backend/app/routers/scheduling.py`, `backend/app/routers/onboarding.py`, `backend/app/services/scheduling_service.py`, `backend/app/services/onboarding_service.py`
- reached by: P1, P2
- input: `{token}` path value, `{doc_type}` path value, `BookSlotIn.slot_id`, `CandidateMessageIn.message`, multipart onboarding file and filename.
- invariants:
  - I11 Tokens are 24-byte `secrets.token_urlsafe` values and every public handler resolves exactly one row by token before doing anything. Enforced: `backend/app/routers/scheduling.py` `create_invite`, `_get_invite_by_token_or_404`; `backend/app/services/onboarding_service.py` `create_onboarding_case`; `backend/app/routers/onboarding.py` `public_get_onboarding`, `public_upload_onboarding_doc`.
  - I12 Public booking responses expose only job title, `anon_code`, open slots, status and escalation reason, never PII or other candidates. Enforced: `backend/app/routers/scheduling.py` `public_booking` (`PublicBookingOut`), `_calendar_response` (uses `anon_code`).
  - I13 A token can only book slots of its own job and cannot double-book. Enforced: `backend/app/services/scheduling_service.py` `book_or_reschedule_slot` (ValueError mapped to 400).
  - I14 Onboarding uploads need an existing `OnboardingDocument` for that case and `doc_type`; the file passes extension allowlist, 100 B to 10 MB size and magic-byte checks, the stored name uses `Path(filename).name` under `STORAGE_DIR/onboarding/<case.id>/`. Enforced: `onboarding_service.py` `verify_uploaded_document`, `save_onboarding_upload`, `ALLOWED_EXTENSIONS`.
  - I15 Authenticated scheduling and onboarding management is limited to the HR/HM roles and to accessible jobs; invite creation, follow-up, reminders and all `/onboarding*` management are HR-admin only. Enforced: `scheduling.py` `_require_scheduling_role`, `HR_ADMIN`; `onboarding.py` `hr_admin_dep`.
- sinks: filesystem writes under `STORAGE_DIR`, DB writes to `ScheduleInvite`, `AvailabilitySlot`, `FollowupMessageLog`, outbound webhook on `onboarding_upload`, SMTP in `scheduling_service.py` notification providers.

### S4 CV upload and ZIP extraction
- paths: `backend/app/services/ingestion.py`, `backend/app/routers/screening.py` (`upload_cvs`), `backend/app/services/worker.py`
- reached by: P4
- input: multipart file names and bytes, ZIP member names, declared member sizes.
- invariants:
  - I16 Upload is HR-admin only and requires an existing rubric. Enforced: `screening.py` `upload_cvs` (`require_roles(UserRole.HR_ADMIN)`).
  - I17 ZIP members are rejected if directories, symlinks, absolute, containing `:` or `..`; only `SUPPORTED_EXTENSIONS` are accepted and members are never extracted by path. Enforced: `ingestion.py` `_is_safe_zip_member`, `UploadIngestionAdapter.collect`.
  - I18 Size caps: 10 MB per file, 100 MB per archive. Enforced: `MAX_FILE_BYTES`, `MAX_ZIP_BYTES` in `ingestion.py`; nginx `client_max_body_size 110M` in `frontend/nginx.conf`.
  - I19 Stored file name is `<candidate.id>_<sha256[:10]>_<basename>` inside `STORAGE_DIR/<job_id>/`. Enforced: `ingest_uploads`.
- sinks: `dest.write_bytes`, `zf.read`, PDF/DOCX/image parsers in `worker.py`, OCR/AI provider calls.

### S5 Exports and generated documents (PDF, XLSX, DOCX, ICS, CSV)
- paths: `backend/app/services/export.py`, `backend/app/services/letters_service.py`, `backend/app/services/analytics_service.py`, `backend/app/routers/letters.py`, `backend/app/routers/analytics.py`, `backend/app/routers/settings.py` (`export_audit_logs_csv`)
- reached by: P3, P4
- input: candidate, job and company text fields, letter `payload_json`, survey and attendance CSV/XLSX uploads, filter query strings.
- invariants:
  - I20 Shortlist XLSX and interview-guide PDF apply `should_hide_pii` before serializing and pass the resulting `blind` flag to the writer. Enforced: `screening.py` `export_job_xlsx`, `export_candidate_pdf`; `export.py` `export_shortlist_xlsx`, `export_interview_guide_pdf`.
  - I21 Text placed into reportlab `Paragraph` markup is escaped. Enforced: `export.py` `html.escape(...)` usage.
  - I22 Letters, survey, attendance and audit-log endpoints are HR-admin only; the executive overview is scoped to the HM's jobs and hides letters, onboarding and attendance for HMs. Enforced: `letters.py` `hr_admin_dep`; `analytics.py` `hr_admin_dep`, `_build_dashboard_overview` (`is_hm`).
  - I23 Export download file names come from server ids or codes. Enforced: `Content-Disposition` literals in `analytics.py`, `screening.py` (`job.id`, `cand.anon_code`).
- sinks: reportlab, openpyxl, python-docx, CSV writer (formula injection into spreadsheets), XLSX/CSV parsing of uploads, Markdown rendering of letters.

### S6 Policy Copilot (RAG)
- paths: `backend/app/routers/policies.py`, `backend/app/services/policy_rag.py`
- reached by: P3 (ask, list), P4 (upload, delete)
- input: policy file bytes and name (PDF, DOCX, text), `title`, `category`, `PolicyAskRequest.question`.
- invariants:
  - I24 Upload and delete require HR admin; ask and list require HR or HM. Enforced: `policies.py` `hr_admin_dep`, `hr_or_hm_dep`.
  - I25 Stored file name is `<sha256[:12]>_<basename>` inside `STORAGE_DIR/policies/`. Enforced: `policy_rag.py` `ingest_policy_document`.
  - I26 Answers are assembled only from retrieved `PolicyChunk` excerpts by local BM25, with no outbound model call at present. Enforced: `policy_rag.py` `retrieve_policy_chunks`, `answer_policy_question` (`provider_used` is `mock`).
- sinks: `fitz.open` (PyMuPDF) and `docx.Document` parsing of uploaded files, `Path.unlink` in `delete_policy`, a future LLM prompt built from chunk text (indirect prompt injection if added).

### S7 Settings, webhook, SMTP, AI provider, company profile
- paths: `backend/app/routers/settings.py`, `backend/app/services/notification_service.py`, `backend/app/services/company_profile.py`, `backend/app/services/ai_provider.py`
- reached by: P4 (read of company profile and logo by any authenticated user)
- input: `NotificationSettingsUpdate` (`webhook_url`, `smtp_host`, `smtp_user`, `smtp_password`), `AISettingsUpdate` (`base_url`, `api_key`), `TestEmailIn.to_email`, logo file.
- invariants:
  - I27 All `/settings/**` routes except company profile and logo reads require HR admin. Enforced: `settings.py` `_HR_ONLY`, `require_roles(UserRole.HR_ADMIN)`.
  - I28 Stored secrets are never returned: only `smtp_password_configured` and `api_key_configured`; `smtp_password` is excluded from audit details. Enforced: `settings.py` `_notification_settings_payload`, `read_ai_settings`, `update_notification_settings`.
  - I29 Webhook and SMTP failures never propagate and webhook calls have a 5 s timeout, SMTP 10 s. Enforced: `notification_service.py` `dispatch_webhook_event`, `send_test_email`.
  - I30 Logo upload allows PNG/JPG up to 2 MB and writes a fixed name `company_logo.<ext>` in `STORAGE_DIR/branding`. Enforced: `company_profile.py` `save_company_logo`, `get_company_logo_path`.
- sinks: `httpx.post(webhook_url)`, `smtplib.SMTP(host, port)`, AI `base_url` requests, `SystemSetting.value_json` (stores `smtp_password` and `api_key` in the database).

### S8 PII vault, retention and audit
- paths: `backend/app/security.py` (`encrypt_pii`, `decrypt_pii`, `_fernet`), `backend/app/services/privacy.py`, `backend/app/services/retention.py`, `backend/app/models.py`
- reached by: P4, system timer
- input: raw CV text, retention days setting, stored paths in `CVFile`, `OnboardingDocument`, `Interview`.
- invariants:
  - I31 PII is stored only as Fernet ciphertext and decrypted only in `serialize_candidate`, letter, onboarding and invite-recipient helpers. Enforced: `privacy.py` `encrypt_pii_dict`, `decrypt_pii_dict`; `letters.py`, `onboarding.py`, `scheduling_service.py` `resolve_invite_recipient`.
  - I32 Retention deletes expired CVs, audio and onboarding files and records `AuditLog` entries; manual purge is HR admin only. Enforced: `retention.py` `run_retention`, `retention_daily_loop`; `settings.py` `run_retention_now`.
- sinks: key derivation from `APP_SECRET_KEY` when `PII_ENCRYPTION_KEY` is empty, `Path.unlink` on stored paths.

### S9 Proxy, CORS, edge and container configuration
- paths: `frontend/nginx.conf`, `deploy/Caddyfile`, `docker-compose.yml`, `.env.example`, `backend/app/main.py`
- reached by: P1, P5
- input: all HTTP traffic, environment values.
- invariants:
  - I33 The backend host port is bound to `127.0.0.1:8000`, only the nginx frontend is published. Enforced: `docker-compose.yml` `backend.ports`, `frontend.ports`.
  - I34 nginx forwards only `/api/` and `/health` to the backend; everything else is static SPA. Enforced: `frontend/nginx.conf` `location` blocks.
  - I35 The backend adds `X-Content-Type-Options`, `X-Frame-Options: DENY` and `Referrer-Policy` to every response; CORS origins come from `CORS_ORIGINS`, not a wildcard. Enforced: `main.py` `add_security_headers`, `CORSMiddleware`; `config.py` `Settings.CORS_ORIGINS`.
  - I36 Postgres is not published to the host. Enforced: `docker-compose.yml` `postgres` (no `ports`).
- sinks: proxy header handling for `X-Forwarded-For` (consumed by `_client_ip`), TLS and HSTS absence in `nginx.conf`, default `POSTGRES_PASSWORD`.

### S10 Frontend SPA
- paths: `frontend/src/**`
- reached by: P1, P2, P3, P4
- input: server JSON (candidate names, notes, policy excerpts, AI text), route params including `/booking/:token` and `/onboarding-portal/:token`.
- invariants:
  - I37 All API calls go through `apiFetch` / `downloadBlob`, which attach the bearer token from `localStorage` key `hr_copilot_token`. Enforced: `frontend/src/api/client.ts`.
  - I38 Server-supplied text is rendered through React escaping, with no raw HTML sinks (assumed; verify no `dangerouslySetInnerHTML` in `frontend/src/**`).
- sinks: `localStorage` token (stolen by any XSS), rendering of Markdown letters and AI text.

### S11 Operational scripts and backups
- paths: `scripts/**`
- reached by: P5
- input: `DATABASE_URL`, `--output-dir`, `--storage-dir`, env.
- invariants:
  - I39 Backup shells out to `pg_dump` with an argument list (no shell) and archives DB plus `STORAGE_DIR` with relative arcnames. Enforced: `scripts/backup_db.py` `_backup_postgres`, `_build_zip`.
  - I40 Backups hold the DB (including `SystemSetting` secrets), ciphertext PII and original files, so they are an A1 to A4 exposure if stored carelessly. Enforced: operator procedure only (README "Backup & Restore").
- sinks: `subprocess.run`, `shutil.copytree`, `shutil.rmtree`.

## Global invariants
- G1 Authorization is enforced in the router layer by dependencies, never only in the SPA. Enforced: `backend/app/security.py` `require_roles`, `CurrentUser`; each router's `*_dep` constant.
- G2 Every file written under `STORAGE_DIR` uses a server-built name or `Path(...).name` of the client name, never a client-supplied path. Enforced: `ingestion.py`, `onboarding_service.py`, `policy_rag.py`, `interview_service.py`, `company_profile.py`.
- G3 Sensitive actions (PII reveal, CV download, stage change, settings change, purge, scorecard finalize) write `AuditLog`. Enforced: `AuditAction` use in `screening.py`, `settings.py`, `retention.py`, `interviews.py`.
- G4 Secrets (`APP_SECRET_KEY`, `PII_ENCRYPTION_KEY`, SMTP and AI keys, `POSTGRES_PASSWORD`) come from environment or `SystemSetting`, not source. Enforced: `config.py` `Settings`, `.env.example`.