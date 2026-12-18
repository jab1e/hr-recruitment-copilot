# Blueprint & Spesifikasi Desain: Internal AI Recruitment Copilot

**Tanggal:** 18 Desember 2026  
**Status:** Disetujui sebagai Blueprint Desain (Belum Masuk Tahap Implementasi)  
**Target Pengguna:** Tim HR Internal & Hiring Manager (1 Perusahaan / Single-Tenant)

---

## 1. Ringkasan & Latar Belakang (Intent & Why)

Tim HR harian sering kewalahan oleh pekerjaan administratif yang repetitif dan berat di dokumen pada fase *Recruitment & Talent Acquisition*: menyusun *Job Description* (JD) & pertanyaan interview dari nol, membaca ratusan CV dengan format acak (PDF teks, DOCX, maupun desain Canva/scan), menyamakan standar penilaian antar *interviewer*, serta melakukan *follow-up* jadwal.

**Solusi:** Membangun **Dashboard Internal AI Recruitment Copilot** mandiri yang berpusat pada **1 Sumber Kebeneran (*Single Source of Truth*)**: **Rubrik Kompetensi**. Begitu rubrik disusun dan dikunci untuk suatu lowongan, rubrik yang sama otomatis dipakai sebagai standar untuk:
1. **Fase 1 (MVP):** Screening & *scoring* CV massal (*evidence-grounded*) + persiapan panduan interview.
2. **Fase 2 (Lanjutan):** Transkripsi & *scorecard* notulensi interview.
3. **Fase 3 (Lanjutan):** Otomasi penjadwalan kalender & *follow-up* kandidat (Email/WA).

---

## 2. Goals, Non-Goals, & Anti-Goals

### Goals
- Mempercepat penyusunan JD & rubrik penilaian terstruktur berbasis brief singkat *hiring manager*.
- Memproses batch puluhan hingga ratusan CV sekaligus secara asinkron dengan hasil skor yang **wajib menyertakan kutipan bukti verbatim dari CV**.
- Mendukung mode **Blind Screening** (menyembunyikan nama, foto, gender, usia, kontak) untuk meminimalkan bias awal.
- Memfasilitasi kolaborasi terstruktur antara **HR Admin** dan **Hiring Manager** lewat hak akses (RBAC) yang jelas.
- Menyediakan fleksibilitas mesin AI (**Hybrid Adapter**: Cloud LLM API atau Local OpenAI-compatible seperti Ollama/`llama-server`).
- Mematuhi prinsip privasi data pribadi (UU PDP) melalui pemisahan PII dan kebijakan *auto-purge* file CV mentah (default 90 hari).

### Non-Goals (Di Luar Cakupan Fase 1)
- Fitur multi-tenant SaaS, manajemen langganan, atau *billing* antar perusahaan.
- Sinkronisasi otomatis inbox Email (IMAP/Gmail) atau folder Google Drive (disiapkan lewat antarmuka `IngestionAdapter` untuk fase berikutnya).
- Integrasi Google Calendar/Outlook dan WhatsApp Business API untuk penjadwalan otomatis (masuk **Fase 3**).
- Perekaman/transkripsi audio interview dan *scorecard* otomatis (masuk **Fase 2**).

### Anti-Goals (Hal yang Dilarang Keras)
- **Dilarang auto-reject:** AI tidak boleh menolak kandidat secara otomatis tanpa tinjauan manusia (*human-in-the-loop*). AI hanya memberi tier rekomendasi (`Strong Match`, `Potential`, `Needs Review`).
- **Dilarang membocorkan PII saat Blind Mode aktif:** API ke *Hiring Manager* tidak boleh mengirim data identitas kandidat selama *Blind Screening* masih aktif.
- **Dilarang *over-engineering* prematur:** Tidak menambah *microservice* terpisah dalam bahasa lain (mis. Rust) selama skala masih ratusan CV/bulan di satu kantor.

---

## 3. Pendekatan yang Dipertimbangkan (Approaches & Trade-offs)

