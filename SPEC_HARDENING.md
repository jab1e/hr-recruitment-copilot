# SPEC_HARDENING.md — Production Hardening & Polish Akhir

**Project Root:** `d:\AI Agent\Antigravity\hr-recruitment-copilot\`  
**Zero Regressions:** All 25 existing Phase 1 + Phase 2 + Phase 3 tests MUST continue to pass.

---

## 1. Timezone WIB & Phase 3 UI Polish
- **UTC ISO-8601 Serialization (`schemas.py` / `routers/scheduling.py`)**:
  - Naive `datetime` loaded from SQLite must be coerced to `timezone.utc` before serialization on `AvailabilitySlotOut.start_time` & `end_time` (so JSON includes `Z` / `+00:00` and browsers render exact local WIB `+07:00` times instead of shifting 7 hours earlier).
- **WIB Message Formatting (`services/scheduling_service.py`)**:
  - Format Bahasa Indonesia timestamps inside invitation/confirmation/reminder message templates in `WIB (UTC+7)` (`timezone(timedelta(hours=7))`).
- **Interviewer Name (`schemas.py` / `routers/scheduling.py` / `SchedulingWorkspacePage.tsx`)**:
  - Add `interviewer_name: str | None = None` to `AvailabilitySlotOut`, populated from `User.name` in `routers/scheduling.py`.
  - Display `slot.interviewer_name || #${slot.interviewer_id}` in `SchedulingWorkspacePage.tsx`.
- **Booking URL Config (`services/scheduling_service.py`)**:
  - `booking_url(invite, db=None)` checks DB `SystemSetting("notifications")["public_booking_base_url"]` before `os.getenv("PUBLIC_BOOKING_BASE_URL")` (default `"http://127.0.0.1:5173/booking"`).

---

## 2. Notification / SMTP & Booking URL Settings
- **Backend (`schemas.py`, `routers/settings.py`, `services/scheduling_service.py`)**:
  - `NotificationSettingsOut`: `smtp_host`, `smtp_port` (`int`), `smtp_user`, `smtp_from`, `smtp_password_configured` (`bool`), `public_booking_base_url`.
  - `NotificationSettingsUpdate`: all fields optional (`smtp_password` optional).
  - `GET /api/settings/notifications` & `PUT /api/settings/notifications` (HR Admin only; logs `AuditLog(action="notification_settings_update")` without raw password).
  - `get_notification_provider(db)` reads DB `SystemSetting("notifications")` with env fallback.
- **Frontend (`types/index.ts`, `SettingsPage.tsx`)**:
  - Add **Pengaturan Notifikasi (SMTP & Link Booking)** card in `SettingsPage.tsx` (HR Admin only).

---

## 3. Production Security Hardening & Zero Deprecation Warnings
- `backend/app/config.py`:
  - Add `APP_ENV: str = "development"`.
  - Upgrade default `APP_SECRET_KEY` to >=32 bytes (`"dev-secret-change-in-production-min-32-chars!"`) to eliminate PyJWT `InsecureKeyLengthWarning`.
  - Add `validate_production_security()` raising `RuntimeError` if `APP_ENV == "production"` and `APP_SECRET_KEY` is the default or `< 32` chars.
- `backend/app/services/parser.py`:
  - Replace `import fitz` with `import pymupdf as fitz` (eliminates `FutureWarning`).
- `backend/app/routers/auth.py`:
  - Add in-memory login rate limiter: max 10 failed attempts per `(client_ip, email)` within 5 minutes → HTTP `429 Too Many Requests` in Bahasa Indonesia; reset on valid login; expose `reset_login_rate_limits()` for tests.
- `backend/app/main.py`:
  - Call `validate_production_security()` in `lifespan`.
  - Add `GET /health` alias returning `HealthOut`.
  - Add security headers middleware (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`).

---

## 4. Backup Script & Deployment Docs
- `scripts/backup_db.py`: Python CLI supporting `--output-dir` (default `./backups`), safely backs up SQLite (`sqlite3.Connection.backup`) or PostgreSQL (`pg_dump`) + archives `STORAGE_DIR` into a timestamped `.zip`, with `--dry-run`.
- `.env.example`: document `APP_ENV`, 32+ char `APP_SECRET_KEY`, `SMTP_*`, `PUBLIC_BOOKING_BASE_URL`.
- `README.md`: complete office LAN/VPS Docker Compose + HTTPS Caddy/Nginx reverse-proxy guide + backup/restore commands + security checklist.

---

## 5. Tests (`backend/tests/test_hardening.py`)
Test:
1. UTC `Z` serialization on `AvailabilitySlotOut` + `interviewer_name` populated.
2. `/api/settings/notifications` RBAC (HR 200, HM 403), password hidden (`smtp_password_configured`), and audit log written.
3. Login rate-limiter (10 failures → 11th returns `429`; valid login resets).
4. `validate_production_security()` rejects default/short key in `APP_ENV=production` and accepts strong 32+ char key.
5. `GET /health` returns `200 OK` with security headers (`X-Content-Type-Options`, `X-Frame-Options`).
6. `scripts/backup_db.py` creates a valid `.zip` containing the SQLite DB snapshot.
