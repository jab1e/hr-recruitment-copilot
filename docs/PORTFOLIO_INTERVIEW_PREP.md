# Portfolio Interview Prep: HR Recruitment & Operations Copilot

Dokumen ini merangkum 4 cerita teknis utama yang paling sering ditanyakan saat interview engineering/backend/fullstack, serta bullet point siap pakai untuk CV dan LinkedIn.

## 1. Enkripsi PII Terpisah (Fernet Vault) + Blind Mode + Tanpa Auto-Reject
- **Masalah**: Data pelamar (nama, email, nomor HP, alamat) rawan bias rekrutmen dan wajib dilindungi sesuai prinsip UU PDP.
- **Keputusan Teknis**:
  - Data PII diekstraksi dan disimpan terpisah sebagai ciphertext Fernet di `Candidate.pii_vault_encrypted_json` (`backend/app/security.py`: `_fernet`, `encrypt_pii`, `decrypt_pii`; mendukung dedicated `PII_ENCRYPTION_KEY`).
  - Serialisasi **Blind Screening** (`backend/app/services/privacy.py`) menyembunyikan PII dari Hiring Manager hingga HR Admin secara eksplisit melakukan reveal (tercatat di `AuditLog`).
  - Retensi file CV dan dokumen onboarding otomatis dibersihkan pada batas 90 hari (`backend/app/services/retention.py`), dan skor AI hanya bersifat pendukung bukti tanpa *auto-reject*.
- **Dampak**: Memenuhi *privacy-by-design*, menurunkan risiko bias awal seleksi, dan menjaga jejak audit penuh.

## 2. Mencegah Race Condition Double-Booking Slot Interview
- **Masalah**: Dua kandidat yang membuka tautan booking publik pada waktu bersamaan bisa sama-sama melihat `AvailabilitySlot.is_booked == False` lalu memesan slot yang sama.
- **Keputusan Teknis** (`backend/app/services/scheduling_service.py`: `book_or_reschedule_slot`):
  - Mengambil row slot dengan `select(AvailabilitySlot).where(...).with_for_update()`.
  - Melakukan klaim atomik menggunakan `UPDATE ... WHERE id = :id AND is_booked IS FALSE` dan memeriksa `claimed.rowcount == 1`.
  - Jika `rowcount != 1`, transaksi langsung melempar error `Slot sudah dipesan kandidat lain`.
- **Dampak**: Aman dari *double-booking* baik di PostgreSQL (row lock + conditional UPDATE) maupun SQLite (atomic conditional UPDATE).

## 3. Revokasi JWT Seketika Saat Password atau Role Diubah
- **Masalah**: JWT stateless biasa tetap valid sampai `exp` (24 jam) meskipun admin sudah mereset password akun yang bocor atau menurunkan role pengguna.
- **Keputusan Teknis**:
  - Menambahkan kolom `User.token_version` (`backend/app/models.py`, default `1`, auto-migrate di `backend/app/database.py`).
  - Menyematkan claim `tv` ke dalam JWT pada `create_access_token()` (`backend/app/security.py`) dan memverifikasi `token_version == user.token_version` di `get_current_user()`.
  - `PATCH /api/auth/users/{user_id}` (`backend/app/routers/auth.py`) menaikkan `token_version` setiap kali password berubah, role berubah, atau akun dinonaktifkan.
- **Dampak**: Sesi lama langsung gugur (`401 Unauthorized`) tanpa perlu menyimpan daftar token di Redis.

## 4. Quality Gate CI/CD Otomatis (64 Pytest + TypeScript/Vite + 5 Playwright E2E)
- **Masalah**: Aplikasi HR lintas banyak modul (rekrutmen, wawancara, penjadwalan, surat, cuti, analitik) rawan regresi antar-fitur dan bug RBAC.
- **Keputusan Teknis** (`.github/workflows/ci.yml`):
  - Job `backend`: install exact pinned `backend/requirements.txt`, jalankan **64 automated pytest tests**.
  - Job `frontend`: `npm ci`, `npx tsc --noEmit`, `npm run build`.
  - Job `e2e`: seed demo DB, jalankan server FastAPI live, lalu jalankan **5 Playwright Chromium E2E tests** (`frontend/e2e/hr-copilot.spec.ts`: login HR/HM + isolasi RBAC, persistensi Dark Mode, mobile drawer, filter dashboard + ekspor Excel/PDF).
- **Dampak**: Setiap push ke `main` otomatis tervalidasi end-to-end dalam ~1 menit.

## Contoh Bullet CV / LinkedIn (Bahasa Indonesia)
- Merancang dan membangun **HR Recruitment & Operations Copilot** (FastAPI, React, TypeScript, SQLAlchemy, Tailwind) yang mencakup 11 modul siklus HR end-to-end dengan RBAC 2 peran, enkripsi PII berbasis Fernet (UU PDP), dan RAG Policy Copilot.
- Menyusun Threat Model dan menutup 7 celah keamanan hasil audit (revokasi JWT via `token_version`, mitigasi Excel formula injection & PDF XML injection, exact dependency pinning, serta atomic row-locking untuk mencegah double-booking).
- Membangun pipeline CI/CD GitHub Actions dengan 64 automated backend tests (`pytest`), TypeScript/Vite build checks, dan 5 Playwright E2E browser tests.

## Sample CV / LinkedIn Bullets (English)
- Architected and built **HR Recruitment & Operations Copilot** (FastAPI, React, TypeScript, SQLAlchemy, Tailwind), an end-to-end 11-module internal HR platform featuring 2-role RBAC, Fernet-encrypted PII vault (UU PDP privacy compliance), and a Policy Copilot RAG workflow.
- Authored a repository threat model and remediated 7 security audit findings (JWT revocation via `token_version`, Excel formula & ReportLab PDF XML injection fixes, exact dependency pinning, and atomic slot-booking row locks).
- Engineered a GitHub Actions CI/CD pipeline running 64 `pytest` backend tests, TypeScript/Vite production builds, and 5 headless Playwright E2E browser tests on every push to `main`.
