"""Document text extraction for PDF, DOCX, TXT, and image/scanned CV fallback."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pymupdf as fitz
from docx import Document


@dataclass
class ParseResult:
    text: str
    needs_manual_check: bool
    reason: str | None = None


def _try_local_ocr(file_path: Path) -> str:
    try:
        from rapidocr_onnxruntime import RapidOCR  # type: ignore[import-not-found]

        ocr = RapidOCR()
        result, _ = ocr(str(file_path))
        if not result:
            return ""
        return "\n".join(line[1] for line in result if len(line) > 1)
    except Exception:  # noqa: BLE001
        return ""


def extract_text(file_path: Path, mime_type: str | None = None) -> ParseResult:
    """Extract text from PDF, DOCX, TXT, or images with <150 char OCR fallback."""
    suffix = file_path.suffix.lower()
    text = ""

    if suffix == ".pdf":
        with fitz.open(file_path) as doc:
            text = "\n".join(page.get_text("text") for page in doc).strip()
        if len(text) < 150:
            ocr_text = _try_local_ocr(file_path)
            if len(ocr_text.strip()) >= 150:
                text = ocr_text.strip()
            elif len(text) < 40:
                return ParseResult(
                    text=text,
                    needs_manual_check=True,
                    reason="PDF hasil scan/desain memiliki teks minimal (<150 karakter) dan memerlukan pemeriksaan manual.",
                )
    elif suffix == ".docx":
        doc = Document(str(file_path))
        parts = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text.strip() for cell in row.cells if cell.text.strip()))
        text = "\n".join(parts).strip()
    elif suffix == ".txt":
        text = file_path.read_text(encoding="utf-8", errors="ignore").strip()
    elif suffix in {".jpg", ".jpeg", ".png"}:
        ocr_text = _try_local_ocr(file_path)
        if len(ocr_text.strip()) >= 40:
            text = ocr_text.strip()
        else:
            return ParseResult(
                text=ocr_text.strip(),
                needs_manual_check=True,
                reason="File gambar CV memerlukan OCR/Vision atau pemeriksaan manual.",
            )
    else:
        return ParseResult(
            text="",
            needs_manual_check=True,
            reason=f"Format file tidak didukung: {suffix}",
        )

    if len(text) < 40:
        return ParseResult(
            text=text,
            needs_manual_check=True,
            reason="Dokumen kosong atau bukan CV yang valid (<40 karakter).",
        )

    return ParseResult(text=text, needs_manual_check=False)
