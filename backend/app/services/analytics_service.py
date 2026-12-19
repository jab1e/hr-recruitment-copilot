"""Module 4: Performance, Engagement & People Analytics service layer."""

from __future__ import annotations

import csv
import io
import json
import re
from collections import defaultdict
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy.orm import Session

from app.models import (
    AttendanceReport,
    AuditAction,
    AuditLog,
    FeedbackReviewDraft,
    SurveyAnalysis,
)
from app.schemas import FeedbackAssistIn

# ---------------------------------------------------------------------------
# Tabular file reader (CSV & XLSX)
# ---------------------------------------------------------------------------


def _read_tabular_rows(filename: str, content_bytes: bytes) -> list[dict[str, str]]:
    lower = (filename or "").lower()
    if lower.endswith(".xlsx"):
        wb = load_workbook(io.BytesIO(content_bytes), data_only=True)
        ws = wb.active
        raw_rows = list(ws.iter_rows(values_only=True))
        if not raw_rows:
            return []
        headers = [str(h or "").strip().lower() for h in raw_rows[0]]
        rows: list[dict[str, str]] = []
        for values in raw_rows[1:]:
            if not any(v is not None and str(v).strip() != "" for v in values):
                continue
            row: dict[str, str] = {}
            for idx, header in enumerate(headers):
                if not header:
                    continue
                val = values[idx] if idx < len(values) else None
                row[header] = "" if val is None else str(val).strip()
            rows.append(row)
        return rows

    # Default: CSV (utf-8-sig handles BOM from Excel)
    text = content_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    rows = []
    for raw in reader:
        cleaned = {
            (k or "").strip().lower(): ("" if v is None else str(v).strip())
            for k, v in raw.items()
            if k is not None
        }
        if any(v for v in cleaned.values()):
            rows.append(cleaned)
    return rows


def _pick(row: dict[str, str], keys: tuple[str, ...], default: str = "") -> str:
    for key in keys:
        if key in row and row[key] != "":
            return row[key]
    return default


def _to_float(value: str) -> float | None:
    if not value:
        return None
    normalized = value.replace(",", ".").strip()
    try:
        return float(normalized)
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# 1. Survey & Exit Interview Analysis
# ---------------------------------------------------------------------------

_POSITIVE_WORDS = (
    "bagus",
    "baik",
    "puas",
    "nyaman",
    "hebat",
    "mendukung",
    "solid",
    "transparan",
    "adil",
    "senang",
    "positif",
    "mantap",
    "ramah",
    "fleksibel",
    "berkembang",
    "apresiasi",
    "terbantu",
    "good",
    "great",
    "supportive",
    "happy",
)

_NEGATIVE_WORDS = (
    "buruk",
    "kurang",
    "rendah",
    "kecewa",
    "burnout",
    "lelah",
    "stres",
    "toxic",
    "tidak adil",
    "tidak jelas",
    "lambat",
    "resign",
    "keluar",
    "overwork",
    "berat",
    "beban",
    "tertekan",
    "gaji kecil",
    "kecil",
    "stuck",
    "kaku",
    "bad",
    "poor",
    "low",
    "unfair",
)

_THEME_RULES: list[tuple[str, tuple[str, ...]]] = [
    (
        "Kompensasi & Benefit",
        ("gaji", "kompensasi", "tunjangan", "bonus", "benefit", "salary", "upah", "thr", "asuransi"),
    ),
    (
        "Beban Kerja & Burnout",
        ("beban", "burnout", "lembur", "overwork", "lelah", "stres", "jam kerja", "workload", "capek"),
    ),
    (
        "Kepemimpinan & Manajemen",
        ("atasan", "manajer", "manager", "pimpinan", "kepemimpinan", "leader", "manajemen", "arah", "transparan"),
    ),
    (
        "Karier & Pengembangan",
        ("karier", "karir", "promosi", "pelatihan", "training", "belajar", "berkembang", "jenjang", "stuck"),
    ),
    (
        "Budaya & Kolaborasi",
        ("budaya", "tim", "rekan", "kolaborasi", "komunikasi", "culture", "toxic", "solid", "lingkungan"),
    ),
    (
        "Fasilitas & Sistem Kerja",
        ("fasilitas", "kantor", "laptop", "sistem", "tools", "software", "wfh", "hybrid", "remote", "fleksibel"),
    ),
]