| Pendekatan | Kelebihan | Kekurangan / Alasan Keputusan |
| :--- | :--- | :--- |
| **A. Python (`FastAPI`) + `React/Vite` + `PostgreSQL` dalam Docker Compose** *(Dipilih)* | Ekosistem parsing PDF (`PyMuPDF`), DOCX (`python-docx`), OCR lokal, dan audio (Fase 2) paling matang di Python; `Pydantic v2` & `PyMuPDF` sudah berjalan di level Rust/C; UI React sangat fleksibel untuk tabel screening interaktif & *drawer*. | Membutuhkan dua komponen (backend Python + frontend TS), namun dikemas rapi dalam 1 `docker-compose.yml`. |
| **B. Otomasi menempel ke Google Sheets / Drive / n8n** *(Ditolak)* | Cepat dirakit tanpa bangun UI sendiri. | Kurang nyaman untuk kolaborasi HR–HM, sulit menjaga kontrol RBAC & *Blind Screening* yang ketat. |
| **C. Full-stack TypeScript (`Next.js` + `Prisma`)** *(Ditolak)* | Satu bahasa pemrograman saja. | Ekosistem OCR lokal dan pemrosesan audio/diarization (Fase 2) jauh lebih terbatas dibanding Python. |
| **D. Python ringan (`FastAPI` + `HTMX`/`Streamlit`)** *(Ditolak)* | Minimal file dan cepat dibuat. | Terbatas untuk interaksi UI kompleks seperti *drag-and-drop* ZIP, *progress bar* SSE, dan *detail drawer* bukti CV. |

*Catatan tentang Rust:* Tidak diperlukan di tahap ini karena >95% waktu tunggu ada pada inferensi LLM dan OCR, bukan logika backend. Pustaka Python yang dipilih sudah mendelegasikan proses berat ke C/Rust/C++ (`PyMuPDF`, `Pydantic v2`, `ONNXRuntime`/`Tesseract`).

---

## 4. Keputusan Desain yang Sudah Dikunci

1. **Cakupan MVP:** Bertahap mulai **Fase 1** (JD & Rubric Builder + Batch CV Screener), dengan skema database siap sambung ke Fase 2 & Fase 3.
2. **Deployment & Akses:** Web app internal dalam **Docker Compose** di server/VPS internal atau jaringan LAN kantor, dengan login berbasis role (`HR Admin` dan `Hiring Manager`).
3. **Mesin AI:** **Hybrid Provider Adapter** — dapat berpindah antara Cloud LLM API (mis. Gemini API / OpenAI) atau endpoint lokal OpenAI-compatible (`Ollama` / `llama-server`) melalui konfigurasi UI/env.
4. **Input CV:** *Drag-and-drop bulk upload* (banyak PDF, DOCX, JPG/PNG, atau `.zip` sekaligus) melalui abstraksi `IngestionAdapter`.
5. **Scoring & Kontrol Bias:** Rubrik berbobot (`Must-Have` + `Nice-to-Have`), **kutipan bukti verbatim wajib dari CV**, dan tombol toggle **Blind Screening**.
6. **Kolaborasi RBAC:** HR mengelola lowongan, upload CV, membuka PII, dan mengubah status pipeline; Hiring Manager berkolaborasi menyusun/menyetujui rubrik serta memberi review/komentar/vote pada lowongan yang ditugaskan.
7. **Tech Stack:** Python (`FastAPI`, `Pydantic v2`, `PyMuPDF`, `python-docx`, OCR lokal) + React/Vite (TypeScript + Tailwind) + PostgreSQL.
8. **Bahasa, Export & Privasi:** Mendukung CV campuran Bahasa Indonesia & Inggris dengan **output seragam Bahasa Indonesia**; export Shortlist `.xlsx` dan Interview Guide `.pdf`; kebijakan **auto-hapus file CV mentah setelah 90 hari** (dapat diatur oleh HR Admin).

---

## 5. Arsitektur Sistem & Alur Pemrosesan Batch CV

```text
                [Browser HR & Hiring Manager (LAN / VPN)]
                                   │ HTTPS / HTTP Internal
                                   ▼
                 ┌───────────────────────────────────┐
                 │  Frontend SPA (React + Vite + TS) │
                 │  (disajikan via Nginx / FastAPI)  │
                 └─────────────────┬─────────────────┘
                                   │ REST API + SSE (Live Progress)
                                   ▼
                 ┌───────────────────────────────────┐
                 │      Backend API (FastAPI)        │
                 │  Auth/RBAC │ Jobs/Rubrics │ Export│
                 └────────┬────────────────┬─────────┘
                          │                │ Enqueue Batch Job
                          ▼                ▼
             ┌──────────────────┐  ┌──────────────────────────────────┐
             │   PostgreSQL     │  │   Background Worker (Python)     │
             │  + File Volume   │◄─┤  1. Unpack ZIP & SHA-256 Dedup   │
             │  (CV Mentah)     │  │  2. Extract Text / OCR Fallback  │
             │  + Retention Cron│  │  3. PII Redactor (Blind Mode)    │
             └──────────────────┘  │  4. Hybrid AI Scoring (Strict    │
                                   │     JSON + Evidence Quotes)      │
                                   └───────────────┬──────────────────┘
                                                   │
                          ┌────────────────────────┴────────────────────────┐
                          ▼                                                 ▼
             ┌─────────────────────────┐                       ┌─────────────────────────┐
             │   Cloud LLM Adapter     │                       │   Local LLM Adapter     │
             │   (Gemini / OpenAI API) │                       │  (Ollama / llama-server)│
             └─────────────────────────┘                       └─────────────────────────┘
```

