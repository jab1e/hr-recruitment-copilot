# HR Recruitment & Operations Copilot

[![CI](https://github.com/jab1e/hr-recruitment-copilot/actions/workflows/ci.yml/badge.svg)](https://github.com/jab1e/hr-recruitment-copilot/actions/workflows/ci.yml)
[![Live Preview](https://img.shields.io/badge/Live%20Preview-Vercel-000000?logo=vercel&logoColor=white)](https://dist-mauve-psi-25.vercel.app)
![FastAPI](https://img.shields.io/badge/FastAPI-0.168-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18%20%2B%20TypeScript-61DAFB?logo=react&logoColor=0B1220)
![Playwright](https://img.shields.io/badge/Playwright-5%20E2E%20Tests-2EAD33?logo=playwright&logoColor=white)
![Security](https://img.shields.io/badge/Security%20Audit-7%2F7%20Remediated-1E3A8A)

Platform HR internal mandiri (*single-tenant*) untuk mengelola siklus lengkap HR dalam satu aplikasi: rekrutmen berbasis bukti (*evidence-grounded* CV screening + **Blind Mode**), interview notetaker & scorecard, auto-scheduling publik, generator surat HR ber-kop resmi, **HR Policy Copilot (RAG)**, onboarding, direktori karyawan aktif, manajemen cuti, people analytics, dan kepatuhan **UU PDP**.

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/jab1e/hr-recruitment-copilot)

## Kredensial Demo (Mode Demo / Lokal)

| Peran | Email | Password | Hak Akses |
| :--- | :--- | :--- | :--- |
| **HR Admin** | `hr@kantor.local` | `hradmin123` | Akses penuh (termasuk Surat HR, Onboarding, Kepatuhan UU PDP, Pengaturan) |
| **Hiring Manager** | `hm@kantor.local` | `hm123456` | Lowongan & shortlist ter-assign, Policy Copilot, People Analytics, Karyawan, Cuti |

> Catatan: Untuk deployment produksi kantor, jalankan `scripts/init_production_env.py` dan segera ganti password default melalui **Pengaturan -> Manajemen Akun Pengguna**.

## Cuplikan Layar

| Executive Funnel Dashboard (Light Mode) | Executive Funnel Dashboard (Dark Mode) |
| :---: | :---: |
| ![Dashboard Light Mode](docs/screenshots/01-dashboard-light.png) | ![Dashboard Dark Mode](docs/screenshots/02-dashboard-dark.png) |

| CV Screening & Blind Mode | Kepatuhan UU PDP & Audit Log |
| :---: | :---: |
| ![CV Screening Blind Mode](docs/screenshots/03-screening-blind.png) | ![Compliance & Audit Log](docs/screenshots/04-compliance-audit.png) |

## Arsitektur Sistem

```mermaid
flowchart LR
    UI["React + Vite + TS + Tailwind<br/>(SPA & Dark Mode)"] --> API["FastAPI Routers<br/>(RBAC JWT + token_version)"]
    API --> SVC["Services Layer<br/>(Screening, Interviews, Scheduling,<br/>Letters, RAG, Analytics, Leaves)"]
    SVC --> DB[("SQLAlchemy<br/>SQLite / PostgreSQL")]
    SVC --> VAULT["Fernet PII Vault<br/>(UU PDP Blind Mode)"]
    SVC --> EXP["PDF / XLSX / DOCX / ICS<br/>(Formula & XML Escaping)"]
    SVC --> NOTIF["SMTP & Webhook Alerts<br/>(Mock / Live)"]
```

## Highlight Keamanan & Kualitas
- **Threat Model & Audit 8 Tahap**: [THREAT-MODEL.md](THREAT-MODEL.md) + seluruh **7/7 temuan terkonfirmasi** (0 Critical, 0 High, 5 Medium, 2 Low) sudah ditutup:
  - Revokasi JWT instan saat reset password/ganti role (`User.token_version` + claim `tv`).
  - Validasi ketat `APP_SECRET_KEY` di semua environment non-dev (menolak placeholder `.env.example`).
  - Mitigasi *spreadsheet formula injection* (`.xlsx`) dan ReportLab XML injection (`.pdf`).
  - Atomic row-locking (`with_for_update()` + conditional `UPDATE`) mencegah *double-booking* slot interview.
  - Exact dependency pinning (`backend/requirements.txt`) dan `POSTGRES_PASSWORD` wajib tanpa fallback default.
- **Automated CI/CD**: Setiap push ke `main` menjalankan **64 pytest backend tests**, `npx tsc --noEmit && npm run build`, dan **5 Playwright E2E browser tests** di [ci.yml](.github/workflows/ci.yml).
- **Materi Interview & CV**: Ringkasan 4 cerita teknis utama + bullet CV/LinkedIn tersedia di [docs/PORTFOLIO_INTERVIEW_PREP.md](docs/PORTFOLIO_INTERVIEW_PREP.md).

## Daftar 11 Modul
1. **Executive Funnel Dashboard & Dark Mode** (`/`): KPI semua modul, funnel konversi pipeline, filter departemen/tanggal, dan ekspor laporan (PDF/XLSX).
2. **Rekrutmen, JD & Rubrik, Batch CV Screener** (`/jobs/:id/rubric`, `/jobs/:id/screening`): Screening berbasis kutipan CV dengan **Blind Screening**.
3. **Interview Notetaker & Scorecard** (`/jobs/:id/interviews`): Transkripsi audio dengan consent, skor terstruktur, dan ekspor PDF.
4. **Auto-Scheduling & Follow-up** (`/jobs/:id/scheduling`, `/booking/:token`): Self-booking kandidat, eskalasi topik sensitif, dan ekspor `.ics`.
5. **Generator Surat HR & Kop Surat Resmi** (`/letters`, `/settings`): Offering, PKWT, PKWTT, dan Paklaring (DOCX/PDF ber-logo perusahaan).
6. **HR Policy Copilot (RAG)** (`/policies`): Tanya-jawab peraturan perusahaan berbasis dokumen.
7. **Onboarding & Portal Upload Publik** (`/onboarding`, `/onboarding-portal/:token`): Verifikasi dokumen wajib dan konversi ke Karyawan Aktif.
8. **Direktori Karyawan Aktif & Reminder Kontrak** (`/employees`): Masa probation/PKWT dengan reminder H-30 & H-7 via Webhook/Email.
9. **Manajemen Cuti & Izin** (`/leaves`): Kuota cuti tahunan 12 hari kerja dengan approval HR / Hiring Manager.
10. **People Analytics** (`/analytics`): Survei & Exit Interview (XLSX), asisten feedback/OKR anti-bias, dan detektor anomali lembur/absensi.
11. **Kepatuhan UU PDP & Audit Log** (`/compliance`): Monitor retensi 90 hari, purge manual berkonfirmasi, serta filter & ekspor CSV audit log.

## Menjalankan Secara Lokal

```powershell
# Mode dev + data demo otomatis (1 perintah)
powershell -ExecutionPolicy Bypass -File .\scripts\start-dev.ps1 -SeedDemo

# Mode produksi ringan 1 proses uvicorn (tanpa Docker)
cd frontend; npm run build; cd ..
python scripts/init_production_env.py --output .env --db sqlite --domain 127.0.0.1:8000
powershell -ExecutionPolicy Bypass -File .\scripts\start-prod-lite.ps1
```

## Dokumentasi Lengkap
- Panduan Deploy (Lokal, Ringan, Docker, Caddy HTTPS, Backup): [docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md)
- Panduan Pengguna 1 Halaman: [docs/USER_MANUAL.md](docs/USER_MANUAL.md) | [docs/USER_MANUAL_HR_COPILOT.pdf](docs/USER_MANUAL_HR_COPILOT.pdf)
- Threat Model: [THREAT-MODEL.md](THREAT-MODEL.md)
- Interview Prep & Bullet CV: [docs/PORTFOLIO_INTERVIEW_PREP.md](docs/PORTFOLIO_INTERVIEW_PREP.md)
