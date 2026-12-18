import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Download, Eye, FileText, Plus, X } from "lucide-react";
import { apiFetch, downloadBlob } from "../api/client";
import type { CandidateDetail, HRLetterCreate, HRLetterOut, HRLetterType } from "../types";

const LETTER_TYPE_LABELS: Record<HRLetterType, string> = {
  offering_letter: "Offering Letter",
  pkwt: "PKWT (Kontrak)",
  pkwtt: "PKWTT (Karyawan Tetap)",
  paklaring: "Paklaring (Surat Keterangan Kerja)",
};

function formatRupiah(amount: number | null): string {
  if (amount === null || amount === undefined) return "-";
  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    maximumFractionDigits: 0,
  }).format(amount);
}

export function LettersPage() {
  const [searchParams] = useSearchParams();
  const initialCandidateId = searchParams.get("candidate_id");

  const [letters, setLetters] = useState<HRLetterOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [previewLetter, setPreviewLetter] = useState<HRLetterOut | null>(null);

  const [letterType, setLetterType] = useState<HRLetterType>("offering_letter");
  const [candidateId, setCandidateId] = useState<string>(initialCandidateId || "");
  const [recipientName, setRecipientName] = useState("");
  const [positionTitle, setPositionTitle] = useState("");
  const [department, setDepartment] = useState("");
  const [salaryIdr, setSalaryIdr] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");

  async function loadLetters() {
    setLoading(true);
    try {
      const data = await apiFetch<HRLetterOut[]>("/letters");
      setLetters(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal memuat daftar surat HR.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadLetters();
  }, []);

  useEffect(() => {
    if (!initialCandidateId) return;
    let active = true;
    (async () => {
      try {
        const cand = await apiFetch<CandidateDetail>(`/candidates/${initialCandidateId}`);
        if (!active) return;
        if (cand.pii?.name) {
          setRecipientName(cand.pii.name);
        }
      } catch {
        // Biarkan form tetap dapat diisi manual jika prefill gagal
      }
    })();
    return () => {
      active = false;
    };
  }, [initialCandidateId]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccessMsg(null);

    if (letterType === "pkwt" && !endDate.trim()) {
      setError("Tanggal selesai wajib diisi untuk surat PKWT.");
      return;
    }

    const payload: HRLetterCreate = {
      letter_type: letterType,
      candidate_id: candidateId.trim() ? Number(candidateId.trim()) : null,
      recipient_name: recipientName.trim() || null,
      position_title: positionTitle.trim() || null,
      department: department.trim() || null,
      salary_idr: salaryIdr.trim() ? Number(salaryIdr.trim()) : null,
      start_date: startDate.trim() || null,
      end_date: endDate.trim() || null,
    };

    setSubmitting(true);
    try {
      const created = await apiFetch<HRLetterOut>("/letters", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setLetters((prev) => [created, ...prev]);
      setSuccessMsg(`Surat ${created.letter_number} berhasil dibuat.`);
      setRecipientName("");
      setPositionTitle("");
      setDepartment("");
      setSalaryIdr("");
      setStartDate("");
      setEndDate("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal membuat surat HR.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
            <FileText className="w-6 h-6 text-indigo-600" />
            Generator Surat HR
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Buat dan unduh surat resmi HR (Offering Letter, PKWT, PKWTT, dan Paklaring) dalam format .docx dan .pdf.
          </p>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-sm text-red-700">
          {error}
        </div>
      )}
      {successMsg && (
        <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-sm text-emerald-700">
          {successMsg}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <form
          onSubmit={handleSubmit}
          className="bg-white rounded-xl border border-slate-200 p-5 space-y-4 lg:col-span-1 h-fit"
        >
          <h2 className="text-base font-semibold text-slate-900 flex items-center gap-1.5">
            <Plus className="w-4 h-4 text-indigo-600" />
            Buat Surat Baru
          </h2>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Jenis Surat</label>
            <select
              value={letterType}
              onChange={(e) => setLetterType(e.target.value as HRLetterType)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              {Object.entries(LETTER_TYPE_LABELS).map(([val, label]) => (
                <option key={val} value={val}>
                  {label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              ID Kandidat (Opsional, untuk auto-prefill)
            </label>
            <input
              type="number"
              value={candidateId}
              onChange={(e) => setCandidateId(e.target.value)}
              placeholder="Contoh: 12"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Nama Penerima</label>
            <input
              type="text"
              value={recipientName}
              onChange={(e) => setRecipientName(e.target.value)}
              placeholder="Nama lengkap karyawan / kandidat"
              required={!candidateId.trim()}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Jabatan / Posisi</label>
            <input
              type="text"
              value={positionTitle}
              onChange={(e) => setPositionTitle(e.target.value)}
              placeholder="Contoh: Senior Backend Engineer"
              required={!candidateId.trim()}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Departemen (Opsional)</label>
            <input
              type="text"
              value={department}
              onChange={(e) => setDepartment(e.target.value)}
              placeholder="Contoh: Engineering"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Gaji (IDR)</label>
            <input
              type="number"
              value={salaryIdr}
              onChange={(e) => setSalaryIdr(e.target.value)}
              placeholder="Contoh: 12000000"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Tanggal Mulai</label>
              <input
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Tanggal Selesai {letterType === "pkwt" ? "*" : "(Opsional)"}
              </label>
              <input
                type="date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                required={letterType === "pkwt"}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2 px-4 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
          >
            {submitting ? "Membuat Surat..." : "Buat Surat HR"}
          </button>
        </form>

        <div className="bg-white rounded-xl border border-slate-200 p-5 lg:col-span-2">
          <h2 className="text-base font-semibold text-slate-900 mb-4">Daftar Surat HR</h2>

          {loading ? (
            <p className="text-sm text-slate-500 py-8 text-center">Memuat daftar surat...</p>
          ) : letters.length === 0 ? (
            <p className="text-sm text-slate-500 py-8 text-center">Belum ada surat HR yang dibuat.</p>
          ) : (
            <div className="divide-y divide-slate-200">
              {letters.map((letter) => (
                <div key={letter.id} className="py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-sm font-semibold text-slate-900">{letter.recipient_name}</span>
                      <span className="text-xs px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700 font-medium">
                        {LETTER_TYPE_LABELS[letter.letter_type] || letter.letter_type}
                      </span>
                      <span className="text-xs text-slate-500 font-mono">{letter.letter_number}</span>
                    </div>
                    <p className="text-xs text-slate-600 mt-1">
                      {letter.position_title}
                      {letter.department ? ` • ${letter.department}` : ""}
                      {letter.salary_idr ? ` • ${formatRupiah(letter.salary_idr)}` : ""}
                    </p>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    <button
                      type="button"
                      onClick={() => setPreviewLetter(letter)}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-300 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <Eye className="w-3.5 h-3.5" />
                      Pratinjau
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        downloadBlob(`/letters/${letter.id}/docx`, `${letter.letter_number || letter.letter_type}.docx`)
                      }
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-300 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <Download className="w-3.5 h-3.5" />
                      .docx
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        downloadBlob(`/letters/${letter.id}/pdf`, `${letter.letter_number || letter.letter_type}.pdf`)
                      }
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-medium hover:bg-indigo-700"
                    >
                      <Download className="w-3.5 h-3.5" />
                      .pdf
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {previewLetter && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-2xl w-full max-h-[85vh] flex flex-col shadow-xl">
            <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">{previewLetter.letter_number}</h3>
                <p className="text-xs text-slate-500">
                  {LETTER_TYPE_LABELS[previewLetter.letter_type]} — {previewLetter.recipient_name}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setPreviewLetter(null)}
                className="p-1 rounded-md hover:bg-slate-100 text-slate-500"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="p-5 overflow-y-auto whitespace-pre-wrap text-sm text-slate-800 font-sans leading-relaxed">
              {previewLetter.rendered_markdown}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
