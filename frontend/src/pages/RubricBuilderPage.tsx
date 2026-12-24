import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { CheckCircle2, Lock, Sparkles } from "lucide-react";
import { apiFetch } from "../api/client";
import { useAuth } from "../hooks/useAuth";
import type { JobWithStats, Rubric, RubricCriterion } from "../types";

export function RubricBuilderPage() {
  const { id } = useParams();
  const jobId = Number(id);
  const { user } = useAuth();
  const [job, setJob] = useState<JobWithStats | null>(null);
  const [rubric, setRubric] = useState<Rubric | null>(null);
  const [brief, setBrief] = useState("");
  const [mustHaves, setMustHaves] = useState<RubricCriterion[]>([]);
  const [niceToHaves, setNiceToHaves] = useState<RubricCriterion[]>([]);
  const [loading, setLoading] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  async function load() {
    const [j, r] = await Promise.all([
      apiFetch<JobWithStats>(`/jobs/${jobId}`),
      apiFetch<Rubric | null>(`/jobs/${jobId}/rubric`),
    ]);
    setJob(j);
    setBrief(j.jd_markdown || "");
    setRubric(r);
    if (r) {
      setMustHaves(r.must_haves_json || []);
      setNiceToHaves(r.nice_to_haves_json || []);
    }
  }

  useEffect(() => {
    load();
  }, [jobId]);

  async function handleGenerate() {
    setLoading(true);
    setMsg(null);
    try {
      const res = await apiFetch<{ rubric: Rubric; jd_markdown?: string }>(`/jobs/${jobId}/rubric/generate`, {
        method: "POST",
        body: JSON.stringify({ jd_markdown: brief }),
      });
      setRubric(res.rubric);
      setMustHaves(res.rubric.must_haves_json || []);
      setNiceToHaves(res.rubric.nice_to_haves_json || []);
      if (res.jd_markdown) setBrief(res.jd_markdown);
      setMsg("Rubrik & JD berhasil dibuat oleh AI.");
    } finally {
      setLoading(false);
    }
  }

  async function handleSave() {
    setLoading(true);
    try {
      const updated = await apiFetch<Rubric>(`/jobs/${jobId}/rubric`, {
        method: "PUT",
        body: JSON.stringify({
          must_haves_json: mustHaves,
          nice_to_haves_json: niceToHaves,
          interview_questions_json: rubric?.interview_questions_json || [],
        }),
      });
      setRubric(updated);
      setMsg("Perubahan rubrik disimpan.");
    } finally {
      setLoading(false);
    }
  }

  async function handleApprove() {
    const updated = await apiFetch<Rubric>(`/jobs/${jobId}/rubric/approve`, { method: "POST" });
    setRubric(updated);
    setMsg("Rubrik disetujui.");
  }

  async function handleLock() {
    const updated = await apiFetch<Rubric>(`/jobs/${jobId}/rubric/lock`, { method: "POST" });
    setRubric(updated);
    setMsg("Rubrik dikunci dan siap dipakai untuk screening.");
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-stone-900 dark:text-stone-100">
            JD & Rubric Builder: {job?.title}
          </h1>
          <p className="text-sm text-stone-500 dark:text-stone-400">
            Status Rubrik:{" "}
            <span className="font-semibold uppercase text-brand-700 dark:text-brand-300">
              {rubric?.status || "Belum dibuat"}
            </span>
          </p>
        </div>
        <Link to={`/jobs/${jobId}/screening`} className="btn-primary text-sm">
          Lanjut ke Screening CV
        </Link>
      </div>

      {msg && (
        <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm dark:bg-emerald-950/40 dark:border-emerald-800 dark:text-emerald-300">
          {msg}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="surface-card p-5 space-y-4">
          <h2 className="font-semibold text-stone-900 dark:text-stone-100">
            Brief / Job Description
          </h2>
          <textarea
            rows={12}
            value={brief}
            onChange={(e) => setBrief(e.target.value)}
            placeholder="Tulis brief singkat hiring manager atau tempel JD di sini..."
            className="w-full rounded-lg border border-stone-300 p-3 text-sm font-mono text-stone-800 focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-600 dark:bg-stone-900 dark:border-stone-700 dark:text-stone-100"
          />
          {user?.role === "hr_admin" && (
            <button
              type="button"
              onClick={handleGenerate}
              disabled={loading}
              className="btn-primary inline-flex items-center gap-2 text-sm"
            >
              <Sparkles className="w-4 h-4" />
              {loading ? "Memproses..." : "Generate JD & Rubrik dengan AI"}
            </button>
          )}
        </div>

        <div className="surface-card p-5 space-y-4">
          <h2 className="font-semibold text-stone-900 dark:text-stone-100">
            Kriteria Rubrik Berbobot
          </h2>
          <div className="space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-stone-500 dark:text-stone-400">
              Must-Have
            </h3>
            {mustHaves.map((m, idx) => (
              <div key={m.id} className="flex gap-2 items-center">
                <input
                  value={m.label}
                  onChange={(e) => {
                    const copy = [...mustHaves];
                    copy[idx] = { ...m, label: e.target.value };
                    setMustHaves(copy);
                  }}
                  className="flex-1 rounded-lg border border-stone-300 px-3 py-1.5 text-sm text-stone-800 focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-600 dark:bg-stone-900 dark:border-stone-700 dark:text-stone-100"
                />
                <input
                  type="number"
                  value={m.weight}
                  onChange={(e) => {
                    const copy = [...mustHaves];
                    copy[idx] = { ...m, weight: Number(e.target.value) };
                    setMustHaves(copy);
                  }}
                  className="w-20 rounded-lg border border-stone-300 px-2 py-1.5 text-sm text-right font-mono tabular-nums text-stone-800 focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-600 dark:bg-stone-900 dark:border-stone-700 dark:text-stone-100"
                />
                <span className="text-xs text-stone-500">%</span>
              </div>
            ))}

            <h3 className="text-xs font-semibold uppercase tracking-wide text-stone-500 dark:text-stone-400 pt-2">
              Nice-to-Have
            </h3>
            {niceToHaves.map((n, idx) => (
              <div key={n.id} className="flex gap-2 items-center">
                <input
                  value={n.label}
                  onChange={(e) => {
                    const copy = [...niceToHaves];
                    copy[idx] = { ...n, label: e.target.value };
                    setNiceToHaves(copy);
                  }}
                  className="flex-1 rounded-lg border border-stone-300 px-3 py-1.5 text-sm text-stone-800 focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-600 dark:bg-stone-900 dark:border-stone-700 dark:text-stone-100"
                />
                <input
                  type="number"
                  value={n.weight}
                  onChange={(e) => {
                    const copy = [...niceToHaves];
                    copy[idx] = { ...n, label: e.target.value };
                    setNiceToHaves(copy);
                  }}
                  className="w-20 rounded-lg border border-stone-300 px-2 py-1.5 text-sm text-right font-mono tabular-nums text-stone-800 focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-600 dark:bg-stone-900 dark:border-stone-700 dark:text-stone-100"
                />
                <span className="text-xs text-stone-500">%</span>
              </div>
            ))}
          </div>

          <div className="flex flex-wrap gap-2 pt-3 border-t border-stone-200 dark:border-stone-800">
            <button
              type="button"
              onClick={handleSave}
              disabled={loading || rubric?.status === "locked"}
              className="btn-secondary text-xs disabled:opacity-50"
            >
              Simpan Draft
            </button>
            <button
              type="button"
              onClick={handleApprove}
              disabled={!rubric || rubric.status === "locked"}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-emerald-700 text-white text-xs font-medium hover:bg-emerald-800 disabled:opacity-50 transition-colors"
            >
              <CheckCircle2 className="w-4 h-4" />
              Approve Rubrik
            </button>
            {user?.role === "hr_admin" && (
              <button
                type="button"
                onClick={handleLock}
                disabled={!rubric || rubric.status === "locked"}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-stone-900 text-white text-xs font-medium hover:bg-stone-800 disabled:opacity-50 transition-colors dark:bg-stone-100 dark:text-stone-900"
              >
                <Lock className="w-4 h-4" />
                Kunci Rubrik
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
