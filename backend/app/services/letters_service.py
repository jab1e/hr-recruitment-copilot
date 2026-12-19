"""HR Letter generation and DOCX/PDF export service (Bahasa Indonesia)."""

from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

from docx import Document
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas

from app.models import HRLetter

VALID_LETTER_TYPES = {"offering_letter", "pkwt", "pkwtt", "paklaring"}


def format_idr(amount: int | None) -> str:
    """Format integer amount as Indonesian Rupiah, e.g. Rp 12.000.000."""
    if amount is None:
        return "Rp 0"
    return f"Rp {amount:,}".replace(",", ".")


def generate_letter_number(letter_type: str, seq: int) -> str:
    """Generate a formal Indonesian HR letter number."""
    prefix_map = {
        "offering_letter": "OFF",
        "pkwt": "PKWT",
        "pkwtt": "PKWTT",
        "paklaring": "PKL",
    }
    prefix = prefix_map.get(letter_type, "HR")
    now = datetime.now(timezone.utc)
    return f"{seq:03d}/HRD/{prefix}/{now.month:02d}/{now.year}"


def render_letter_markdown(
    *,
    letter_type: str,
    letter_number: str,
    recipient_name: str,
    position_title: str,
    department: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    salary_idr: int | None = None,
    payload: dict | None = None,
) -> str:
    """Render formal Indonesian HR letter in Markdown."""
    if letter_type not in VALID_LETTER_TYPES:
        raise ValueError(f"Tipe surat tidak valid: {letter_type}")
    if letter_type == "pkwt" and not (end_date and end_date.strip()):
        raise ValueError("Tanggal selesai (end_date) wajib diisi untuk surat PKWT.")

    dept = department or "Umum"
    mulai = start_date or "-"
    selesai = end_date or "-"
    gaji = format_idr(salary_idr)
    extra = payload or {}
    company = extra.get("company_name", "PT Nusantara Talenta Indonesia")
    notes = extra.get("notes", "")
    notes_block = f"\n\n**Catatan Tambahan:**\n{notes}" if notes else ""

    if letter_type == "offering_letter":
        return (
            f"# SURAT PENAWARAN KERJA (OFFERING LETTER)\n"
            f"**Nomor:** {letter_number}\n\n"
            f"Kepada Yth. **{recipient_name}**,\n\n"
            f"Dengan hormat,\n\n"
            f"Sehubungan dengan proses seleksi yang telah Anda ikuti di **{company}**, "
            f"kami dengan senang hati menyampaikan penawaran kerja untuk posisi:\n\n"
            f"- **Jabatan:** {position_title}\n"
            f"- **Departemen:** {dept}\n"
            f"- **Tanggal Mulai:** {mulai}\n"
            f"- **Kompensasi Bulanan:** {gaji}\n\n"
            f"Mohon konfirmasi penerimaan penawaran ini dalam waktu 5 (lima) hari kerja."
            f"{notes_block}\n\n"
            f"Hormat kami,\n\n**Departemen HR — {company}**"
        )

    if letter_type == "pkwt":
        return (
            f"# PERJANJIAN KERJA WAKTU TERTENTU (PKWT)\n"
            f"**Nomor:** {letter_number}\n\n"
            f"Yang bertanda tangan di bawah ini:\n"
            f"1. **Pihak Pertama:** {company} (diwakili oleh Departemen HR)\n"
            f"2. **Pihak Kedua:** {recipient_name}\n\n"
            f"Sepakat untuk mengikatkan diri dalam Perjanjian Kerja Waktu Tertentu dengan ketentuan:\n\n"
            f"- **Jabatan:** {position_title}\n"
            f"- **Departemen:** {dept}\n"
            f"- **Tanggal Mulai:** {mulai}\n"
            f"- **Tanggal Berakhir:** {selesai}\n"
            f"- **Gaji Pokok Bulanan:** {gaji}\n\n"
            f"Perjanjian ini berlaku sesuai peraturan ketenagakerjaan yang berlaku di Republik Indonesia."
            f"{notes_block}\n\n"
            f"**Pihak Pertama ({company})** &nbsp;&nbsp;&nbsp;&nbsp; **Pihak Kedua ({recipient_name})**"
        )

    if letter_type == "pkwtt":
        return (
            f"# PERJANJIAN KERJA WAKTU TIDAK TERTENTU (PKWTT)\n"
            f"**Nomor:** {letter_number}\n\n"
            f"Yang bertanda tangan di bawah ini:\n"
            f"1. **Pihak Pertama:** {company} (diwakili oleh Departemen HR)\n"
            f"2. **Pihak Kedua:** {recipient_name}\n\n"
            f"Sepakat untuk menjalin hubungan kerja tetap (PKWTT) dengan ketentuan:\n\n"
            f"- **Jabatan:** {position_title}\n"
            f"- **Departemen:** {dept}\n"
            f"- **Tanggal Mulai:** {mulai}\n"
            f"- **Gaji Pokok Bulanan:** {gaji}\n\n"
            f"Karyawan wajib mematuhi Peraturan Perusahaan yang berlaku."
            f"{notes_block}\n\n"
            f"**Pihak Pertama ({company})** &nbsp;&nbsp;&nbsp;&nbsp; **Pihak Kedua ({recipient_name})**"
        )

    # paklaring
    return (
        f"# SURAT KETERANGAN PENGALAMAN KERJA (PAKLARING)\n"
        f"**Nomor:** {letter_number}\n\n"
        f"Yang bertanda tangan di bawah ini, Departemen HR **{company}**, menerangkan bahwa:\n\n"
        f"- **Nama:** {recipient_name}\n"
        f"- **Jabatan Terakhir:** {position_title}\n"
        f"- **Departemen:** {dept}\n"
        f"- **Masa Kerja:** {mulai} s.d. {selesai}\n\n"
        f"Yang bersangkutan telah bekerja dengan baik dan penuh dedikasi selama bertugas di perusahaan kami. "
        f"Surat keterangan ini dibuat untuk dipergunakan sebagaimana mestinya."
        f"{notes_block}\n\n"
        f"Hormat kami,\n\n**Departemen HR — {company}**"
    )