### Alur Pemrosesan Batch CV
1. **Ingestion (`IngestionAdapter`):** Ekstrak `.zip` secara aman (mencegah *zip slip* & membatasi ukuran file). Hitung **SHA-256 hash** per file untuk mendeteksi duplikat pada lowongan yang sama. Dokumen non-CV (mis. foto KTP/ijazah) ditandai `Needs Manual Check`.
2. **Text & OCR Layer:**
   - PDF teks → `PyMuPDF`.
   - DOCX → `python-docx`.
   - PDF scan / desain Canva (<150 karakter teks) / JPG-PNG → otomatis dialihkan ke **Vision LLM** (jika mode Cloud Multimodal) atau **OCR lokal** (`RapidOCR`/`Tesseract`) sebelum dikirim ke LLM lokal.
3. **Pemisahan PII (`pii_vault` vs `redacted_profile`):** Data identitas (`nama`, `email`, `telepon`, `alamat`, `usia/tanggal lahir`, `gender`, `foto`) dipisahkan ke `pii_vault`. Profil anonim (`CAND-042`) dikirim untuk *scoring* dan ke UI saat *Blind Mode* aktif.
4. **Evidence-Grounded Scoring:**
   - Output LLM divalidasi ketat dengan `Pydantic v2`.
   - Setiap kriteria `Must-Have` (`Met` / `Partial` / `Not Found`) dan `Nice-to-Have` (skor 1–5) **wajib** menyertakan kutipan verbatim dari CV.
   - **Skor total berbobot dihitung secara deterministik oleh Python** (bukan oleh LLM) untuk mencegah kesalahan aritmetika.
   - AI juga menghasilkan 3–5 **pertanyaan klarifikasi interview** spesifik berdasarkan celah/klaim di CV kandidat.

---

## 6. Skema Database Inti (Fase 1 + Hook Fase 2 & 3)

- `users`: `id`, `email`, `password_hash`, `name`, `role` (`hr_admin` | `hiring_manager`), `is_active`
- `jobs`: `id`, `title`, `department`, `level`, `jd_markdown`, `status` (`draft` | `open` | `closed`), `blind_screening_default`, `created_by`, `assigned_hm_id`
- `rubrics`: `id`, `job_id`, `version`, `must_haves_json`, `nice_to_haves_json`, `interview_questions_json`, `status` (`draft` | `approved_by_hm` | `locked`)
- `candidates`: `id`, `job_id`, `anon_code`, `pii_vault_encrypted_json`, `pii_revealed_to_hm`, `parsed_profile_json`, `stage` (`new` | `screened` | `shortlisted` | `interview` | `offer` | `rejected` | `on_hold`)
- `cv_files`: `id`, `candidate_id`, `file_hash`, `storage_path`, `mime_type`, `ocr_text`, `expires_at` (default `created_at + 90 hari`), `purged_at`
- `screenings`: `id`, `candidate_id`, `rubric_id`, `provider_used`, `criteria_scores_json`, `weighted_score`, `match_tier` (`strong_match` | `potential` | `needs_review`), `gap_summary_id`, `suggested_questions_json`
- `hm_reviews`: `id`, `candidate_id`, `reviewer_id`, `vote` (`yes` | `maybe` | `no`), `comment`, `updated_at`
- `audit_logs`: `id`, `actor_id`, `action` (`reveal_pii`, `stage_change`, `rubric_lock`, `auto_purge`), `target_type`, `target_id`, `timestamp`
- **Hook Fase 2 & 3 (disiapkan untuk migrasi berikutnya):** `interviews` (relasi ke `candidates` & `jobs`) dan `scorecards` (relasi ke `interviews` & `rubrics`).

---

## 7. Matriks Hak Akses (RBAC) & Proteksi UU PDP

