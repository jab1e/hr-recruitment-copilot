"""Helper to generate realistic CV files in various formats for testing."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm

from docx import Document


# ---------------------------------------------------------------------------
# PDF: Indonesian CV (budi) with headings: Pengalaman Kerja, Pendidikan, Keahlian, Proyek
# ---------------------------------------------------------------------------
def make_cv_budi_id_pdf() -> bytes:
    """Return PDF bytes for an Indonesian CV with specified headings."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    y = height - 50
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, "CV BUDI SANTOSO")
    y -= 30
    c.setFont("Helvetica", 11)
    lines = [
        "Alamat: Jl. Contoh No. 123, Jakarta",
        "Telepon: 081234567890",
        "Email: budi.santoso@example.com",
        "",
        "PENGALAMAN KERJA",
        "- Data Analyst, PT Solusi Data (2021 - 2023)",
        "- Analisis data dan membuat dashboard dengan Python, SQL, Tableau",
        "- Membuat laporan bulanan untuk manajemen senior",
        "",
        "PENDIDIKAN",
        "Sarjana Komputer, Universitas Indonesia (2017 - 2021)",
        "IPK: 3.68 / 4.00",
        "",
        "KEAHLIAN",
        "Python, SQL, Pandas, NumPy, Tableau, Docker, Git",
        "",
        "PROYEK",
        "1. Aplikasi Analisis Finansial (Python + Flask)",
        "   - Memproses 5000 data transaksi per hari",
        "   - Dashboard real-time dengan Plotly",
        "2. Sistem Pemetaan Kualitas Udara (Python + Airflow)",
        "   - Integrasi sensor IoT dan scraping data lingkungan",
        "   - Visualisasi data keputusan berbasis GIS",
        "",
        "SABAH BAGI: Bahasa Inggris (fluent), Bahasa Indonesia (native)",
    ]
    for line in lines:
        c.drawString(50, y, line)
        y -= 14
        if y < 50:
            c.showPage()
            y = height - 50
    c.save()
    return buf.getvalue()


# ---------------------------------------------------------------------------
# PDF: English CV (Sari) - general format
# ---------------------------------------------------------------------------
def make_cv_sari_en_pdf() -> bytes:
    """Return PDF bytes for an English CV."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    y = height - 50
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, "CV SARI LESTARI")
    y -= 30
    c.setFont("Helvetica", 11)
    lines = [
        "Address: 456 Example Street, London",
        "Phone: +44 7700 900123",
        "Email: sari.lestari@example.com",
        "",
        "PROFESSIONAL SUMMARY",
        "Detail-oriented professional with 3 years of experience in data analysis and project management.",
        "",
        "EXPERIENCE",
        "Data Analyst – Example Corp (2021 – 2023)",
        "• Analysed large datasets to uncover actionable insights.",
        "• Developed reporting dashboards using Python and matplotlib.",
        "",
        "EDUCATION",
        "MSc in Data Science, University of London (2019 – 2021)",
        "BSc in Mathematics, University of Manchester (2016 – 2019)",
        "",
        "SKILLS",
        "Python, R, SQL, Excel, Tableau, Linux, Git",
        "",
        "LANGUAGES",
        "English (fluent), Indonesian (conversational)",
    ]
    for line in lines:
        c.drawString(50, y, line)
        y -= 14
        if y < 50:
            c.showPage()
            y = height - 50
    c.save()
    return buf.getvalue()


# ---------------------------------------------------------------------------
# PDF: Minimal / canva-scan PDF with <150 characters of extractable text
# (a simple scanned-looking PDF with just a few decorative lines)
# ---------------------------------------------------------------------------
def make_cv_canva_scan_minimal_pdf() -> bytes:
    """Return PDF bytes with <150 chars of extractable text (simulated scan)."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    # Very short extractable text
    c.setFont("Helvetica", 10)
    c.drawString(50, height - 50, "CV SCANANDA minimal")
    c.drawString(50, height - 70, "-----------------------------")
    c.drawString(50, height - 90, "Banyak informasi PII di dalam gambar saja")
    c.drawString(50, height - 110, "tidak ter-extract teks dari PDF ini")
    c.showPage()
    c.save()
    text = buf.getvalue().decode("latin-1")
    # Ensure <150 extractable chars by design
    return buf.getvalue()


