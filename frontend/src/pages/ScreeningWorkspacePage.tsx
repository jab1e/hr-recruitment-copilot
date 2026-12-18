import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Calendar, Eye, EyeOff, FileSpreadsheet } from "lucide-react";
import { apiFetch, downloadBlob } from "../api/client";
import { CandidateDrawer } from "../components/CandidateDrawer";
import { UploadZone } from "../components/UploadZone";
import { useAuth } from "../hooks/useAuth";
import type { Candidate, CandidateDetail, JobWithStats } from "../types";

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
          <h1 className="text-2xl font-bold text-slate-900">Screening Workspace — {job?.title}</h1>
          <p className="text-sm text-slate-500">
            Skor dihitung deterministik dari rubrik. Tidak ada auto-reject otomatis.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Link
            to={`/jobs/${jobId}/scheduling`}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium border border-indigo-200 text-indigo-700 bg-white hover:bg-indigo-50"
          >
            <Calendar className="w-4 h-4" />
            Penjadwalan
          </Link>
          <Link
            to={`/jobs/${jobId}/interviews`}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium border border-indigo-200 text-indigo-700 bg-white hover:bg-indigo-50"
          >
            Interview
          </Link>
          <button
            onClick={() => setBlindMode((v) => !v)}
            className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium border ${
              blindMode
                ? "bg-indigo-50 text-indigo-700 border-indigo-200"
                : "bg-white text-slate-700 border-slate-300"
            }`}
          >
            {blindMode ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
            Blind Screening: {blindMode ? "AKTIF" : "NONAKTIF"}
          </button>

          <button
            onClick={() =>
              downloadBlob(`/jobs/${jobId}/export/xlsx?blind=${blindMode}`, `shortlist-job-${jobId}.xlsx`)
            }
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-emerald-600 text-white text-xs font-medium hover:bg-emerald-700"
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
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
        >
          <option value="">Semua Tier Kecocokan</option>
          <option value="strong_match">Strong Match (≥75%)</option>
          <option value="potential">Potential (50–74%)</option>
          <option value="needs_review">Needs Review (&lt;50%)</option>
        </select>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Kandidat</th>
              <th className="px-4 py-3">Skor</th>
              <th className="px-4 py-3">Tier</th>
              <th className="px-4 py-3">Tahap</th>
              <th className="px-4 py-3">Vote HM (Y/M/T)</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {candidates.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center text-slate-500">
                  Belum ada kandidat yang diunggah.
                </td>
              </tr>
            ) : (
              candidates.map((c) => (
                <tr
                  key={c.id}
                  onClick={() => openCandidate(c.id)}
                  className="hover:bg-slate-50 cursor-pointer"
                >
                  <td className="px-4 py-3 font-medium text-slate-900">
                    {c.blind_active || !c.pii?.name ? c.anon_code : `${c.pii.name} (${c.anon_code})`}
                  </td>
                  <td className="px-4 py-3 font-semibold">{c.weighted_score ?? 0}%</td>
                  <td className="px-4 py-3">
                    <span className="text-xs px-2 py-0.5 rounded-full bg-slate-100 text-slate-700">
                      {c.match_tier || c.parse_status || "-"}
                    </span>
                  </td>
                  <td className="px-4 py-3 capitalize">{c.stage}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">
                    {c.hm_vote_summary?.yes || 0} / {c.hm_vote_summary?.maybe || 0} / {c.hm_vote_summary?.no || 0}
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
