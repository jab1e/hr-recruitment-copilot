import React, { useEffect, useState } from "react";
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

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        onClose();
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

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

  const isBlind = candidate.blind_active || !candidate.pii?.name;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-stone-950/45"
      role="dialog"
      aria-modal="true"
      aria-label={`Detail kandidat ${candidate.anon_code}`}
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <div className="drawer-enter w-full max-w-2xl bg-white dark:bg-[#151921] h-full overflow-y-auto shadow-drawer border-l border-[#E5E4DE] dark:border-[#252C3A] flex flex-col">
        <div className="sticky top-0 z-10 bg-white dark:bg-[#151921] border-b border-[#E5E4DE] dark:border-[#252C3A] px-6 py-4 flex items-start justify-between gap-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-semibold text-[#171715] dark:text-[#F2F4F7] tracking-tight">
                {isBlind ? (
                  <span className="font-mono">{candidate.anon_code}</span>
                ) : (
                  <span className="inline-flex flex-wrap items-baseline gap-2">
                    <span>{candidate.pii?.name}</span>
                    <span className="font-mono text-xs font-medium text-[#6E6D66] dark:text-[#7C8594]">
                      {candidate.anon_code}
                    </span>
                  </span>
                )}
              </h2>
              <span className="font-mono tabular-nums text-xs px-2.5 py-0.5 rounded-full bg-brand-50 dark:bg-brand-950/60 text-brand-700 dark:text-brand-400 border border-brand-200 dark:border-brand-800/60 font-semibold">
                {candidate.weighted_score ?? 0}%
              </span>
            </div>
            {!candidate.blind_active && candidate.pii && (
              <p className="text-xs text-[#6E6D66] dark:text-[#7C8594] mt-1">
                {candidate.pii.email || "-"} / {candidate.pii.phone || "-"}
              </p>
            )}
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <Link
              to={`/jobs/${candidate.job_id}/interviews`}
              className="btn-secondary px-2.5 py-1.5 text-xs"
            >
              Interview
            </Link>
            <Link
              to={`/jobs/${candidate.job_id}/scheduling`}
              className="btn-secondary px-2.5 py-1.5 text-xs"
            >
              <Calendar className="w-3.5 h-3.5" />
              Penjadwalan
            </Link>
            <button
              type="button"
              onClick={onClose}
              aria-label="Tutup panel kandidat"
              className="p-1.5 rounded-lg text-[#6E6D66] dark:text-[#7C8594] hover:bg-[#F1F0EB] dark:hover:bg-[#1B202B] hover:text-[#171715] dark:hover:text-[#F2F4F7] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        <div className="p-6 divide-y divide-[#E5E4DE] dark:divide-[#252C3A] space-y-6">
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() =>
                downloadBlob(
                  `/candidates/${candidate.id}/interview-guide.pdf?blind=${blindMode}`,
                  `interview-guide-${candidate.anon_code}.pdf`
                )
              }
              className="btn-secondary px-3 py-1.5 text-xs"
            >
              <FileDown className="w-3.5 h-3.5" />
              Unduh Panduan Interview (.pdf)
            </button>
            {userRole === "hr_admin" && (
              <>
                <Link
                  to={`/letters?candidate_id=${candidate.id}`}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-brand-200 dark:border-brand-800/60 bg-brand-50 dark:bg-brand-950/50 text-brand-700 dark:text-brand-400 text-xs font-medium hover:bg-brand-100 dark:hover:bg-brand-950/80 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
                >
                  <FileText className="w-3.5 h-3.5" />
                  Buat Surat Offering / Kontrak
                </Link>
                <Link
                  to={`/onboarding?candidate_id=${candidate.id}`}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-emerald-200 dark:border-emerald-900/70 bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 text-xs font-medium hover:bg-emerald-100 dark:hover:bg-emerald-950/70 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
                >
                  <UserCheck className="w-3.5 h-3.5" />
                  Mulai Onboarding
                </Link>
                <button
                  type="button"
                  onClick={() =>
                    downloadBlob(
                      `/candidates/${candidate.id}/cv?blind=${blindMode}`,
                      `CV-${candidate.anon_code}.pdf`
                    )
                  }
                  disabled={blindMode}
                  title={
                    blindMode
                      ? "Blind Mode aktif: CV asli tidak dapat diunduh"
                      : "Lihat / Unduh CV Asli"
                  }
                  className="btn-secondary px-3 py-1.5 text-xs"
                >
                  <FileDown className="w-3.5 h-3.5" />
                  Lihat / Unduh CV Asli
                </button>
                <select
                  value={candidate.stage}
                  disabled={saving}
                  onChange={(e) => handleStageChange(e.target.value)}
                  className="px-3 py-1.5 rounded-lg border border-[#D6D4CC] dark:border-[#343D4F] text-xs font-medium bg-white dark:bg-[#0D1014] text-[#171715] dark:text-[#F2F4F7] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
                >
                  {STAGES.map((s) => (
                    <option key={s.value} value={s.value}>
                      Tahap: {s.label}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  onClick={handleRevealPII}
                  disabled={saving}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-amber-50 dark:bg-amber-950/40 text-amber-800 dark:text-amber-300 border border-amber-200 dark:border-amber-900/70 text-xs font-medium hover:bg-amber-100 dark:hover:bg-amber-950/70 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 disabled:opacity-50"
                >
                  <Eye className="w-3.5 h-3.5" />
                  Buka PII ke HM
                </button>
                <button
                  type="button"
                  onClick={handleRetry}
                  disabled={saving}
                  className="btn-secondary px-3 py-1.5 text-xs"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                  Proses Ulang
                </button>
              </>
            )}
          </div>

          {error && (
            <div className="pt-4">
              <div className="rounded-lg bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-900/60 px-3.5 py-2.5 text-xs text-red-700 dark:text-red-300">
                {error}
              </div>
            </div>
          )}

          {candidate.gap_summary_id && (
            <div className="pt-5">
              <div className="bg-[#F6F5F1] dark:bg-[#1B202B] rounded-lg px-4 py-3.5">
                <h3 className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#6E6D66] dark:text-[#7C8594] mb-1.5">
                  Ringkasan Evaluasi AI
                </h3>
                <p className="text-sm text-[#171715] dark:text-[#F2F4F7] leading-relaxed">
                  {candidate.gap_summary_id}
                </p>
              </div>
            </div>
          )}

          <div className="pt-5">
            <h3 className="text-sm font-semibold text-[#171715] dark:text-[#F2F4F7] mb-3">
              Skor Rubrik & Bukti Kutipan CV
            </h3>
            <div className="divide-y divide-[#E5E4DE] dark:divide-[#252C3A]">
              {(candidate.screening?.criteria_scores_json || []).map((c) => (
                <div key={c.criterion_id} className="py-3.5 first:pt-0 last:pb-0 space-y-2">
                  <div className="flex justify-between items-center gap-3 text-sm font-medium">
                    <span className="text-[#171715] dark:text-[#F2F4F7]">
                      {c.label}{" "}
                      <span className="text-xs font-normal text-[#6E6D66] dark:text-[#7C8594] tabular-nums">
                        ({c.category === "must_have" ? "Must-Have" : "Nice-to-Have"}, Bobot {c.weight}%)
                      </span>
                    </span>
                    <span className="font-mono tabular-nums text-xs px-2 py-0.5 rounded-md bg-[#F1F0EB] dark:bg-[#1B202B] text-[#171715] dark:text-[#F2F4F7] shrink-0">
                      {c.status ? c.status.toUpperCase() : `${c.score}/5`}
                    </span>
                  </div>
                  <blockquote className="text-xs italic text-[#57564F] dark:text-[#9AA3B2] bg-[#F6F5F1] dark:bg-[#1B202B] border-l-2 border-brand-600 dark:border-brand-400 pl-3 pr-3 py-1.5 rounded-r">
                    "{c.evidence_quote}"
                  </blockquote>
                  <p className="text-xs text-[#57564F] dark:text-[#9AA3B2] leading-relaxed">{c.reasoning_id}</p>
                </div>
              ))}
            </div>
          </div>

          {(candidate.screening?.suggested_questions_json || []).length > 0 && (
            <div className="pt-5">
              <h3 className="text-sm font-semibold text-[#171715] dark:text-[#F2F4F7] mb-2">
                Pertanyaan Klarifikasi Khusus
              </h3>
              <ul className="list-disc pl-5 space-y-1.5 text-sm text-[#57564F] dark:text-[#9AA3B2]">
                {(candidate.screening?.suggested_questions_json || []).map((q) => (
                  <li key={q}>{q}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="pt-5">
            <h3 className="text-sm font-semibold text-[#171715] dark:text-[#F2F4F7] mb-3">
              Review & Vote Hiring Manager
            </h3>
            <form onSubmit={handleReviewSubmit} className="space-y-3">
              <div className="flex flex-wrap gap-2">
                {(["yes", "maybe", "no"] as const).map((v) => (
                  <button
                    key={v}
                    type="button"
                    onClick={() => setVote(v)}
                    className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 ${
                      vote === v
                        ? "bg-brand-600 text-white border-brand-600"
                        : "bg-white dark:bg-[#151921] text-[#57564F] dark:text-[#9AA3B2] border-[#D6D4CC] dark:border-[#343D4F] hover:bg-[#F1F0EB] dark:hover:bg-[#1B202B]"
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
                className="w-full p-2.5 border border-[#D6D4CC] dark:border-[#343D4F] rounded-lg text-sm bg-white dark:bg-[#0D1014] text-[#171715] dark:text-[#F2F4F7] placeholder:text-[#6E6D66] dark:placeholder:text-[#7C8594] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
              />
              <button type="submit" disabled={saving} className="btn-primary">
                Simpan Review
              </button>
            </form>

            {candidate.reviews.length > 0 && (
              <div className="mt-4 divide-y divide-[#E5E4DE] dark:divide-[#252C3A] bg-[#F6F5F1] dark:bg-[#1B202B] rounded-lg px-3.5">
                {candidate.reviews.map((r) => (
                  <div key={r.id} className="py-2.5 text-xs">
                    <span className="font-semibold text-[#171715] dark:text-[#F2F4F7]">
                      {r.reviewer_name || `User #${r.reviewer_id}`}
                    </span>
                    <span className="text-[#6E6D66] dark:text-[#7C8594]">: </span>
                    <span className="font-mono uppercase font-medium text-brand-700 dark:text-brand-400">
                      {r.vote}
                    </span>
                    {r.comment && (
                      <p className="text-[#57564F] dark:text-[#9AA3B2] mt-1 leading-relaxed">{r.comment}</p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
