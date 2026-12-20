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

Akun default (hanya mode dev):
- **HR Admin**: `hr@kantor.local` / `hradmin123`
- **Hiring Manager**: `hm@kantor.local` / `hm123456`

*(Build produksi tidak menampilkan atau mengisi otomatis akun default di halaman login.)*

---

## 1B. Mode Produksi Ringan Tanpa Docker (Laptop / PC Hemat RAM)

Untuk PC atau laptop spesifikasi ringan (tanpa Docker / tanpa Node runtime), FastAPI dapat melayani API sekaligus hasil build `frontend/dist` dalam satu proses (`uvicorn`, sekitar 60 MB RAM):

```powershell
# 1. Build frontend produksi (cukup sekali atau setiap update)
cd frontend; npm run build; cd ..

# 2. Generate .env produksi berbasis SQLite & cek preflight
python scripts/init_production_env.py --output .env --db sqlite --domain 192.168.1.100:8000
python scripts/preflight_check.py --env-file .env

# 3. Jalankan server produksi ringan
powershell -ExecutionPolicy Bypass -File .\scripts\start-prod-lite.ps1
```

---

## 2. Generate `.env` Produksi & Pre-flight Check

Gunakan skrip otomatis agar secret dibuat acak dengan aman:

```powershell
python scripts/init_production_env.py --output .env --domain hr.kantor.internal
python scripts/preflight_check.py --env-file .env
```

Variabel utama yang disiapkan:
- `APP_ENV=production`
- `APP_SECRET_KEY`: secret acak minimal 32 karakter
- `PII_ENCRYPTION_KEY`: Fernet key valid untuk enkripsi vault PII kandidat
- `POSTGRES_PASSWORD`: password acak PostgreSQL untuk `docker-compose.yml`
- `CORS_ORIGINS`: origin HTTPS yang diizinkan (mendukung format koma-terpisah atau JSON array)
- `PUBLIC_BOOKING_BASE_URL`: URL publik portal booking kandidat berbasis HTTPS

---

## 3. Deploy Produksi dengan Docker Compose

1. Jalankan container:
   ```bash
   docker compose up -d --build
   ```
2. Cek health endpoint:
   ```bash
   curl http://127.0.0.1:8000/health
   curl http://127.0.0.1:3000/health
   ```

---

## 4. Reverse Proxy HTTPS (Caddy)

Gunakan template di [deploy/Caddyfile](../deploy/Caddyfile) yang mengarahkan `{$HR_DOMAIN:hr.kantor.internal}` ke container frontend `127.0.0.1:3000` (sudah meneruskan `/api/` dan stream SSE `/api/batches/` ke backend).

```caddy
{$HR_DOMAIN:hr.kantor.internal} {
    # Untuk LAN internal tanpa DNS publik, aktifkan:
    # tls internal
    reverse_proxy 127.0.0.1:3000 {
        flush_interval -1
    }
}
```

---

## 5. Jadwal Backup Harian Database

Gunakan `scripts/backup_db.py` (mendukung rotasi `--keep-last 30` secara default):

- **Windows Task Scheduler** (helper otomatis):
  ```powershell
  # Pratinjau tanpa mengubah Task Scheduler
  powershell -ExecutionPolicy Bypass -File .\scripts\install-backup-task.ps1 -WhatIf
  # Daftarkan backup harian pukul 02:00
  powershell -ExecutionPolicy Bypass -File .\scripts\install-backup-task.ps1
  ```

- **Linux cron**:
  ```cron
  0 2 * * * cd /opt/hr-copilot && /usr/bin/python3 scripts/backup_db.py --keep-last 30 >> /var/log/hr-backup.log 2>&1
  ```

---

## 6. Konfigurasi SMTP & Webhook Alert

Masuk sebagai **HR Admin** lalu buka halaman **Pengaturan**:
- **SMTP**: Isi `SMTP Host`, `Port` (587), `User`, `Password`, `From`, lalu klik **Kirim Email Tes**.
- **Webhook (Slack / Google Chat / WA Bridge)**: Isi `Webhook URL`, aktifkan checkbox, pilih event (`escalation`, `burnout_high_risk`, `onboarding_upload`, `contract_reminder`), lalu klik **Tes Webhook**.

---

## 7. Checklist Keamanan Go-Live

- [ ] `python scripts/preflight_check.py --env-file .env` selesai dengan `0 FAIL`
- [ ] Ganti password default akun **HR Admin** dan **Hiring Manager** lewat **Pengaturan -> Manajemen Akun Pengguna**
- [ ] HTTPS aktif lewat `deploy/Caddyfile` dan `PUBLIC_BOOKING_BASE_URL` memakai `https://`
- [ ] Backup harian terjadwal dan diuji minimal 1 kali (`scripts/backup_db.py --dry-run`)
- [ ] Profil perusahaan dan kop surat resmi sudah diisi di **Pengaturan**
