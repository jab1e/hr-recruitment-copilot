"""Ekspor shortlist Excel, panduan interview, dan scorecard PDF."""

from __future__ import annotations

import html
import io
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from app.models import Interview, Job, Rubric, Scorecard
from app.schemas import CandidateDetailOut, CandidateOut, DashboardOverviewOut


def _safe_excel_value(value: Any) -> Any:
    """Neutralize spreadsheet formula injection prefixes on dynamic strings."""
    if isinstance(value, str) and value:
        if value[0] in ("=", "+", "@", "\t", "\r") or (value[0] == "-" and len(value) > 1):
            return "'" + value
    return value


def export_executive_overview_xlsx(overview: DashboardOverviewOut, generated_by: str) -> bytes:
    """Buat laporan eksekutif HR bulanan dalam format Excel (.xlsx)."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Ringkasan Eksekutif"

    filters = overview.applied_filters or {}
    ws.append(["Laporan Eksekutif HR & Rekrutmen"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append(["Dibuat oleh", _safe_excel_value(generated_by)])
    ws.append(["Filter Departemen", _safe_excel_value(filters.get("department") or "Semua Departemen")])
    ws.append(["Filter Dari Tanggal", _safe_excel_value(filters.get("date_from") or "-")])
    ws.append(["Filter Sampai Tanggal", _safe_excel_value(filters.get("date_to") or "-")])
    ws.append([])
    ws.append(["Metrik", "Nilai"])
    for cell in ws[ws.max_row]:
        cell.font = Font(bold=True)

    rows = [
        ("Lowongan Aktif", overview.open_jobs),
        ("Total Lowongan", overview.total_jobs),
        ("Total Kandidat", overview.total_candidates),
        ("Total Interview", overview.total_interviews),
        ("Scorecard Final", overview.finalized_scorecards),
        ("Undangan Jadwal Aktif", overview.active_invites),
        ("Undangan Eskalasi HR", overview.escalated_invites),
        ("Surat HR", overview.total_letters),
        ("Dokumen Kebijakan", overview.total_policy_docs),
        ("Onboarding Aktif", overview.onboarding_active),
        ("Onboarding Selesai", overview.onboarding_completed),
        ("Anomali Burnout Risiko Tinggi", overview.high_risk_attendance_anomalies),
    ]
    for label, val in rows:
        ws.append([label, val])

    ws2 = wb.create_sheet(title="Funnel & Match Tier")
    ws2.append(["Tahap Pipeline", "Jumlah Kandidat", "Persentase (%)"])
    for cell in ws2[1]:
        cell.font = Font(bold=True)
    total = overview.total_candidates or 0
    for stage, count in (overview.pipeline_funnel or {}).items():
        pct = round((count / total) * 100, 1) if total > 0 else 0.0
        ws2.append([stage, count, pct])

    ws2.append([])
    ws2.append(["Match Tier", "Jumlah Kandidat"])
    for cell in ws2[ws2.max_row]:
        cell.font = Font(bold=True)
    for tier, count in (overview.match_tiers or {}).items():
        ws2.append([tier, count])

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def export_executive_overview_pdf(
    overview: DashboardOverviewOut,
    generated_by: str,
    company_profile: dict | None = None,
    logo_path: Any = None,
) -> bytes:
    """Buat laporan eksekutif HR bulanan dalam format PDF (A4) dengan kop surat resmi."""
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        title="Laporan Eksekutif HR & Rekrutmen",
    )
    styles = getSampleStyleSheet()
    story: list[Any] = []

    profile = company_profile or {}
    company_name = str(profile.get("company_name") or "").strip()
    if logo_path is not None and hasattr(logo_path, "exists") and logo_path.exists():
        try:
            from reportlab.platypus import Image as RLImage

            story.append(RLImage(str(logo_path), width=42, height=42))
        except Exception:  # noqa: BLE001
            pass
    if company_name:
        story.append(Paragraph(f"<b>{html.escape(company_name)}</b>", styles["Heading2"]))
        contact_parts = [
            str(profile.get("company_address") or "").strip(),
            str(profile.get("company_phone") or "").strip(),
            str(profile.get("company_email") or "").strip(),
        ]
        contact_line = " | ".join(p for p in contact_parts if p)
        if contact_line:
            story.append(Paragraph(html.escape(contact_line), styles["Normal"]))
        story.append(Spacer(1, 6))

    filters = overview.applied_filters or {}
    story.append(Paragraph("Laporan Eksekutif HR &amp; Rekrutmen", styles["Title"]))
    story.append(Spacer(1, 8))
    story.append(Paragraph(f"<b>Dibuat oleh:</b> {html.escape(generated_by)}", styles["Normal"]))
    story.append(
        Paragraph(
            f"<b>Departemen:</b> {html.escape(filters.get('department') or 'Semua Departemen')} "
            f"| <b>Periode:</b> {html.escape(filters.get('date_from') or '-')} s/d {html.escape(filters.get('date_to') or '-')}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 12))

    story.append(Paragraph("<b>Ringkasan KPI</b>", styles["Heading2"]))
    kpis = [
        f"Lowongan Aktif: {overview.open_jobs} / {overview.total_jobs}",
        f"Total Kandidat: {overview.total_candidates}",
        f"Total Interview: {overview.total_interviews} (Scorecard Final: {overview.finalized_scorecards})",
        f"Undangan Aktif: {overview.active_invites} | Eskalasi HR: {overview.escalated_invites}",
        f"Surat HR: {overview.total_letters} | Dokumen Kebijakan: {overview.total_policy_docs}",
        f"Onboarding Aktif: {overview.onboarding_active} | Selesai: {overview.onboarding_completed}",
        f"Anomali Burnout Risiko Tinggi: {overview.high_risk_attendance_anomalies}",
    ]
    for line in kpis:
        story.append(Paragraph(f"&bull; {line}", styles["Normal"]))
    story.append(Spacer(1, 10))

    story.append(Paragraph("<b>Funnel Konversi Pipeline</b>", styles["Heading2"]))
    total = overview.total_candidates or 0
    for stage, count in (overview.pipeline_funnel or {}).items():
        pct = round((count / total) * 100, 1) if total > 0 else 0.0
        story.append(Paragraph(f"&bull; {html.escape(stage)}: {count} kandidat ({pct}%)", styles["Normal"]))
    story.append(Spacer(1, 10))

    story.append(Paragraph("<b>Distribusi Match Tier</b>", styles["Heading2"]))
    for tier, count in (overview.match_tiers or {}).items():
        story.append(Paragraph(f"&bull; {html.escape(tier)}: {count} kandidat", styles["Normal"]))

    signer_name = str(profile.get("hr_signer_name") or "").strip()
    signer_title = str(profile.get("hr_signer_title") or "").strip()
    if signer_name or signer_title:
        story.append(Spacer(1, 18))
        if signer_name:
            story.append(Paragraph(f"<b>{html.escape(signer_name)}</b>", styles["Normal"]))
        if signer_title:
            story.append(Paragraph(html.escape(signer_title), styles["Normal"]))

    document.build(story)
    return buffer.getvalue()


def export_shortlist_xlsx(
    job: Job,
    candidates: list[CandidateOut],
    blind: bool,
) -> bytes:
    """Buat workbook shortlist tanpa kolom PII saat blind=True."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Shortlist Kandidat"

    headers = ["Kode Anonim"]
    if not blind:
        headers.extend(["Nama", "Email", "Telepon"])
    headers.extend(["Tahap", "Skor (%)", "Tier Kecocokan", "Vote HM (Ya/Mungkin/Tidak)", "Ringkasan"])

    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)

    for candidate in candidates:
        votes = candidate.hm_vote_summary or {}
        vote_str = (
            f"{votes.get('yes', 0)}/"
            f"{votes.get('maybe', 0)}/"
            f"{votes.get('no', 0)}"
        )
        row: list[Any] = [candidate.anon_code]
        if not blind:
            pii = candidate.pii
            row.extend(
                [
                    pii.name if pii and pii.name else "-",
                    pii.email if pii and pii.email else "-",
                    pii.phone if pii and pii.phone else "-",
                ]
            )
        row.extend(
            [
                candidate.stage,
                candidate.weighted_score
                if candidate.weighted_score is not None
                else 0,
                candidate.match_tier or "-",
                vote_str,
                candidate.gap_summary_id or "-",
            ]
        )
        ws.append(row)

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def export_interview_guide_pdf(
    job: Job,
    rubric: Rubric | None,
    candidate: CandidateDetailOut,
    blind: bool,
) -> bytes:
    """Buat PDF panduan interview berbahasa Indonesia."""
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        title=f"Panduan Interview - {candidate.anon_code}",
    )
    styles = getSampleStyleSheet()
    story: list[Any] = []

    story.append(Paragraph(f"Panduan Interview: {html.escape(str(job.title))}", styles["Title"]))
    story.append(Spacer(1, 8))

    identity = candidate.anon_code
    if not blind and candidate.pii and candidate.pii.name:
        identity = f"{candidate.pii.name} ({candidate.anon_code})"
    story.append(Paragraph(f"<b>Kandidat:</b> {html.escape(str(identity))}", styles["Normal"]))
    story.append(
        Paragraph(
            f"<b>Skor Rubrik:</b> {candidate.weighted_score or 0}% "
            f"({html.escape(str(candidate.match_tier or '-'))})",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 12))

    if candidate.gap_summary_id:
        story.append(Paragraph("<b>Ringkasan Evaluasi CV</b>", styles["Heading2"]))
        story.append(Paragraph(html.escape(str(candidate.gap_summary_id)), styles["Normal"]))
        story.append(Spacer(1, 10))

    if candidate.screening and candidate.screening.suggested_questions_json:
        story.append(
            Paragraph(
                "<b>Pertanyaan Klarifikasi Khusus Kandidat</b>",
                styles["Heading2"],
            )
        )
        for index, question in enumerate(
            candidate.screening.suggested_questions_json,
            start=1,
        ):
            story.append(Paragraph(f"{index}. {html.escape(str(question))}", styles["Normal"]))
        story.append(Spacer(1, 10))

    if rubric and rubric.interview_questions_json:
        story.append(
            Paragraph("<b>Pertanyaan Inti Rubrik (STAR)</b>", styles["Heading2"])
        )
        for index, item in enumerate(rubric.interview_questions_json, start=1):
            question = (
                item.get("question", "")
                if isinstance(item, dict)
                else str(item)
            )
            story.append(Paragraph(f"{index}. {html.escape(str(question))}", styles["Normal"]))

    document.build(story)
    return buffer.getvalue()