def _classify_sentiment(comment: str, score: float | None) -> str:
    lower = comment.lower()
    pos_hits = sum(1 for w in _POSITIVE_WORDS if w in lower)
    neg_hits = sum(1 for w in _NEGATIVE_WORDS if w in lower)

    if score is not None:
        if score >= 4:
            return "positive" if neg_hits <= pos_hits else "neutral"
        if score <= 2:
            return "negative" if pos_hits <= neg_hits else "neutral"

    if neg_hits > pos_hits:
        return "negative"
    if pos_hits > neg_hits:
        return "positive"
    return "neutral"


def _detect_themes(comment: str) -> list[str]:
    lower = comment.lower()
    matched = [name for name, kws in _THEME_RULES if any(kw in lower for kw in kws)]
    return matched or ["Budaya & Kolaborasi"]


def analyze_survey_file(
    db: Session,
    *,
    title: str,
    survey_type: str,
    filename: str,
    content_bytes: bytes,
    actor_id: int,
) -> SurveyAnalysis:
    rows = _read_tabular_rows(filename, content_bytes)
    sentiment_counts = {"positive": 0, "neutral": 0, "negative": 0}
    theme_data: dict[str, dict[str, Any]] = {}
    division_data: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"count": 0, "scores": [], "negative_count": 0}
    )

    for row in rows:
        division = _pick(row, ("divisi", "division", "department", "departemen"), "Umum")
        comment = _pick(row, ("komentar", "comment", "feedback", "alasan", "reason", "catatan"), "")
        score_raw = _pick(row, ("skor", "rating", "score", "nilai"), "")
        score = _to_float(score_raw)

        sentiment = _classify_sentiment(comment, score)
        sentiment_counts[sentiment] += 1

        div_bucket = division_data[division]
        div_bucket["count"] += 1
        if score is not None:
            div_bucket["scores"].append(score)
        if sentiment == "negative":
            div_bucket["negative_count"] += 1

        for theme in _detect_themes(comment):
            bucket = theme_data.setdefault(
                theme,
                {"count": 0, "sentiments": {"positive": 0, "neutral": 0, "negative": 0}, "quotes": []},
            )
            bucket["count"] += 1
            bucket["sentiments"][sentiment] += 1
            if comment and len(bucket["quotes"]) < 3 and comment not in bucket["quotes"]:
                bucket["quotes"].append(comment[:220])

    themes_list: list[dict[str, Any]] = []
    for theme_name, bucket in sorted(theme_data.items(), key=lambda item: item[1]["count"], reverse=True):
        s_counts = bucket["sentiments"]
        dominant = max(s_counts, key=lambda k: s_counts[k])
        themes_list.append(
            {
                "theme": theme_name,
                "count": bucket["count"],
                "sentiment": dominant,
                "sample_quotes": bucket["quotes"],
            }
        )

    division_list: list[dict[str, Any]] = []
    for div_name, bucket in sorted(division_data.items(), key=lambda item: item[0]):
        scores = bucket["scores"]
        avg_score = round(sum(scores) / len(scores), 2) if scores else None
        division_list.append(
            {
                "division": div_name,
                "count": bucket["count"],
                "avg_score": avg_score,
                "negative_count": bucket["negative_count"],
            }
        )

    total = len(rows)
    neg_pct = round((sentiment_counts["negative"] / total) * 100) if total else 0
    pos_pct = round((sentiment_counts["positive"] / total) * 100) if total else 0
    top_theme = themes_list[0]["theme"] if themes_list else "Umum"

    insights: list[str] = []
    if total == 0:
        insights.append("Tidak ada baris respons yang dapat dianalisis. Pastikan format CSV/XLSX sesuai contoh.")
    else:
        insights.append(
            f"Dari {total} respons, {pos_pct}% bersentimen positif dan {neg_pct}% bersentimen negatif."
        )
        if themes_list:
            insights.append(
                f"Tema paling dominan adalah '{top_theme}' ({themes_list[0]['count']} penyebutan)."
            )
        high_neg_divs = [d for d in division_list if d["negative_count"] > 0]
        if high_neg_divs:
            worst = max(high_neg_divs, key=lambda d: d["negative_count"])
            insights.append(
                f"Prioritaskan sesi tindak lanjut di divisi '{worst['division']}' ({worst['negative_count']} respons negatif)."
            )
        insights.append(
            "Susun rencana aksi 30-60-90 hari dengan PIC yang jelas untuk setiap tema bersentimen negatif."
        )

    summary_id = (
        f"Analisis '{title}' ({survey_type}) mencakup {total} respons. "
        f"Sentimen: {sentiment_counts['positive']} positif, {sentiment_counts['neutral']} netral, "
        f"{sentiment_counts['negative']} negatif. Tema utama: {top_theme}."
    )

    report = SurveyAnalysis(
        title=title.strip(),
        survey_type=survey_type,
        original_filename=filename or "survey.csv",
        total_responses=total,
        sentiment_breakdown_json=sentiment_counts,
        themes_json=themes_list,
        division_breakdown_json=division_list,
        actionable_insights_json=insights,
        summary_id=summary_id,
        provider_used="deterministic",
        created_by=actor_id,
    )
    db.add(report)
    db.flush()
    db.add(
        AuditLog(
            actor_id=actor_id,
            action=AuditAction.SURVEY_ANALYZED,
            target_type="survey_analysis",
            target_id=report.id,
            details_json={"title": report.title, "survey_type": survey_type, "total_responses": total},
        )
    )
    db.commit()
    db.refresh(report)
    return report