def export_letter_docx(letter: HRLetter) -> bytes:
    """Export an HRLetter to a valid .docx binary."""
    doc = Document()
    for raw_line in letter.rendered_markdown.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        clean = line.replace("**", "").replace("&nbsp;", " ")
        if line.startswith("# "):
            doc.add_heading(clean[2:].strip(), level=1)
        elif line.startswith("- "):
            doc.add_paragraph(clean[2:].strip(), style="List Bullet")
        else:
            doc.add_paragraph(clean)

    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def export_letter_pdf(
    letter: HRLetter,
    company_profile: dict | None = None,
    logo_path: Path | None = None,
) -> bytes:
    """Export an HRLetter to a valid .pdf binary using reportlab with official letterhead."""
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    margin_x = 2 * cm
    y = height - 1.8 * cm

    profile = company_profile or {}
    company_name = str(profile.get("company_name") or "").strip()
    if company_name or (logo_path and logo_path.exists()):
        text_x = margin_x
        if logo_path and logo_path.exists():
            try:
                c.drawImage(
                    str(logo_path),
                    margin_x,
                    y - 1.2 * cm,
                    width=1.4 * cm,
                    height=1.4 * cm,
                    preserveAspectRatio=True,
                    mask="auto",
                )
                text_x = margin_x + 1.8 * cm
            except Exception:  # noqa: BLE001
                text_x = margin_x
        c.setFont("Helvetica-Bold", 13)
        c.drawString(text_x, y, company_name or "Perusahaan")
        contact_parts = [
            str(profile.get("company_address") or "").strip(),
            str(profile.get("company_phone") or "").strip(),
            str(profile.get("company_email") or "").strip(),
            str(profile.get("company_website") or "").strip(),
        ]
        contact_line = " | ".join(p for p in contact_parts if p)
        if contact_line:
            c.setFont("Helvetica", 8.5)
            c.drawString(text_x, y - 13, contact_line[:110])
        y -= 1.5 * cm
        c.setLineWidth(1)
        c.line(margin_x, y, width - margin_x, y)
        y -= 0.8 * cm

    for raw_line in letter.rendered_markdown.splitlines():
        clean = raw_line.strip().replace("**", "").replace("&nbsp;", " ")
        if not clean:
            y -= 8
            continue
        if y < 2.5 * cm:
            c.showPage()
            y = height - 2 * cm
        if clean.startswith("# "):
            c.setFont("Helvetica-Bold", 13)
            c.drawString(margin_x, y, clean[2:].strip()[:90])
            y -= 20
        else:
            c.setFont("Helvetica", 10)
            text = clean
            while len(text) > 90:
                c.drawString(margin_x, y, text[:90])
                text = text[90:]
                y -= 14
                if y < 2.5 * cm:
                    c.showPage()
                    y = height - 2 * cm
                    c.setFont("Helvetica", 10)
            c.drawString(margin_x, y, text)
            y -= 14

    signer_name = str(profile.get("hr_signer_name") or "").strip()
    signer_title = str(profile.get("hr_signer_title") or "").strip()
    if signer_name or signer_title:
        y -= 24
        if y < 3 * cm:
            c.showPage()
            y = height - 2.5 * cm
        if signer_name:
            c.setFont("Helvetica-Bold", 10)
            c.drawString(margin_x, y, signer_name)
            y -= 13
        if signer_title:
            c.setFont("Helvetica", 9.5)
            c.drawString(margin_x, y, signer_title)

    c.save()
    return buf.getvalue()