def _pdf_text(value: Any) -> str:
    """Escape teks sebelum dimasukkan ke Paragraph ReportLab."""
    escaped = html.escape(str(value or ""), quote=False)
    return escaped.replace("\n", "<br/>")


def _recommendation_label(value: str | None) -> str:
    labels = {
        "strong_hire": "Sangat Direkomendasikan",
        "hire": "Direkomendasikan",
        "consider": "Perlu Dipertimbangkan",
        "do_not_proceed": "Tidak Direkomendasikan untuk Dilanjutkan",
    }
    return labels.get(value or "", "Belum Ditentukan")


def export_scorecard_pdf(
    job: Job,
    interview: Interview,
    scorecard: Scorecard,
    candidate_label: str,
) -> bytes:
    """Buat PDF scorecard interview dalam Bahasa Indonesia."""
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        title=f"Scorecard Interview - {candidate_label}",
    )
    styles = getSampleStyleSheet()
    story: list[Any] = []

    story.append(Paragraph("Scorecard Interview", styles["Title"]))
    story.append(Spacer(1, 8))
    story.append(Paragraph(f"<b>Posisi:</b> {_pdf_text(job.title)}", styles["Normal"]))
    story.append(
        Paragraph(f"<b>Kandidat:</b> {_pdf_text(candidate_label)}", styles["Normal"])
    )

    if interview.scheduled_at:
        scheduled_at = interview.scheduled_at.strftime("%d/%m/%Y %H:%M")
        story.append(
            Paragraph(f"<b>Jadwal Interview:</b> {scheduled_at}", styles["Normal"])
        )

    story.append(
        Paragraph(
            f"<b>Skor Keseluruhan:</b> "
            f"{scorecard.overall_score if scorecard.overall_score is not None else 0}%"
            f"<br/><b>Rekomendasi:</b> "
            f"{_recommendation_label(scorecard.recommendation)}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 12))

    rubric_by_id: dict[str, dict[str, Any]] = {}
    rubric = scorecard.rubric
    if rubric:
        for category, criteria in (
            ("must_have", rubric.must_haves_json or []),
            ("nice_to_have", rubric.nice_to_haves_json or []),
        ):
            for criterion in criteria:
                if isinstance(criterion, dict):
                    rubric_by_id[str(criterion.get("id", ""))] = {
                        **criterion,
                        "category": category,
                    }

    raw_scores = scorecard.scores_json or []
    if isinstance(raw_scores, dict):
        raw_scores = raw_scores.get("criteria_scores", [])
    if not isinstance(raw_scores, list):
        raw_scores = []

    story.append(Paragraph("<b>Rincian Penilaian</b>", styles["Heading2"]))
    if raw_scores:
        for item in raw_scores:
            if not isinstance(item, dict):
                continue
            criterion_id = str(item.get("criterion_id", ""))
            rubric_item = rubric_by_id.get(criterion_id, {})
            label = item.get("label") or rubric_item.get("label") or criterion_id
            category_value = item.get("category") or rubric_item.get("category")
            category_label = (
                "Wajib"
                if category_value == "must_have"
                else "Nilai Tambah"
                if category_value == "nice_to_have"
                else "Kriteria"
            )
            story.append(
                Paragraph(
                    f"<b>{_pdf_text(label)} ({category_label})</b>"
                    f"<br/>Skor: {_pdf_text(item.get('score', '-'))}/5",
                    styles["Normal"],
                )
            )
            quote = item.get("evidence_quote")
            if quote:
                story.append(
                    Paragraph(
                        f"Bukti: “{_pdf_text(quote)}”",
                        styles["Normal"],
                    )
                )
            if item.get("notes_id"):
                story.append(
                    Paragraph(
                        f"Referensi catatan: {_pdf_text(item['notes_id'])}",
                        styles["Normal"],
                    )
                )
            story.append(Spacer(1, 6))
    else:
        story.append(
            Paragraph("Belum ada rincian penilaian.", styles["Normal"])
        )

    if scorecard.overall_notes:
        story.append(Spacer(1, 6))
        story.append(Paragraph("<b>Catatan Keseluruhan</b>", styles["Heading2"]))
        story.append(
            Paragraph(_pdf_text(scorecard.overall_notes), styles["Normal"])
        )

    if scorecard.strengths_json:
        story.append(Spacer(1, 6))
        story.append(Paragraph("<b>Kekuatan</b>", styles["Heading2"]))
        for strength in scorecard.strengths_json:
            story.append(Paragraph(f"• {_pdf_text(strength)}", styles["Normal"]))

    if scorecard.red_flags_json:
        story.append(Spacer(1, 6))
        story.append(
            Paragraph("<b>Hal yang Perlu Diperhatikan</b>", styles["Heading2"])
        )
        for red_flag in scorecard.red_flags_json:
            story.append(Paragraph(f"• {_pdf_text(red_flag)}", styles["Normal"]))

    if scorecard.feedback_email_draft:
        story.append(Spacer(1, 6))
        story.append(
            Paragraph(
                "<b>Draf Email Umpan Balik Kandidat</b>",
                styles["Heading2"],
            )
        )
        story.append(
            Paragraph(
                _pdf_text(scorecard.feedback_email_draft),
                styles["Normal"],
            )
        )

    document.build(story)
    return buffer.getvalue()
