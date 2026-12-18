import React, { useState } from "react";
import { Link } from "react-router-dom";
import { Calendar, Eye, FileDown, FileText, RefreshCw, UserCheck, X } from "lucide-react";
import { apiFetch, downloadBlob } from "../api/client";
import type { CandidateDetail, Role } from "../types";

interface Props {
  candidate: CandidateDetail;
  userRole: Role;
  blindMode: boolean;
  onClose: () => void;
  onUpdated: () => void;
}

const STAGES = [
  { value: "new", label: "Baru" },
  { value: "screened", label: "Sudah Discreening" },
  { value: "shortlisted", label: "Shortlisted" },
  { value: "interview", label: "Interview" },
  { value: "offer", label: "Offering" },
  { value: "rejected", label: "Ditolak (Manual)" },
  { value: "on_hold", label: "On Hold" },
];

export function CandidateDrawer({ candidate, userRole, blindMode, onClose, onUpdated }: Props) {
  const [vote, setVote] = useState<"yes" | "maybe" | "no">("yes");
  const [comment, setComment] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleStageChange(stage: string) {
    setSaving(true);
    try {
      await apiFetch(`/candidates/${candidate.id}/stage`, {
        method: "PATCH",
        body: JSON.stringify({ stage }),
      });
      onUpdated();
    } finally {
      setSaving(false);
    }
  }

  async function handleRevealPII() {
    setSaving(true);
    try {
      await apiFetch(`/candidates/${candidate.id}/reveal-pii`, {
        method: "POST",
        body: JSON.stringify({ reveal_to_hm: true }),
      });
      onUpdated();
    } finally {
      setSaving(false);
    }
  }

  async function handleReviewSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      await apiFetch(`/candidates/${candidate.id}/review`, {
        method: "POST",
        body: JSON.stringify({ vote, comment }),
      });
      setComment("");
      onUpdated();
    } finally {
      setSaving(false);
    }
  }

  async function handleRetry() {
    setSaving(true);
    setError(null);
    try {
      await apiFetch(`/candidates/${candidate.id}/retry`, { method: "POST" });
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal memproses ulang CV");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40">
      <div className="w-full max-w-2xl bg-white h-full overflow-y-auto shadow-2xl p-6 space-y-6">
        <div className="flex items-start justify-between border-b border-slate-200 pb-4">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-lg font-semibold text-slate-900">
                {candidate.blind_active || !candidate.pii?.name
                  ? candidate.anon_code
                  : `${candidate.pii.name} (${candidate.anon_code})`}
              </h2>
              <span className="text-xs px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700 font-medium">
                {candidate.weighted_score ?? 0}%
              </span>
            </div>
            {!candidate.blind_active && candidate.pii && (
              <p className="text-xs text-slate-500 mt-1">
                {candidate.pii.email || "-"} • {candidate.pii.phone || "-"}
              </p>
            )}
          </div>
          <div className="flex items-center gap-2">
            <Link
              to={`/jobs/${candidate.job_id}/interviews`}
              className="inline-flex items-center rounded-md border border-indigo-200 px-3 py-1.5 text-xs font-medium text-indigo-700 hover:bg-indigo-50"
            >
              Interview
            </Link>
            <Link
              to={`/jobs/${candidate.job_id}/scheduling`}
              className="inline-flex items-center rounded-md border border-indigo-200 px-3 py-1.5 text-xs font-medium text-indigo-700 hover:bg-indigo-50"
            >
              <Calendar className="mr-1.5 w-4 h-4" />
              Penjadwalan
            </Link>
            <button onClick={onClose} className="p-1.5 rounded-md hover:bg-slate-100 text-slate-500">
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() =>
              downloadBlob(
                `/candidates/${candidate.id}/interview-guide.pdf?blind=${blindMode}`,
                `interview-guide-${candidate.anon_code}.pdf`
              )
            }
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-medium hover:bg-slate-50"
          >
            <FileDown className="w-4 h-4" />
            Unduh Panduan Interview (.pdf)
          </button>
          {userRole === "hr_admin" && (
            <>
              <Link
                to={`/letters?candidate_id=${candidate.id}`}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-indigo-200 bg-indigo-50 text-indigo-700 text-xs font-medium hover:bg-indigo-100"
              >
                <FileText className="w-4 h-4" />
                Buat Surat Offering / Kontrak
              </Link>
              <Link
                to={`/onboarding?candidate_id=${candidate.id}`}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-emerald-200 bg-emerald-50 text-emerald-700 text-xs font-medium hover:bg-emerald-100"
              >
                <UserCheck className="w-4 h-4" />
                Mulai Onboarding
              </Link>
              <button
                onClick={() =>
                  downloadBlob(
                    `/candidates/${candidate.id}/cv?blind=${blindMode}`,
                    `CV-${candidate.anon_code}.pdf`
                  )
                }
                disabled={blindMode}
                title={
                  blindMode
                    ? "Blind Mode aktif — CV asli tidak dapat diunduh"
                    : "Lihat / Unduh CV Asli"
                }
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-medium hover:bg-slate-50 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <FileDown className="w-4 h-4" />
                Lihat / Unduh CV Asli
              </button>
              <select
                value={candidate.stage}
                disabled={saving}
                onChange={(e) => handleStageChange(e.target.value)}
                className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-medium bg-white"
              >
                {STAGES.map((s) => (
                  <option key={s.value} value={s.value}>
                    Tahap: {s.label}
                  </option>
                ))}
              </select>
              <button
                onClick={handleRevealPII}
                disabled={saving}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-amber-50 text-amber-800 border border-amber-200 text-xs font-medium hover:bg-amber-100"
              >
                <Eye className="w-4 h-4" />
                Buka PII ke HM
              </button>
              <button
                onClick={handleRetry}
                disabled={saving}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-medium hover:bg-slate-50"
              >
                <RefreshCw className="w-4 h-4" />
                Proses Ulang
              </button>
            </>
          )}
        </div>

        {error && (
          <div className="rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700">
            {error}
          </div>
        )}

        {candidate.gap_summary_id && (
          <div className="bg-slate-50 border border-slate-200 rounded-lg p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1">Ringkasan Evaluasi AI</h3>
            <p className="text-sm text-slate-800">{candidate.gap_summary_id}</p>
          </div>
        )}

        <div>
          <h3 className="text-sm font-semibold text-slate-900 mb-2">Skor Rubrik & Bukti Kutipan CV</h3>
          <div className="space-y-2.5">
            {(candidate.screening?.criteria_scores_json || []).map((c) => (
              <div key={c.criterion_id} className="border border-slate-200 rounded-lg p-3 space-y-1">
                <div className="flex justify-between items-center text-sm font-medium">
                  <span>
                    {c.label}{" "}
                    <span className="text-xs text-slate-400">
                      ({c.category === "must_have" ? "Must-Have" : "Nice-to-Have"} • Bobot {c.weight}%)
                    </span>
                  </span>
                  <span className="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                    {c.status ? c.status.toUpperCase() : `${c.score}/5`}
                  </span>
                </div>
                <blockquote className="text-xs italic text-slate-600 bg-slate-50 border-l-2 border-indigo-400 pl-2.5 pr-2.5">
                  "{c.evidence_quote}"
                </blockquote>
                <p className="text-xs text-slate-600">{c.reasoning_id}</p>
              </div>
            ))}
          </div>
        </div>

        {(candidate.screening?.suggested_questions_json || []).length > 0 && (
          <div>
            <h3 className="text-sm font-semibold text-slate-900 mb-2">Pertanyaan Klarifikasi Khusus</h3>
            <ul className="list-disc pl-5 space-y-1 text-sm text-slate-700">
              {(candidate.screening?.suggested_questions_json || []).map((q) => (
                <li key={q}>{q}</li>
              ))}
            </ul>
          </div>
        )}

        <div className="border-t border-slate-200 pt-4">
          <h3 className="text-sm font-semibold text-slate-900 mb-2">Review & Vote Hiring Manager</h3>
          <form onSubmit={handleReviewSubmit} className="space-y-3">
            <div className="flex gap-2">
              {(["yes", "maybe", "no"] as const).map((v) => (
                <button
                  key={v}
                  type="button"
                  onClick={() => setVote(v)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-medium border ${
                    vote === v
                      ? "bg-indigo-600 text-white border-indigo-600"
                      : "bg-white text-slate-700 border-slate-300"
                  }`}
                >
                  {v === "yes" ? "Ya (Lanjut)" : v === "maybe" ? "Mungkin" : "Tidak"}
                </button>
              ))}
            </div>
            <textarea
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              placeholder="Catatan evaluasi untuk tim HR..."
              rows={2}
              className="p-2.5 border border-slate-300 rounded-lg text-sm"
            />
            <button
              type="submit"
              disabled={saving}
              className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700"
            >
              Simpan Review
            </button>
          </form>

          {candidate.reviews.length > 0 && (
            <div className="mt-4 space-y-2">
              {candidate.reviews.map((r) => (
                <div key={r.id} className="text-xs bg-slate-50 border border-slate-200 rounded-lg p-2 p-2">
                  <span className="font-semibold">{r.reviewer_name || `User #${r.reviewer_id}`}</span> —{" "}
                  <span className="uppercase font-medium text-indigo-700">{r.vote}</span>
                  {r.comment && <p className="text-slate-600 mt-1">{r.comment}</p>}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
