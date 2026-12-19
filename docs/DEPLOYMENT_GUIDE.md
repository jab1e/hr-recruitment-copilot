# Panduan Deployment Internal Kantor

Panduan ringkas untuk menjalankan **HR Recruitment & Operations Copilot** di lingkungan lokal maupun server internal kantor (satu jaringan LAN/VPN).

## 1. Menjalankan di Lokal Windows (Dev / Demo)

```powershell
# Jalankan backend + frontend sekaligus dengan data demo
powershell -ExecutionPolicy Bypass -File .\scripts\start-dev.ps1 -SeedDemo
```

URL default:
- Frontend: `http://127.0.0.1:5173`
- Backend API Docs: `http://127.0.0.1:8000/docs`

Akun default:
- **HR Admin**: `hr@kantor.local` / `hradmin123`
- **Hiring Manager**: `hm@kantor.local` / `hm123456`

*(Segera ubah password default saat deploy ke server kantor.)*

---

## 2. Deploy Produksi dengan Docker Compose

1. Salin `.env.example` menjadi `.env`:
   ```bash
   cp .env.example .env
   ```
2. Isi variabel wajib produksi:
   ```env
   APP_ENV=production
   SECRET_KEY=<random-string-minimal-32-karakter>
   PII_ENCRYPTION_KEY=<fernet-key-valid>
   CORS_ORIGINS=https://hr.kantor.internal
   PUBLIC_BOOKING_BASE_URL=https://hr.kantor.internal/booking
   ```
3. Jalankan container:
   ```bash
   docker compose up -d --build
   ```
4. Cek health endpoint:
   ```bash
   curl http://127.0.0.1:8000/health
   ```

---

## 3. Contoh Reverse Proxy HTTPS (Caddy / Nginx)

**Caddy** (`Caddyfile`):
```caddy
hr.kantor.internal {
    reverse_proxy 127.0.0.1:5173
    handle /api/* {
        reverse_proxy 127.0.0.1:8000
    }
}
```

---

## 4. Jadwal Backup Harian Database

Gunakan skrip `scripts/backup_db.py`:

- **Windows Task Scheduler** (jalankan setiap hari pukul 02:00):
  - Program: `D:\AI Agent\Antigravity\hr-recruitment-copilot\.venv\Scripts\python.exe`
  - Arguments: `scripts\backup_db.py`
  - Start in: `D:\AI Agent\Antigravity\hr-recruitment-copilot`

- **Linux cron**:
  ```cron
  0 2 * * * cd /opt/hr-copilot && /usr/bin/python3 scripts/backup_db.py >> /var/log/hr-backup.log 2>&1
  ```

---

## 5. Konfigurasi SMTP & Webhook Alert

Masuk sebagai **HR Admin** → buka halaman **Pengaturan**:
- **SMTP**: Isi `SMTP Host`, `Port` (587), `User`, `Password`, `From`, lalu klik **Kirim Email Tes**.
- **Webhook (Slack / Google Chat / WA Bridge)**: Isi `Webhook URL`, aktifkan checkbox, pilih event (`escalation`, `burnout_high_risk`, `onboarding_upload`), lalu klik **Tes Webhook**.