def export_survey_xlsx(report: SurveyAnalysis) -> bytes:
    wb = Workbook()
    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    # Sheet 1: Ringkasan
    ws_sum = wb.active
    ws_sum.title = "Ringkasan"
    ws_sum.append(["Metrik", "Nilai"])
    for cell in ws_sum[1]:
        cell.fill = header_fill
        cell.font = header_font

    sentiment = report.sentiment_breakdown_json or {}
    ws_sum.append(["Judul Survei", report.title])
    ws_sum.append(["Jenis Survei", report.survey_type])
    ws_sum.append(["Nama File Asli", report.original_filename])
    ws_sum.append(["Total Respons", report.total_responses])
    ws_sum.append(["Sentimen Positif", sentiment.get("positive", 0)])
    ws_sum.append(["Sentimen Netral", sentiment.get("neutral", 0)])
    ws_sum.append(["Sentimen Negatif", sentiment.get("negative", 0)])
    ws_sum.append(["Ringkasan", report.summary_id])
    ws_sum.append([])
    ws_sum.append(["Rekomendasi Tindak Lanjut", ""])
    for insight in report.actionable_insights_json or []:
        ws_sum.append(["•", insight])

    ws_sum.column_dimensions["A"].width = 28
    ws_sum.column_dimensions["B"].width = 80
    for row in ws_sum.iter_rows():
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    # Sheet 2: Tema Utama
    ws_themes = wb.create_sheet("Tema Utama")
    ws_themes.append(["Tema", "Jumlah", "Sentimen Dominan", "Contoh Kutipan"])
    for cell in ws_themes[1]:
        cell.fill = header_fill
        cell.font = header_font
    for t in report.themes_json or []:
        ws_themes.append(
            [
                t.get("theme", ""),
                t.get("count", 0),
                t.get("sentiment", ""),
                " | ".join(t.get("sample_quotes", [])),
            ]
        )
    ws_themes.column_dimensions["A"].width = 28
    ws_themes.column_dimensions["B"].width = 12
    ws_themes.column_dimensions["C"].width = 18
    ws_themes.column_dimensions["D"].width = 70

    # Sheet 3: Per Divisi
    ws_div = wb.create_sheet("Per Divisi")
    ws_div.append(["Divisi", "Jumlah Respons", "Rata-rata Skor", "Respons Negatif"])
    for cell in ws_div[1]:
        cell.fill = header_fill
        cell.font = header_font
    for d in report.division_breakdown_json or []:
        ws_div.append(
            [
                d.get("division", ""),
                d.get("count", 0),
                d.get("avg_score") if d.get("avg_score") is not None else "-",
                d.get("negative_count", 0),
            ]
        )
    ws_div.column_dimensions["A"].width = 24
    ws_div.column_dimensions["B"].width = 18
    ws_div.column_dimensions["C"].width = 18
    ws_div.column_dimensions["D"].width = 18

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# 2. Feedback & OKR Assistant
# ---------------------------------------------------------------------------

