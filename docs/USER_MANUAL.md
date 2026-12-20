# Panduan Pengguna Ringkas (1 Halaman)

**HR Recruitment & Operations Copilot** adalah dashboard internal satu kantor untuk membantu tim HR dan Hiring Manager mengelola rekrutmen, administrasi karyawan, cuti, dan kepatuhan data dalam satu tempat.

## 1. Akses & Login
- **URL Internal**: Buka alamat yang dibagikan tim IT/HR (lokal dev: `http://127.0.0.1:5173`).
- **Peran Pengguna**:
  - **HR Admin**: Akses penuh termasuk Surat HR, Onboarding, Kepatuhan UU PDP, dan Pengaturan.
  - **Hiring Manager**: Akses Lowongan, Policy Copilot, People Analytics (sesuai cakupan), Karyawan, dan Cuti.
- **Keamanan Pertama Kali**: Segera ganti password default lewat **Pengaturan -> Manajemen Akun Pengguna**.
- **Tampilan**: Gunakan tombol bulan/matahari di kanan atas untuk **Dark Mode**. Di layar HP, gunakan tombol menu hamburger di kiri atas.

## 2. Alur Kerja Harian HR Admin
1. **Lowongan & Screening CV**: Buat lowongan, unggah CV (PDF/ZIP), pantau skor berbasis bukti. Gunakan **Blind Mode** agar bias nama/kontak diminimalkan.
2. **Wawancara & Scorecard**: Catat ringkasan wawancara, tinjau draft scorecard, lalu finalisasi (terkunci setelah final).
3. **Penjadwalan & Booking**: Buat slot jadwal, kirim tautan portal booking publik ke kandidat, dan pantau eskalasi otomatis.
4. **Surat HR & Kop Surat**: Isi Profil Perusahaan & logo di **Pengaturan**, lalu terbitkan PDF surat HR resmi (offering, kontrak, referensi).
5. **Onboarding & Karyawan Aktif**: Pantau dokumen onboarding kandidat dan klik **Konversi ke Karyawan Aktif** saat bergabung.
6. **Direktori Karyawan & Reminder PKWT**: Pantau masa kontrak/probation dengan pengingat otomatis H-30 dan H-7.
7. **Cuti, Analytics & Kepatuhan**: Proses persetujuan cuti (kuota 12 hari/tahun), tinjau People Analytics, dan cek Audit Log serta retensi data 90 hari di menu **Kepatuhan**.

## 3. Alur Kerja Harian Hiring Manager
1. Buka **Lowongan** untuk melihat shortlist kandidat yang di-assign ke Anda.
2. Tinjau bukti skor kandidat dan isi/review scorecard wawancara.
3. Buka **Cuti** untuk mengajukan atau memantau status cuti tim.
4. Buka **Karyawan** untuk melihat daftar anggota tim di departemen Anda.
5. Gunakan **Policy Copilot** untuk bertanya seputar kebijakan internal kantor.

## 4. Filter, Ekspor Laporan & Privasi UU PDP
- **Filter Dashboard**: Pilih **Departemen**, **Dari Tanggal**, dan **Sampai Tanggal** di halaman utama; klik **Reset** untuk menghapus filter.
- **Ekspor**: Klik **Ekspor Excel** (`.xlsx`) atau **Ekspor PDF** (`.pdf` berkop surat resmi).
- **Aturan AI & UU PDP**:
  - Sistem **tidak pernah** melakukan auto-reject kandidat; keputusan akhir selalu di tangan HR/Hiring Manager.
  - Data PII kandidat terenkripsi dan hanya dapat dibuka oleh HR Admin yang berwenang.
  - Retensi default file CV & dokumen onboarding adalah **90 hari**.

## 5. Bantuan Cepat
- Lupa password atau butuh akun baru: hubungi **HR Admin** internal kantor.
- Aplikasi tidak bisa dibuka atau gagal ekspor: pastikan terhubung ke LAN/VPN kantor lalu muat ulang halaman (`Ctrl+R`).
