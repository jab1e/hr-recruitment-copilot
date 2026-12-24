import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Calendar, Eye, EyeOff, FileSpreadsheet } from "lucide-react";
import { apiFetch, downloadBlob } from "../api/client";
import { CandidateDrawer } from "../components/CandidateDrawer";
import { UploadZone } from "../components/UploadZone";
import { useAuth } from "../hooks/useAuth";
import type { Candidate, CandidateDetail, JobWithStats } from "../types";

function getTierBadgeClass(tier?: string | null): string {
  switch (tier) {
    case "strong_match":
      return "bg-emerald-50 text-emerald-800 border border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800";
    case "potential":
      return "bg-amber-50 text-amber-800 border border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800";
    case "needs_review":
    default:
      return "bg-stone-100 text-stone-700 border border-stone-200 dark:bg-stone-800 dark:text-stone-300 dark:border-stone-700";
  }
}

function getTierLabel(tier?: string | null, parseStatus?: string | null): string {
  switch (tier) {
    case "strong_match":
      return "Strong Match";
    case "potential":
      return "Potential";
    case "needs_review":
      return "Needs Review";
    default:
      return tier || parseStatus || "-";
  }
}

export function ScreeningWorkspacePage() {
  const { id } = useParams();
  const jobId = Number(id);
  const { user } = useAuth();
  const [job, setJob] = useState<JobWithStats | null>(null);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [blindMode, setBlindMode] = useState(true);
  const [tierFilter, setTierFilter] = useState("");
  const [selected, setSelected] = useState<CandidateDetail | null>(null);

  async function loadAll(blindVal = blindMode, tierVal = tierFilter) {
    const j = await apiFetch<JobWithStats>(`/jobs/${jobId}`);
    setJob(j);
    const params = new URLSearchParams();
    params.set("blind", String(blindVal));
    if (tierVal) params.set("tier", tierVal);
    const list = await apiFetch<Candidate[]>(`/jobs/${jobId}/candidates?${params.toString()}`);
    setCandidates(list);
  }

  useEffect(() => {
    loadAll();
  }, [jobId, blindMode, tierFilter]);

  async function openCandidate(candId: number) {
    const detail = await apiFetch<CandidateDetail>(`/candidates/${candId}?blind=${blindMode}`);
    setSelected(detail);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-stone-900 dark:text-stone-100">
            Screening Workspace: {job?.title}
          </h1>
          <p className="text-sm text-stone-500 dark:text-stone-400">
            Skor dihitung deterministik dari rubrik. Tidak ada auto-reject otomatis.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Link
            to={`/jobs/${jobId}/scheduling`}
            className="btn-secondary inline-flex items-center gap-1.5 text-xs"
          >
            <Calendar className="w-4 h-4" />
            Penjadwalan
          </Link>
          <Link
            to={`/jobs/${jobId}/interviews`}
            className="btn-secondary inline-flex items-center gap-1.5 text-xs"
          >
            Interview
          </Link>
          <button
            type="button"
            onClick={() => setBlindMode((v) => !v)}
            aria-pressed={blindMode}
            className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium border transition-colors ${
              blindMode
                ? "bg-brand-50 text-brand-800 border-brand-200 dark:bg-brand-950/50 dark:text-brand-200 dark:border-brand-800"
                : "bg-white text-stone-700 border-stone-300 hover:bg-stone-50 dark:bg-stone-900 dark:text-stone-200 dark:border-stone-700"
            }`}
          >
            {blindMode ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
            Blind Screening: {blindMode ? "AKTIF" : "NONAKTIF"}
          </button>

          <button
            type="button"
            onClick={() =>
              downloadBlob(`/jobs/${jobId}/export/xlsx?blind=${blindMode}`, `shortlist-job-${jobId}.xlsx`)
            }
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-emerald-700 text-white text-xs font-medium hover:bg-emerald-800 transition-colors"
          >
            <FileSpreadsheet className="w-4 h-4" />
            Export Excel (.xlsx)
          </button>
        </div>
      </div>

      {user?.role === "hr_admin" && <UploadZone jobId={jobId} onBatchComplete={() => loadAll()} />}

      <div className="flex items-center gap-2">
        <select
          value={tierFilter}
          onChange={(e) => setTierFilter(e.target.value)}
          className="rounded-lg border border-stone-300 px-3 py-1.5 text-sm bg-white text-stone-800 focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-600 dark:bg-stone-900 dark:border-stone-700 dark:text-stone-100"
        >
          <option value="">Semua Tier Kecocokan</option>
          <option value="strong_match">Strong Match (&ge;75%)</option>
          <option value="potential">Potential (50-74%)</option>
          <option value="needs_review">Needs Review (&lt;50%)</option>
        </select>
      </div>

      <div className="surface-card overflow-hidden">
        <table className="w-full text-sm text-left">
          <thead className="bg-stone-50 border-b border-stone-200 text-xs uppercase tracking-wide text-stone-500 dark:bg-stone-900/60 dark:border-stone-800 dark:text-stone-400">
            <tr>
              <th className="px-4 py-3 font-medium">Kandidat</th>
              <th className="px-4 py-3 font-medium">Skor</th>
              <th className="px-4 py-3 font-medium">Tier</th>
              <th className="px-4 py-3 font-medium">Tahap</th>
              <th className="px-4 py-3 font-medium">Vote HM (Y/M/T)</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-stone-200 dark:divide-stone-800">
            {candidates.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center text-stone-500 dark:text-stone-400">
                  Belum ada kandidat yang diunggah.
                </td>
              </tr>
            ) : (
              candidates.map((c) => (
                <tr
                  key={c.id}
                  tabIndex={0}
                  role="button"
                  onClick={() => openCandidate(c.id)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      void openCandidate(c.id);
                    }
                  }}
                  className="hover:bg-stone-50 focus:bg-brand-50/40 focus:outline-none cursor-pointer transition-colors dark:hover:bg-stone-800/50"
                >
                  <td className="px-4 py-3 font-medium text-stone-900 dark:text-stone-100">
                    {c.blind_active || !c.pii?.name ? (
                      <span className="font-mono text-xs tracking-wide">{c.anon_code}</span>
                    ) : (
                      <span>
                        {c.pii.name}{" "}
                        <span className="font-mono text-xs text-stone-500 dark:text-stone-400">
                          ({c.anon_code})
                        </span>
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 font-semibold font-mono tabular-nums text-stone-900 dark:text-stone-100">
                    {c.weighted_score ?? 0}%
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`text-xs font-medium px-2.5 py-0.5 rounded-full ${getTierBadgeClass(
                        c.match_tier
                      )}`}
                    >
                      {getTierLabel(c.match_tier, c.parse_status)}
                    </span>
                  </td>
                  <td className="px-4 py-3 capitalize text-stone-700 dark:text-stone-300">
                    {c.stage}
                  </td>
                  <td className="px-4 py-3 text-xs font-mono tabular-nums text-stone-600 dark:text-stone-400">
                    {c.hm_vote_summary?.yes || 0} / {c.hm_vote_summary?.maybe || 0} /{" "}
                    {c.hm_vote_summary?.no || 0}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {selected && user && (
        <CandidateDrawer
          candidate={selected}
          userRole={user.role}
          blindMode={blindMode}
          onClose={() => setSelected(null)}
          onUpdated={() => {
            loadAll();
            openCandidate(selected.id);
          }}
        />
      )}
    </div>
  );
}