_BIAS_WORDS = (
    "malas",
    "bodoh",
    "emosional",
    "baper",
    "keras kepala",
    "tidak becus",
    "selalu salah",
    "agresif",
    "cuek",
    "tidak niat",
)


def detect_feedback_bias(raw_notes: str) -> list[str]:
    lower = (raw_notes or "").lower()
    flagged: list[str] = []
    for phrase in _BIAS_WORDS:
        pattern = r"\b" + re.escape(phrase) + r"\b"
        if re.search(pattern, lower):
            flagged.append(phrase)
    return flagged


def generate_feedback_or_okr(
    db: Session,
    payload: FeedbackAssistIn,
    actor_id: int,
) -> FeedbackReviewDraft:
    bias_flags = detect_feedback_bias(payload.raw_notes)
    dept_label = payload.department or "tim terkait"

    bias_note = ""
    if bias_flags:
        bias_note = (
            f" Catatan: kata subjektif ({', '.join(bias_flags)}) telah diarahkan menjadi "
            "umpan balik berbasis perilaku yang objektif dan dapat ditindaklanjuti."
        )

    if payload.mode == "okr_builder":
        polished_feedback = (
            f"Rancangan OKR untuk {payload.employee_name} ({dept_label}) periode {payload.review_period}. "
            f"Berdasarkan catatan kinerja yang diberikan, fokus utama diarahkan pada peningkatan kualitas "
            f"eksekusi, ketepatan waktu, dan kolaborasi lintas fungsi.{bias_note}"
        )
    else:
        polished_feedback = (
            f"Situation: Selama periode {payload.review_period} di {dept_label}, {payload.employee_name} "
            f"menjalankan tanggung jawab operasional dan kolaborasi proyek sesuai target tim. "
            f"Behavior: Berdasarkan catatan observasi, terdapat area pengembangan yang perlu diperjelas "
            f"melalui indikator kerja yang terukur dan komunikasi dua arah yang konsisten. "
            f"Impact: Perbaikan yang terarah akan membantu menjaga keandalan jadwal, kualitas hasil kerja, "
            f"dan koordinasi antaranggota tim pada periode berikutnya.{bias_note}"
        )

    suggested_okrs = [
        {
            "objective": f"Meningkatkan keandalan eksekusi dan ketepatan waktu di {dept_label}",
            "key_results": [
                "Mencapai tingkat penyelesaian tugas tepat waktu minimal 90% per bulan.",
                "Menurunkan jumlah revisi pekerjaan akibat miskomunikasi sebesar 30%.",
            ],
        },
        {
            "objective": "Memperkuat komunikasi proaktif dan kolaborasi lintas tim",
            "key_results": [
                "Mengirimkan pembaruan progres mingguan secara konsisten setiap Jumat.",
                "Melaksanakan sesi 1-on-1 refleksi dan umpan balik minimal 1 kali setiap 2 minggu.",
            ],
        },
    ]

    draft = FeedbackReviewDraft(
        employee_name=payload.employee_name.strip(),
        department=payload.department.strip() if payload.department else None,
        review_period=payload.review_period.strip(),
        mode=payload.mode,
        raw_notes=payload.raw_notes.strip(),
        polished_feedback_id=polished_feedback,
        bias_flags_json=bias_flags,
        suggested_okrs_json=suggested_okrs,
        provider_used="mock",
        created_by=actor_id,
    )
    db.add(draft)
    db.flush()
    db.add(
        AuditLog(
            actor_id=actor_id,
            action=AuditAction.FEEDBACK_ASSISTED,
            target_type="feedback_review_draft",
            target_id=draft.id,
            details_json={
                "employee_name": draft.employee_name,
                "mode": draft.mode,
                "bias_flags": bias_flags,
            },
        )
    )
    db.commit()
    db.refresh(draft)
    return draft


# ---------------------------------------------------------------------------
# 3. Attendance & Burnout Anomaly Analysis
# ---------------------------------------------------------------------------

_ABSENCE_STATUSES = {"absen", "alpha", "mangkir", "absent"}


