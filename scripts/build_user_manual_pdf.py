"""Generate a crisp 1-page A4 User Manual PDF for HR Admin and Hiring Manager."""

from __future__ import annotations

import argparse
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def build_user_manual_pdf(output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=10 * mm,
        bottomMargin=10 * mm,
        title="Panduan Pengguna HR Recruitment & Operations Copilot",
    )

    styles = getSampleStyleSheet()
    banner_title = ParagraphStyle(
        "BannerTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=18,
        textColor=colors.white,
        spaceAfter=2,
    )
    banner_sub = ParagraphStyle(
        "BannerSub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#E0E7FF"),
    )
    section_title = ParagraphStyle(
        "SectionTitle",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=9.5,
        leading=12,
        textColor=colors.HexColor("#1E3A8A"),
        spaceAfter=3,
    )
    body = ParagraphStyle(
        "BodyCompact",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=10.8,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=2.5,
    )
    footer_style = ParagraphStyle(
        "FooterStyle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7,
        leading=9,
        textColor=colors.HexColor("#64748B"),
        alignment=1,
    )

    story = []

    banner = Table(
        [
            [
                Paragraph("HR Recruitment & Operations Copilot", banner_title),
            ],
            [
                Paragraph(
                    "Panduan Pengguna Ringkas (1 Halaman) - Tim HR Admin & Hiring Manager",
                    banner_sub,
                ),
            ],
        ],
        colWidths=[186 * mm],
    )
    banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#1E3A8A")),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, 0), 9),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 1),
                ("TOPPADDING", (0, 1), (-1, 1), 0),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 8),
            ]
        )
    )
    story.append(banner)
    story.append(Spacer(1, 5 * mm))

    def card(title: str, items: list[str]) -> Table:
        content = [Paragraph(title, section_title)]
        for item in items:
            content.append(Paragraph(item, body))
        tbl = Table([[content]], colWidths=[90 * mm])
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                    ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
                    ("LINEABOVE", (0, 0), (-1, 0), 2, colors.HexColor("#4F46E5")),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        return tbl

    left_col = [
        card(
            "1. Akses, Login & Tampilan",
            [
                "<b>URL Internal:</b> Gunakan alamat yang dibagikan tim IT/HR (lokal dev: http://127.0.0.1:5173).",
                "<b>Peran HR Admin:</b> Akses penuh termasuk Surat HR, Onboarding, Kepatuhan, dan Pengaturan.",
                "<b>Peran Hiring Manager:</b> Akses Lowongan, Policy Copilot, People Analytics, Karyawan, dan Cuti.",
                "<b>Keamanan Awal:</b> Ganti password default di <b>Pengaturan -> Manajemen Akun Pengguna</b>.",
                "<b>Dark Mode & Mobile:</b> Klik ikon bulan/matahari di kanan atas. Pada layar HP, klik tombol menu di kiri atas.",
            ],
        ),
        Spacer(1, 4 * mm),
        card(
            "2. Alur Kerja Hiring Manager",
            [
                "<b>Shortlist Lowongan:</b> Tinjau kandidat yang di-assign beserta bukti skor dari CV.",
                "<b>Scorecard Wawancara:</b> Isi dan tinjau penilaian terstruktur sesuai rubrik posisi.",
                "<b>Cuti Tim:</b> Ajukan atau pantau status persetujuan cuti anggota tim.",
                "<b>Direktori Karyawan:</b> Lihat data karyawan aktif sesuai cakupan departemen Anda.",
                "<b>Policy Copilot:</b> Ajukan pertanyaan kebijakan HR internal kapan saja.",
            ],
        ),
        Spacer(1, 4 * mm),
        card(
            "3. Bantuan & Eskalasi Cepat",
            [
                "<b>Lupa Password / Akun Baru:</b> Hubungi HR Admin internal kantor.",
                "<b>Gagal Akses / Ekspor:</b> Pastikan terhubung ke jaringan LAN/VPN kantor, lalu tekan Ctrl+R.",
                "<b>Backup Data:</b> Dikelola terjadwal oleh tim IT/HR lewat skrip backup harian.",
            ],
        ),
    ]

    right_col = [
        card(
            "4. Alur Kerja Harian HR Admin",
            [
                "<b>Lowongan & CV Screening:</b> Buat lowongan, unggah CV (PDF/ZIP), pantau skor berbasis bukti dengan <b>Blind Mode</b>.",
                "<b>Wawancara & Scorecard:</b> Catat ringkasan, review draft scorecard, lalu finalisasi (terkunci permanen).",
                "<b>Penjadwalan:</b> Kelola slot jadwal, kirim link booking publik, dan pantau eskalasi otomatis.",
                "<b>Surat HR & Kop Surat:</b> Lengkapi Profil Perusahaan & logo di Pengaturan sebelum cetak PDF surat resmi.",
                "<b>Onboarding -> Karyawan:</b> Verifikasi berkas lalu klik <b>Konversi ke Karyawan Aktif</b> saat bergabung.",
                "<b>Reminder PKWT & Cuti:</b> Pantau jatuh tempo kontrak H-30/H-7 dan proses kuota cuti 12 hari/tahun.",
                "<b>People Analytics & Kepatuhan:</b> Tinjau survei/anomali absensi, Audit Log, dan retensi data 90 hari.",
            ],
        ),
        Spacer(1, 4 * mm),
        card(
            "5. Filter, Ekspor & Privasi UU PDP",
            [
                "<b>Filter Dashboard:</b> Pilih Departemen, Dari Tanggal, dan Sampai Tanggal; klik Reset untuk menghapus filter.",
                "<b>Ekspor Laporan:</b> Klik <b>Ekspor Excel</b> (.xlsx) atau <b>Ekspor PDF</b> (.pdf berkop resmi).",
                "<b>Tanpa Auto-Reject:</b> AI hanya memberi rekomendasi berbasis bukti; keputusan akhir tetap di manusia.",
                "<b>Enkripsi PII:</b> Identitas pribadi kandidat terenkripsi dan hanya dapat dibuka oleh HR Admin.",
                "<b>Retensi 90 Hari:</b> File CV dan dokumen onboarding melewati masa retensi dapat dipurge di menu Kepatuhan.",
            ],
        ),
    ]

    grid = Table([[left_col, Spacer(6 * mm, 1), right_col]], colWidths=[90 * mm, 6 * mm, 90 * mm])
    grid.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    story.append(grid)
    story.append(Spacer(1, 6 * mm))
    story.append(
        Paragraph(
            "Internal Office Quick Reference - HR Recruitment & Operations Copilot (dokumen sumber: docs/USER_MANUAL.md)",
            footer_style,
        )
    )

    doc.build(story)
    return output_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bangun PDF Panduan Pengguna 1 Halaman.")
    parser.add_argument(
        "--output",
        default=str(Path(__file__).resolve().parents[1] / "docs" / "USER_MANUAL_HR_COPILOT.pdf"),
        help="Path output PDF",
    )
    args = parser.parse_args(argv)
    out = build_user_manual_pdf(Path(args.output))
    print(f"PDF dibuat: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
