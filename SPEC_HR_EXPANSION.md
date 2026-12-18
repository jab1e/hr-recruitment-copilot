# SPEC_HR_EXPANSION.md — Ekspansi Modul HR (Step 1, 2, 3)

**Project Root:** `d:\AI Agent\Antigravity\hr-recruitment-copilot\`  
**Language:** Semua UI, template surat, jawaban RAG, sitasi pasal, dan notifikasi dalam **Bahasa Indonesia**.  
**Zero Regressions:** Jangan menimpa `screening.py`, `interviews.py`, atau `scheduling.py`. Semua 31 test yang sudah ada harus tetap lulus.

---

## Step 1: Generator Surat HR (`letters`)
### Backend
- `models.py`:
  - `AuditAction`: tambah `HR_LETTER_GENERATED = "hr_letter_generated"`.
  - `HRLetter` (`__tablename__ = "hr_letters"`): `id`, `letter_type` (`"offering_letter" | "pkwt" | "pkwtt" | "paklaring"`), `letter_number` (`String(100)`), `candidate_id` (`ForeignKey("candidates.id")`, nullable), `job_id` (`ForeignKey("jobs.id")`, nullable), `recipient_name` (`String(255)`), `position_title` (`String(255)`), `department` (`String(255)`, nullable), `start_date` (`String(50)`, nullable), `end_date` (`String(50)`, nullable), `salary_idr` (`Integer`, nullable), `payload_json` (`JSON`, default dict), `rendered_markdown` (`Text`), `created_by` (`ForeignKey("users.id")`), `created_at` (`DateTime(timezone=True)`).
- `services/letters_service.py`:
  - Template formal Bahasa Indonesia untuk `offering_letter`, `pkwt`, `pkwtt`, `paklaring` dengan format Rupiah (`Rp 12.000.000`), validasi `end_date` wajib diisi untuk `pkwt`.
  - `export_letter_docx(letter: HRLetter) -> bytes` via `python-docx` (valid `.docx`, diawali `PK`).
  - `export_letter_pdf(letter: HRLetter) -> bytes` via `reportlab` (valid `.pdf`, diawali `%PDF-`).
- `routers/letters.py` (HR Admin only, mount di `main.py` prefix `/api`):
  - `GET /api/letters`
  - `POST /api/letters` (jika `candidate_id` diisi, prefill `recipient_name` dari `pii_vault` dan `position_title`/`department` dari `Job`; tulis `AuditLog(HR_LETTER_GENERATED)`)
  - `GET /api/letters/{letter_id}`
  - `GET /api/letters/{letter_id}/docx`
  - `GET /api/letters/{letter_id}/pdf`
- `tests/test_hr_letters.py`: uji pembuatan surat dari kandidat tahap `offer`, validasi `pkwt`, ekspor `.docx` (`PK`) & `.pdf` (`%PDF-`), audit log, serta `403` untuk Hiring Manager.

### Frontend
- `types/index.ts`: tambah tipe `HRLetterOut`, `HRLetterCreate`.
- `pages/LettersPage.tsx` (`/letters`, HR Admin only): form buat surat (pilih tipe, pilih kandidat opsional untuk auto-prefill, nama, jabatan, gaji IDR, tanggal mulai/selesai) + daftar surat + tombol unduh `.docx` & `.pdf`.
- `components/Layout.tsx` & `App.tsx`: tambah menu **"Surat HR"** (`/letters`) untuk `hr_admin`.
- `components/CandidateDrawer.tsx`: tambah tombol/link **"Buat Surat Offering / Kontrak"** menuju `/letters?candidate_id=${candidate.id}` (auto-prefill form).

---

## Step 2: HR Policy Copilot (`policies` — RAG Chatbot SOP & Peraturan Perusahaan)
### Backend
- `models.py`:
  - `AuditAction`: tambah `POLICY_UPLOADED = "policy_uploaded"`.
  - `PolicyDocument` (`__tablename__ = "policy_documents"`): `id`, `title` (`String(255)`), `category` (`String(100)`), `original_filename` (`String(255)`), `file_hash` (`String(64)`), `storage_path` (`String(1024)`), `chunk_count` (`Integer`), `uploaded_by` (`ForeignKey("users.id")`), `created_at` (`DateTime(timezone=True)`).
  - `PolicyChunk` (`__tablename__ = "policy_chunks"`): `id`, `document_id` (`ForeignKey("policy_documents.id", ondelete="CASCADE")`), `chunk_index` (`Integer`), `section_label` (`String(255)`), `content_text` (`Text`).
- `services/policy_rag.py`:
  - `ingest_policy_document(db, title, category, filename, content, user_id)`: ekstrak teks (`pymupdf` / `python-docx` / UTF-8), pecah per `Pasal \d+` / `BAB` / paragraf dengan `section_label`.
  - `retrieve_policy_chunks(db, question, top_k=4)`: pencocokan leksikal BM25/TF-IDF pure-Python.
  - `answer_policy_question(db, question)`: jika tidak ada chunk relevan → jawab sopan *"Maaf, informasi tersebut tidak ditemukan dalam dokumen SOP/Peraturan Perusahaan yang tersedia."* dengan `citations: []`; jika ada → gunakan `AIProvider` aktif (atau sintesis tergrounding untuk `mock`) dan kembalikan `{answer, citations: [{document_id, document_title, section_label, excerpt, score}], provider_used}`.
- `routers/policies.py` (mount di `main.py` prefix `/api`):
  - `GET /api/policies` (HR & HM)
  - `POST /api/policies/upload` (HR only, multipart `file` + `title` + `category`, tulis `AuditLog(POLICY_UPLOADED)`)
  - `DELETE /api/policies/{doc_id}` (HR only)
  - `POST /api/policies/ask` (HR & HM, body `{"question": "..."}`)
- `tests/test_policy_rag.py`: uji upload PP dengan `Pasal 12` & `Pasal 18`, HM bertanya & mendapat sitasi pasal, HM ditolak `403` untuk upload/delete, pertanyaan di luar konteks mengembalikan `citations: []`.

### Frontend
- `pages/PolicyCopilotPage.tsx` (`/policies`, HR & HM): daftar dokumen & form upload (HR only) + antarmuka tanya-jawab interaktif + kartu sitasi pasal resmi.
- `Layout.tsx` & `App.tsx`: tambah menu **"Policy Copilot"** (`/policies`) untuk HR & HM.

---

## Step 3: Onboarding Document Checklist & Verifier (`onboarding`)
### Backend
- `models.py`:
  - `AuditAction`: tambah `ONBOARDING_CREATED = "onboarding_created"`, `ONBOARDING_DOC_VERIFIED = "onboarding_doc_verified"`, `ONBOARDING_PURGE = "onboarding_purge"`.
  - `OnboardingCase` (`__tablename__ = "onboarding_cases"`): `id`, `candidate_id` (nullable FK), `job_id` (nullable FK), `employee_name`, `position_title`, `start_date`, `portal_token` (`String(64)`, unique, index), `status` (`"pending_docs" | "in_review" | "completed"`), `milestones_json` (`JSON`), `created_by` (FK), `created_at`.
  - `OnboardingDocument` (`__tablename__ = "onboarding_documents"`): `id`, `case_id` (`ForeignKey("onboarding_cases.id", ondelete="CASCADE")`), `doc_type` (`"ktp" | "npwp" | "ijazah" | "rekening" | "bpjs"`), `label`, `is_required` (`Boolean`, default `True`), `status` (`"missing" | "uploaded" | "verified" | "needs_reupload"`), `original_filename` (nullable), `storage_path` (nullable), `auto_check_notes` (nullable), `expires_at` (nullable), `purged_at` (nullable), `uploaded_at` (nullable), `verified_by` (nullable FK).
- `services/onboarding_service.py`:
  - Seed 5 dokumen wajib (`ktp`, `npwp`, `ijazah`, `rekening`, `bpjs`) + 3 milestone (`Hari 1: Orientasi & Akses Sistem`, `Hari 7: Review Adaptasi Tim`, `Hari 30: Evaluasi Masa Percobaan`).
  - `verify_uploaded_document`: cek ukuran (100B–10MB), ekstensi/header valid, dan cek heuristik teks (mis. NIK/NPWP/PDF terbaca) → status `"uploaded"` atau `"needs_reupload"`.
- `services/retention.py`: perpanjang `run_retention` untuk menghapus file `OnboardingDocument` kadaluarsa + catat `AuditLog(ONBOARDING_PURGE)`.
- `routers/onboarding.py` (mount di `main.py` prefix `/api`):
  - `GET /api/onboarding`, `POST /api/onboarding` (HR only, `ONBOARDING_CREATED`), `GET /api/onboarding/{case_id}`, `PATCH /api/onboarding/{case_id}/documents/{doc_id}` (HR only, otomatis ubah status case menjadi `"completed"` jika semua 5 dokumen wajib `"verified"`, `ONBOARDING_DOC_VERIFIED`), `PATCH /api/onboarding/{case_id}/milestones` (HR only).
  - Public Portal (tanpa login): `GET /api/public/onboarding/{token}`, `POST /api/public/onboarding/{token}/upload/{doc_type}`.
- `tests/test_onboarding.py`: uji pembuatan case (5 dok + 3 milestone), upload publik file rusak → `needs_reupload` vs file valid → `uploaded`, verifikasi HR 5/5 → `completed` + audit log, toggle milestone, retention purge + `ONBOARDING_PURGE`, serta `403` untuk HM.

### Frontend
- `pages/OnboardingPage.tsx` (`/onboarding`, HR only): daftar kasus onboarding, buat kasus baru, salin link portal, verifikasi dokumen, dan centang milestone Hari 1/7/30.
- `pages/PublicOnboardingPage.tsx` (`/onboarding-portal/:token`, publik tanpa login di `App.tsx` sebelum auth gate): upload 5 dokumen wajib + lihat status verifikasi.
- `Layout.tsx`, `App.tsx`, `CandidateDrawer.tsx`: tambah menu **"Onboarding"** & tombol **"Mulai Onboarding"** di `CandidateDrawer.tsx`.