def analyze_attendance_file(
    db: Session,
    *,
    title: str,
    period_label: str,
    filename: str,
    content_bytes: bytes,
    actor_id: int,
) -> AttendanceReport:
    rows = _read_tabular_rows(filename, content_bytes)
    stats: dict[str, dict[str, Any]] = {}

    for row in rows:
        name = _pick(row, ("nama", "employee_name", "karyawan", "name"), "").strip()
        if not name:
            continue
        division = _pick(row, ("divisi", "division", "department", "departemen"), "Umum")
        late_min = _to_float(_pick(row, ("telat_menit", "late_minutes", "terlambat_menit"), "0")) or 0.0
        overtime_hrs = _to_float(_pick(row, ("lembur_jam", "overtime_hours", "lembur"), "0")) or 0.0
        status_val = _pick(row, ("status", "kehadiran", "attendance_status"), "").lower()

        bucket = stats.setdefault(
            name,
            {
                "employee_name": name,
                "division": division,
                "late_count": 0,
                "total_overtime_hours": 0.0,
                "absence_days": 0,
            },
        )
        if late_min > 15:
            bucket["late_count"] += 1
        bucket["total_overtime_hours"] += overtime_hrs
        if status_val in _ABSENCE_STATUSES:
            bucket["absence_days"] += 1

    anomalies: list[dict[str, Any]] = []
    for bucket in stats.values():
        flags: list[str] = []
        risk_level: str | None = None
        late_count = int(bucket["late_count"])
        total_ot = round(float(bucket["total_overtime_hours"]), 2)
        absence_days = int(bucket["absence_days"])

        if late_count >= 3:
            flags.append(f"Keterlambatan berulang ({late_count}x > 15 menit)")
            risk_level = risk_level or "medium"
        if total_ot >= 30:
            flags.append(f"Risiko burnout lembur tinggi ({total_ot} jam)")
            risk_level = "high"
        elif total_ot >= 20:
            flags.append(f"Lembur tinggi ({total_ot} jam)")
            risk_level = risk_level or "medium"
        if absence_days >= 3:
            flags.append(f"Ketidakhadiran tinggi ({absence_days} hari)")
            risk_level = "high" if absence_days >= 5 else (risk_level or "medium")

        if flags and risk_level:
            anomalies.append(
                {
                    "employee_name": bucket["employee_name"],
                    "division": bucket["division"],
                    "late_count": late_count,
                    "total_overtime_hours": total_ot,
                    "absence_days": absence_days,
                    "risk_level": risk_level,
                    "flags": flags,
                }
            )

    risk_order = {"high": 0, "medium": 1}
    anomalies.sort(key=lambda item: (risk_order.get(item["risk_level"], 2), item["employee_name"].lower()))

    total_employees = len(stats)
    total_records = len(rows)
    anomalies_count = len(anomalies)
    high_risk_count = sum(1 for a in anomalies if a["risk_level"] == "high")

    summary_id = (
        f"Laporan absensi '{title}' ({period_label}) menganalisis {total_records} catatan dari "
        f"{total_employees} karyawan. Ditemukan {anomalies_count} karyawan dengan anomali "
        f"({high_risk_count} berisiko tinggi)."
    )

    report = AttendanceReport(
        title=title.strip(),
        period_label=period_label.strip(),
        original_filename=filename or "attendance.csv",
        total_employees=total_employees,
        total_records=total_records,
        anomalies_count=anomalies_count,
        high_risk_count=high_risk_count,
        anomalies_json=anomalies,
        summary_id=summary_id,
        created_by=actor_id,
    )
    db.add(report)
    db.flush()
    db.add(
        AuditLog(
            actor_id=actor_id,
            action=AuditAction.ATTENDANCE_ANALYZED,
            target_type="attendance_report",
            target_id=report.id,
            details_json={
                "title": report.title,
                "period_label": period_label,
                "anomalies_count": anomalies_count,
                "high_risk_count": high_risk_count,
            },
        )
    )
    db.commit()
    db.refresh(report)
    if high_risk_count > 0:
        try:
            from app.services.notification_service import dispatch_webhook_event

            dispatch_webhook_event(
                db,
                "burnout_high_risk",
                "Anomali Burnout Risiko Tinggi",
                f"Laporan '{report.title}' ({period_label}) mendeteksi {high_risk_count} karyawan berisiko tinggi.",
                {"report_id": report.id, "high_risk_count": high_risk_count, "period_label": period_label},
            )
        except Exception:  # noqa: BLE001
            pass
    return report