# ---------------------------------------------------------------------------
# PDF: Junior Indonesian CV (cv_junior_id.pdf)
# ---------------------------------------------------------------------------
def make_cv_junior_id_pdf() -> bytes:
    """Return PDF bytes for a junior-level Indonesian CV."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    y = height - 50
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, "CV (JUNIOR) - ANONIM")
    y -= 30
    c.setFont("Helvetica", 11)
    lines = [
        "No alamat spesifik",
        "Telepon: 08xx-xxxx-xxxx",
        "Email: anon@contoh.co.id",
        "",
        "PENGALAMAN KERJA",
        "Fresh graduate, praktik di XYZ Startup (Jan 2025 - Feb 2025)",
        "- Bantuan data entry dan laporan harian",
        "- Menggunakan Excel untuk tracking proyek",
        "",
        "PENDIDIKAN",
        "Sarjana Ilmu Data, Universitas Contoh (2021 - 2025)",
        "IPK: 3.30 / 4.00",
        "",
        "KEAHLIAN",
        "Excel, PowerPoint, Bahasa Inggris dasar",
        "",
        "PROYEK AKHIR",
        "Analisis data penjualan bulanan (Python + Pandas)",
        "",
        "SABAH BAGI: Bahasa Indonesia (native), Bahasa Inggris (basic)",
    ]
    for line in lines:
        c.drawString(50, y, line)
        y -= 14
        if y < 50:
            c.showPage()
            y = height - 50
    c.save()
    return buf.getvalue()


# ---------------------------------------------------------------------------
# DOCX: English CV (cv_sari_en.docx)
# ---------------------------------------------------------------------------
def make_cv_sari_en_docx() -> bytes:
    """Return DOCX bytes for an English CV."""
    doc = Document()
    doc.add_heading("CV - SARI LESTARI", level=1)
    doc.add_paragraph("Address: 456 Example Street, London")
    doc.add_paragraph("Phone: +44 7700 900123")
    doc.add_paragraph("Email: sari.lestari@example.com")
    doc.add_paragraph("")
    doc.add_heading("Professional Summary", level=2)
    doc.add_paragraph(
        "Detail-oriented professional with 3 years of experience in data analysis and project management."
    )
    doc.add_heading("Experience", level=2)
    doc.add_paragraph("Data Analyst – Example Corp (2021 – 2023)")
    doc.add_paragraph("• Analysed large datasets to uncover actionable insights.")
    doc.add_paragraph("• Developed reporting dashboards using Python and matplotlib.")
    doc.add_heading("Education", level=2)
    doc.add_paragraph("MSc in Data Science, University of London (2019 – 2021)")
    doc.add_paragraph("BSc in Mathematics, University of Manchester (2016 – 2019)")
    doc.add_heading("Skills", level=2)
    doc.add_paragraph("Python, R, SQL, Excel, Tableau, Linux, Git")
    doc.add_heading("Languages", level=2)
    doc.add_paragraph("English (fluent), Indonesian (conversational)")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Bundle all 4 CV formats into a .zip file
# ---------------------------------------------------------------------------
def bundle_cvs_zip(cv_pdfs: dict[str, bytes] | None = None) -> bytes:
    """Bundle CV files into a .zip archive.

    Args:
        cv_pdfs: dict mapping filename (as stored in zip) to bytes.
                 If None, uses the default 4 CV files.

    Returns:
        ZIP archive bytes containing the CV files.
    """
    if cv_pdfs is None:
        cv_pdfs = {
            "cv_budi_id.pdf": make_cv_budi_id_pdf(),
            "cv_sari_en.docx": make_cv_sari_en_docx(),
            "cv_canva_scan_minimal.pdf": make_cv_canva_scan_minimal_pdf(),
            "cv_junior_id.pdf": make_cv_junior_id_pdf(),
        }

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for fname, data in cv_pdfs.items():
            zf.writestr(fname, data)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Convenience: write all 4 CVs to a directory on disk
# ---------------------------------------------------------------------------
def write_cvs_to_dir(directory: Path | str) -> dict[str, Path]:
    """Write all 4 CV files to *directory* and return {filename: path}.

    Returns:
        dict mapping generated filename to on-disk Path.
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)

    mapping: dict[str, Path] = {}
    mapping["cv_budi_id.pdf"] = directory / "cv_budi_id.pdf"
    mapping["cv_sari_en.docx"] = directory / "cv_sari_en.docx"
    mapping["cv_canva_scan_minimal.pdf"] = directory / "cv_canva_scan_minimal.pdf"
    mapping["cv_junior_id.pdf"] = directory / "cv_junior_id.pdf"

    mapping["cv_budi_id.pdf"].write_bytes(make_cv_budi_id_pdf())
    mapping["cv_sari_en.docx"].write_bytes(make_cv_sari_en_docx())
    mapping["cv_canva_scan_minimal.pdf"].write_bytes(make_cv_canva_scan_minimal_pdf())
    mapping["cv_junior_id.pdf"].write_bytes(make_cv_junior_id_pdf())

    return mapping


# ---------------------------------------------------------------------------
# Main guard: allow running as script to quickly generate test data
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import tempfile
    import os

    tmpdir = tempfile.mkdtemp()
    mapping = write_cvs_to_dir(tmpdir)
    zip_path = Path(tmpdir) / "cvs_test.zip"
    zip_bytes = bundle_cvs_zip()
    zip_path.write_bytes(zip_bytes)
    print(f"CV files written to: {tmpdir}")
    print(f"ZIP archive written to: {zip_path}")
    for fname, p in mapping.items():
        print(f"  {fname}: {p}")