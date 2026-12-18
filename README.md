# HR Recruitment Copilot

Dashboard internal tim HR & Hiring Manager untuk menyusun JD/Rubrik Kompetensi, melakukan batch CV screening berbasis bukti kutipan (*evidence-grounded*) dengan mode *Blind Screening*, interview scorecard, penjadwalan interview, serta ekspor Shortlist `.xlsx` dan Panduan Interview `.pdf`.

## Akun Default (Dev / Boot Pertama)
- **HR Admin:** `hr@kantor.local` / `hradmin123`
- **Hiring Manager:** `hm@kantor.local` / `hm123456`

> Ganti segera untuk lingkungan produksi.

## Menjalankan Secara Lokal (Windows / Tanpa Docker)

### 1. Backend (FastAPI + SQLite)
```powershell
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (React + Vite)
```powershell
cd frontend
npm install
npm run dev
```
Buka `http://localhost:5173` di browser.

## Menjalankan di Server Kantor (Docker Compose)

### Opsi A: Docker Compose + PostgreSQL (disarankan untuk kantor/VPS)
1. Salin env:
   ```bash
   cp .env.example .env
   ```
2. Edit `.env` minimal:
   - `APP_ENV=production`
   - `APP_SECRET_KEY=<acak-minimal-32-karakter>`
   - `DATABASE_URL=postgresql+psycopg://...` (jika pakai Postgres)
   - `PUBLIC_BOOKING_BASE_URL=https://hr.domain-kantor.local/booking`
   - `SMTP_*` jika ingin email nyata (tanpa ini, notifikasi tetap tercatat sebagai mock/dry-run)
3. Jalankan:
   ```bash
   docker compose up -d --build
   ```
4. Akses dashboard di `http://<IP-SERVER>:3000` (atau domain reverse proxy Anda).

### Opsi B: LAN sederhana (tanpa domain publik)
- Jalankan backend & frontend di mesin kantor yang sama.
- Batasi akses dengan firewall/Wi-Fi kantor (hanya subnet internal).
- Set `PUBLIC_BOOKING_BASE_URL` ke alamat yang bisa diakses kandidat internal (mis. `http://192.168.x.x:5173/booking`).

## HTTPS Reverse Proxy (Caddy / Nginx)

Contoh **Caddy** (paling sederhana, auto-TLS Let's Encrypt):
```caddyfile
hr.domain-kantor.local {
    reverse_proxy 127.0.0.1:3000
}
```

Contoh **Nginx**:
```nginx
server {
    listen 443 ssl http2;
    server_name hr.domain-kantor.local;

    ssl_certificate     /etc/letsencrypt/live/hr.domain-kantor.local/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/hr.domain-kantor.local/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Setelah HTTPS aktif, pastikan `PUBLIC_BOOKING_BASE_URL=https://hr.domain-kantor.local/booking`.

## Backup & Restore

Script: `scripts/backup_db.py` (mendukung SQLite & PostgreSQL, juga mengarsipkan `STORAGE_DIR`).

### Backup
```bash
# Default: output ke ./backups, baca DATABASE_URL & STORAGE_DIR dari env/.env
python scripts/backup_db.py

# Custom output dir
python scripts/backup_db.py --output-dir D:\backups\hr-copilot

# Dry-run (siapkan staging, tidak membuat zip)
python scripts/backup_db.py --dry-run
```

Hasil: `backups/hr-copilot-backup-YYYYMMDD-HHMMSS.zip` berisi dump/copy DB + folder `storage/`.

### Restore (SQLite)
1. Stop aplikasi.
2. Extract zip backup.
3. Salin file `.db` kembali ke path `DATABASE_URL` (default `./data/hr_copilot.db`).
4. Salin isi folder `storage/` ke `STORAGE_DIR`.
5. Start aplikasi.

### Restore (PostgreSQL)
1. Stop aplikasi.
2. Extract zip backup.
3. Jalankan:
   ```bash
   psql "$DATABASE_URL" < postgres_dump.sql
   ```
4. Salin isi folder `storage/` ke `STORAGE_DIR`.
5. Start aplikasi.

## Security Checklist (Produksi)
- [ ] `APP_ENV=production`
- [ ] `APP_SECRET_KEY` acak >= 32 karakter (bukan default)
- [ ] Gunakan HTTPS (Caddy/Nginx) + set `PUBLIC_BOOKING_BASE_URL` ke https
- [ ] Batasi akses jaringan (firewall/VPN/LAN only)
- [ ] Ganti akun default HR/HM
- [ ] Aktifkan SMTP kantor jika ingin notifikasi email nyata
- [ ] Jadwalkan backup rutin (`scripts/backup_db.py`) + uji restore
- [ ] Simpan `.env` dan backup di lokasi aman (berisi data sensitif/PII)
