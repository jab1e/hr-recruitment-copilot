# SPEC_MODULE4_ANALYTICS.md — Module 4: Performance, Engagement & People Analytics

**Project Root:** `d:\AI Agent\Antigravity\hr-recruitment-copilot\`  
**Language:** Semua UI, ringkasan, tema, saran OKR, peringatan bias, dan ekspor `.xlsx` dalam **Bahasa Indonesia**.  
**Zero Regressions:** Jangan menimpa router Fase 1–3, Letters, Policy RAG, atau Onboarding. Semua 34 test yang sudah ada harus tetap lulus.

---

## 1. Models (`backend/app/models.py`)

### 1.1 `AuditAction` Additions
- `SURVEY_ANALYZED = "survey_analyzed"`
- `FEEDBACK_ASSISTED = "feedback_assisted"`
- `ATTENDANCE_ANALYZED = "attendance_analyzed"`

### 1.2 New Tables
- `SurveyAnalysis` (`__tablename__ = "survey_analyses"`):
  - `id`: `Mapped[int]` PK
  - `title`: `Mapped[str]` (`String(255)`)
  - `survey_type`: `Mapped[str]` (`String(50)`) — `"engagement" | "exit_interview" | "pulse"`
  - `original_filename`: `Mapped[str]` (`String(255)`)
  - `total_responses`: `Mapped[int]` (`Integer`)
  - `sentiment_breakdown_json`: `Mapped[dict]` (`JSON`) — `{"positive": int, "neutral": int, "negative": int}`
  - `themes_json`: `Mapped[list]` (`JSON`) — list of `{"theme": str, "count": int, "sentiment": str, "sample_quotes": list[str]}`
  - `division_breakdown_json`: `Mapped[list]` (`JSON`) — list of `{"division": str, "count": int, "avg_score": float | None, "negative_count": int}`
  - `actionable_insights_json`: `Mapped[list]` (`JSON`) — list of strings
  - `summary_id`: `Mapped[str]` (`Text`)
  - `provider_used`: `Mapped[str]` (`String(100)`)
  - `created_by`: `Mapped[int]` (`ForeignKey("users.id")`)
  - `created_at`: `Mapped[datetime]` (`DateTime(timezone=True)`, default `utcnow`)
- `FeedbackReviewDraft` (`__tablename__ = "feedback_review_drafts"`):
  - `id`: `Mapped[int]` PK
  - `employee_name`: `Mapped[str]` (`String(255)`)
  - `department`: `Mapped[str | None]` (`String(255)`, nullable)
  - `review_period`: `Mapped[str]` (`String(100)`)
  - `mode`: `Mapped[str]` (`String(50)`) — `"feedback_polish" | "okr_builder"`
  - `raw_notes`: `Mapped[str]` (`Text`)
  - `polished_feedback_id`: `Mapped[str]` (`Text`)
  - `bias_flags_json`: `Mapped[list]` (`JSON`) — list of strings
  - `suggested_okrs_json`: `Mapped[list]` (`JSON`) — list of `{"objective": str, "key_results": list[str]}`
  - `provider_used`: `Mapped[str]` (`String(100)`)
  - `created_by`: `Mapped[int]` (`ForeignKey("users.id")`)
  - `created_at`: `Mapped[datetime]` (`DateTime(timezone=True)`, default `utcnow`)
- `AttendanceReport` (`__tablename__ = "attendance_reports"`):
  - `id`: `Mapped[int]` PK
  - `title`: `Mapped[str]` (`String(255)`)
  - `period_label`: `Mapped[str]` (`String(100)`)
  - `original_filename`: `Mapped[str]` (`String(255)`)
  - `total_employees`: `Mapped[int]` (`Integer`)
  - `total_records`: `Mapped[int]` (`Integer`)
  - `anomalies_count`: `Mapped[int]` (`Integer`)
  - `high_risk_count`: `Mapped[int]` (`Integer`)
  - `anomalies_json`: `Mapped[list]` (`JSON`) — list of `{"employee_name": str, "division": str, "late_count": int, "total_overtime_hours": float, "absence_days": int, "risk_level": "high" | "medium", "flags": list[str]}`
  - `summary_id`: `Mapped[str]` (`Text`)
  - `created_by`: `Mapped[int]` (`ForeignKey("users.id")`)
  - `created_at`: `Mapped[datetime]` (`DateTime(timezone=True)`, default `utcnow`)

---

## 2. Service (`backend/app/services/analytics_service.py`)
- **Survey & Exit Interview**:
  - `analyze_survey_file(db, title, survey_type, filename, content_bytes, actor_id)`: parses `.csv` or `.xlsx` (`divisi`/`department`, `komentar`/`comment`/`feedback`/`alasan`, optional `skor`/`rating`/`score`). Computes deterministic sentiment breakdown (`positive`/`neutral`/`negative`), Indonesian theme clustering (`Kompensasi & Benefit`, `Beban Kerja & Burnout`, `Kepemimpinan & Manajemen`, `Karier & Pengembangan`, `Budaya & Kolaborasi`, `Fasilitas & Sistem Kerja`) with sample quotes, per-division breakdown, and Bahasa Indonesia summary + actionable insights. Writes `AuditLog(SURVEY_ANALYZED)`.
  - `export_survey_xlsx(report: SurveyAnalysis) -> bytes`: valid `openpyxl` `.xlsx` workbook in Bahasa Indonesia.
- **Feedback & OKR Assistant**:
  - `detect_feedback_bias(raw_notes: str) -> list[str]`: detects biased/vague words (`malas`, `bodoh`, `emosional`, `baper`, `keras kepala`, `tidak becus`, `selalu salah`, `agresif`, `cuek`, `tidak niat`).
  - `generate_feedback_or_okr(db, payload, actor_id)`: produces constructive Bahasa Indonesia SBI (*Situation-Behavior-Impact*) feedback + 2–3 measurable SMART OKRs (works offline cleanly on `MockProvider` and with real AI providers). Writes `AuditLog(FEEDBACK_ASSISTED)`.
- **Attendance & Burnout Anomaly**:
  - `analyze_attendance_file(db, title, period_label, filename, content_bytes, actor_id)`: parses `.csv` or `.xlsx` (`nama`/`employee_name`/`karyawan`, `divisi`/`department`, `tanggal`/`date`, `telat_menit`/`late_minutes`, `lembur_jam`/`overtime_hours`, `status`). Deterministically flags:
    - Repeated lateness: `late_count >= 3` (where `late_minutes > 15`).
    - Burnout overtime: `total_overtime_hours >= 20` (`high` risk if `>= 30`, else `medium`).
    - High absences: `absence_days >= 3` (`status` in `absen`, `alpha`, `mangkir`, `absent`).
    - Sorts anomalies `high` → `medium` → name, writes Bahasa Indonesia management summary & `AuditLog(ATTENDANCE_ANALYZED)`.

---

## 3. Router (`backend/app/routers/analytics.py`, mounted in `main.py` prefix `/api`) + Schemas (`schemas.py`)
- **Survey (HR Admin only)**:
  - `GET /api/analytics/surveys`
  - `POST /api/analytics/surveys/analyze` (multipart `file` + `title` + `survey_type`)
  - `GET /api/analytics/surveys/{report_id}`
  - `GET /api/analytics/surveys/{report_id}/export/xlsx`
- **Feedback & OKR (HR Admin & Hiring Manager)**:
  - `GET /api/analytics/feedback` (HM only sees own drafts: `created_by == current_user.id`)
  - `POST /api/analytics/feedback/assist`
- **Attendance (HR Admin only)**:
  - `GET /api/analytics/attendance`
  - `POST /api/analytics/attendance/analyze` (multipart `file` + `title` + `period_label`)
  - `GET /api/analytics/attendance/{report_id}`

---

## 4. Frontend (`frontend/src/`)
- Add Module 4 TypeScript types in `frontend/src/types/index.ts`.
- Create `frontend/src/pages/PeopleAnalyticsPage.tsx` at `/analytics` (Bahasa Indonesia, 3 tabs):
  1. **Survei & Exit Interview** (HR only): upload CSV/XLSX, 1-click **"Unduh Contoh CSV"**, visual sentiment bars, theme cards with sample quotes, division table, insights, export `.xlsx`.
  2. **Asisten Feedback & OKR** (HR & HM): form employee/dept/period/mode/notes, bias warning badges, polished SBI feedback + copy button, SMART OKRs cards, draft history.
  3. **Anomali Absensi & Burnout** (HR only): upload CSV/XLSX, 1-click **"Unduh Contoh CSV"**, KPI cards (`Total Karyawan`, `Anomali`, `Risiko Tinggi`), high/medium burnout & lateness table.
- Add **"People Analytics"** nav link in `Layout.tsx` (visible to HR & HM) and `/analytics` route in `App.tsx`.

---

## 5. Tests (`backend/tests/test_analytics.py`)
1. Survey CSV analysis + `.xlsx` export (`PK`) + `SURVEY_ANALYZED` audit log + `403` for HM.
2. Feedback bias detection (`malas`, `baper`) + SBI/OKR generation + HM access & own-draft isolation + `FEEDBACK_ASSISTED` audit log.
3. Attendance CSV anomaly detection (lateness `>=3`, overtime `>=30h` high risk, absence `>=3`) + `ATTENDANCE_ANALYZED` audit log + `403` for HM.
