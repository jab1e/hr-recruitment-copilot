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
from app.schemas import CandidateDetailOut, CandidateOut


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

    story.append(Paragraph(f"Panduan Interview: {job.title}", styles["Title"]))
    story.append(Spacer(1, 8))

    identity = candidate.anon_code
    if not blind and candidate.pii and candidate.pii.name:
        identity = f"{candidate.pii.name} ({candidate.anon_code})"
    story.append(Paragraph(f"<b>Kandidat:</b> {identity}", styles["Normal"]))
    story.append(
        Paragraph(
            f"<b>Skor Rubrik:</b> {candidate.weighted_score or 0}% "
            f"({candidate.match_tier or '-'})",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 12))

    if candidate.gap_summary_id:
        story.append(Paragraph("<b>Ringkasan Evaluasi CV</b>", styles["Heading2"]))
        story.append(Paragraph(candidate.gap_summary_id, styles["Normal"]))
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
            story.append(Paragraph(f"{index}. {question}", styles["Normal"]))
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
            story.append(Paragraph(f"{index}. {question}", styles["Normal"]))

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