| Aksi | HR Admin | Hiring Manager (Lowongan Ditugaskan) |
| :--- | :---: | :---: |
| Buat/Edit Lowongan & Tugaskan HM | Ya | Tidak |
| Generate & Edit Draft JD / Rubrik | Ya | Ya (Edit & Approve Rubrik) |
| Kunci Rubrik (`Lock`) | Ya | Tidak (setelah HM approve) |
| Bulk Upload CV / ZIP | Ya | Tidak |
| Lihat Tabel Screening & Bukti Kutipan | Ya | Ya (hanya lowongan miliknya) |
| Buka/Toggle Blind Mode & Lihat Kontak/PII | Ya (tercatat di audit log) | Hanya jika HR mengizinkan *reveal* |
| Beri Komentar & Vote (`Yes / Maybe / No`) | Ya | Ya |
| Ubah Status Pipeline (`Shortlisted`, `Rejected`, dll.) | Ya | Tidak |
| Export Shortlist `.xlsx` & Interview Guide `.pdf` | Ya | Ya (tanpa PII jika Blind Mode aktif) |
| Pengaturan Provider AI, Akun, & Retensi Data | Ya | Tidak |

**Retensi Data Otomatis (UU PDP):** Job terjadwal harian memeriksa `cv_files` yang melewati `expires_at` (default 90 hari), menghapus file fisik di volume disk, mengosongkan `ocr_text`, dan mencatat `purged_at` + entri di `audit_logs`.

---

## 8. Sketsa 4 Layar Utama MVP

1. **Dashboard Lowongan & Pipeline:** Daftar lowongan aktif, jumlah CV masuk, status rubrik (`Draft` / `Locked`), serta ringkasan jumlah kandidat `Strong Match` dan `Shortlisted`.
2. **JD & Rubric Builder:** Panel kiri untuk input brief singkat + tombol *Generate dengan AI*; panel kanan untuk editor JD, tabel bobot kriteria `Must-Have` & `Nice-to-Have` (total 100%), bank pertanyaan STAR, serta tombol *Approve (HM)* & *Lock (HR)*.
3. **Screening Workspace (Layar Harian Utama):**
   - Zona *drag-and-drop* ZIP/PDF + *live progress bar* antrean via SSE.
   - Filter cepat (`Strong Match`, `Potential`, `Needs Review`, status vote HM) + tombol **Toggle Blind Screening**.
   - **Detail Drawer** saat baris diklik: ringkasan Bahasa Indonesia, skor per kriteria + **kutipan bukti CV**, pertanyaan klarifikasi khusus kandidat, kolom komentar/vote HM, dan kontrol status pipeline (khusus HR).
   - Tombol **Export Excel Shortlist (`.xlsx`)** & **Export Interview Guide (`.pdf`)**.
4. **Pengaturan Sistem (HR Admin):** Pilihan AI Provider aktif (`Gemini API` / `OpenAI` / `Local OpenAI-Compatible`), konfigurasi URL/API key, tombol **Test Connection**, pengaturan durasi auto-hapus CV, dan manajemen akun HR/HM.

---

## 9. Edge Cases & Mitigasi

- **JSON LLM tidak valid** (umum pada model lokal berukuran kecil): Validasi via `Pydantic v2` + 1x *self-healing retry* dengan menyertakan pesan error skema; jika tetap gagal, tandai kandidat `Parse Error — Retry Manual` tanpa menggagalkan batch lain.
- **CV desain rumit / 2 kolom / scan miring:** Deteksi ambang batas <150 karakter pada ekstraksi PDF teks → otomatis alihkan ke jalur OCR lokal atau Vision LLM.
- **Beban server lokal saat batch besar:** Batasi *concurrency* worker (mis. 3–5 paralel untuk Cloud API, 1–2 paralel untuk LLM lokal) agar CPU/RAM server kantor tetap responsif.

---

## 10. Roadmap Bertahap & Keputusan Teknis untuk Tahap Implementasi

### Roadmap
- **Fase 1 (MVP):** JD & Rubric Builder + Batch CV Screener + Export `.xlsx`/`.pdf` + RBAC & Blind Mode.
- **Fase 2:** Modul Notulensi & Scorecard Interview (upload audio/transkrip → pemetaan ke rubrik Fase 1).
- **Fase 3:** Modul Scheduler & Follow-up (sinkronisasi Google Calendar/Outlook + reminder Email/WA).

### Keputusan Teknis yang Diserahkan ke Tahap Implementasi (`writing-plans`)
- Mekanisme autentikasi sesi/token (mis. HTTP-only cookie JWT vs session store).
- Implementasi antrean background worker (mis. `ARQ`/`Dramatiq` dengan Redis vs *DB-backed job queue* agar kontainer lebih sedikit).
- Pilihan engine OCR lokal (`RapidOCR` vs `Tesseract`) dan library generator PDF (`WeasyPrint` vs `ReportLab`).
