import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Briefcase, Calendar, ClipboardList, Download, FileText, Plus, TrendingUp, UserCheck, Users } from "lucide-react";
import { apiFetch, downloadBlob } from "../api/client";
import { useAuth } from "../hooks/useAuth";
import type { DashboardOverview, JobWithStats, User } from "../types";

const FUNNEL_STAGES = [
  { key: "new", label: "Baru", color: "bg-stone-400" },
  { key: "screened", label: "Discreening", color: "bg-sky-600" },
  { key: "shortlisted", label: "Shortlisted", color: "bg-brand-600" },
  { key: "interview", label: "Interview", color: "bg-brand-700" },
  { key: "offer", label: "Offering", color: "bg-emerald-600" },
] as const;

export function JobsDashboardPage() {
  const { user } = useAuth();
  const isHrAdmin = user?.role === "hr_admin";
  const [jobs, setJobs] = useState<JobWithStats[]>([]);
  const [overview, setOverview] = useState<DashboardOverview | null>(null);
  const [loadingOverview, setLoadingOverview] = useState(true);
  const [filterDept, setFilterDept] = useState("");
  const [filterFrom, setFilterFrom] = useState("");
  const [filterTo, setFilterTo] = useState("");
  const [showModal, setShowModal] = useState(false);
  const [title, setTitle] = useState("");
  const [department, setDepartment] = useState("");
  const [level, setLevel] = useState("Mid-Level");
  const [jdMarkdown, setJdMarkdown] = useState("");
  const [hiringManagers, setHiringManagers] = useState<User[]>([]);
  const [selectedHmId, setSelectedHmId] = useState<number | null>(null);

  async function loadJobs() {
    const data = await apiFetch<JobWithStats[]>("/jobs");
    setJobs(data);
  }

  function buildFilterQuery(dept = filterDept, from = filterFrom, to = filterTo) {
    const params = new URLSearchParams();
    if (dept) params.set("department", dept);
    if (from) params.set("date_from", from);
    if (to) params.set("date_to", to);
    const qs = params.toString();
    return qs ? `?${qs}` : "";
  }

  async function loadOverview(dept = filterDept, from = filterFrom, to = filterTo) {
    setLoadingOverview(true);
    try {
      const qs = buildFilterQuery(dept, from, to);
      const data = await apiFetch<DashboardOverview>(`/analytics/overview${qs}`);
      setOverview(data);
    } catch {
      setOverview(null);
    } finally {
      setLoadingOverview(false);
    }
  }

  async function loadHiringManagers() {
    const users = await apiFetch<User[]>("/auth/users");
    const activeHMs = users.filter((u) => u.role === "hiring_manager" && u.is_active);
    setHiringManagers(activeHMs);
  }

  useEffect(() => {
    loadJobs();
    loadOverview();
    if (isHrAdmin) {
      loadHiringManagers();
    }
  }, [isHrAdmin]);

  useEffect(() => {
    if (!showModal) return;
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") {
        setShowModal(false);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [showModal]);

  async function handleAssignHiringManager(jobId: number, hmId: number | null) {
    await apiFetch(`/jobs/${jobId}`, {
      method: "PATCH",
      body: JSON.stringify({
        assigned_hm_id: hmId,
      }),
    });
    await loadJobs();
  }

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    await apiFetch("/jobs", {
      method: "POST",
      body: JSON.stringify({
        title,
        department: department || null,
        level: level || null,
        jd_markdown: jdMarkdown || null,
        assigned_hm_id: selectedHmId || null,
      }),
    });
    setTitle("");
    setDepartment("");
    setLevel("Mid-Level");
    setJdMarkdown("");
    setSelectedHmId(null);
    setShowModal(false);
    loadJobs();
    loadOverview();
  }

  const totalCandidates = overview?.total_candidates ?? 0;
  const maxFunnelCount = Math.max(
    1,
    ...FUNNEL_STAGES.map((s) => overview?.pipeline_funnel?.[s.key] ?? 0)
  );
  const strongMatch = overview?.match_tiers?.strong_match ?? 0;
  const potentialMatch = overview?.match_tiers?.potential ?? 0;
  const needsReview = overview?.match_tiers?.needs_review ?? 0;
  const totalTiered = strongMatch + potentialMatch + needsReview;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-stone-900 dark:text-stone-100">
            Daftar Lowongan & Pipeline
          </h1>
          <p className="text-sm text-stone-500 dark:text-stone-400">
            Ringkasan eksekutif rekrutmen, funnel konversi kandidat, dan modul operasional HR.
          </p>
        </div>
        {isHrAdmin && (
          <button
            onClick={() => setShowModal(true)}
            className="btn-primary inline-flex items-center gap-1.5 text-sm"
          >
            <Plus className="w-4 h-4" />
            Buat Lowongan
          </button>
        )}
      </div>

      {/* Filter Bar & Executive Exports */}
      <div className="surface-card p-4 flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-wrap items-end gap-3">
          <label className="block">
            <span className="block text-[11px] font-medium text-stone-500 dark:text-stone-400 mb-1">
              Departemen
            </span>
            <select
              value={filterDept}
              onChange={(e) => {
                const v = e.target.value;
                setFilterDept(v);
                void loadOverview(v, filterFrom, filterTo);
              }}
              className="rounded-lg border border-stone-300 px-3 py-1.5 text-sm bg-white text-stone-800 focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-600 dark:bg-stone-900 dark:border-stone-700 dark:text-stone-100"
            >
              <option value="">Semua Departemen</option>
              {(overview?.departments || []).map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="block text-[11px] font-medium text-stone-500 dark:text-stone-400 mb-1">
              Dari Tanggal
            </span>
            <input
              type="date"
              value={filterFrom}
              onChange={(e) => {
                const v = e.target.value;
                setFilterFrom(v);
                void loadOverview(filterDept, v, filterTo);
              }}
              className="rounded-lg border border-stone-300 px-3 py-1.5 text-sm bg-white text-stone-800 focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-600 dark:bg-stone-900 dark:border-stone-700 dark:text-stone-100"
            />
          </label>
          <label className="block">
            <span className="block text-[11px] font-medium text-stone-500 dark:text-stone-400 mb-1">
              Sampai Tanggal
            </span>
            <input
              type="date"
              value={filterTo}
              onChange={(e) => {
                const v = e.target.value;
                setFilterTo(v);
                void loadOverview(filterDept, filterFrom, v);
              }}
              className="rounded-lg border border-stone-300 px-3 py-1.5 text-sm bg-white text-stone-800 focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-600 dark:bg-stone-900 dark:border-stone-700 dark:text-stone-100"
            />
          </label>
          {(filterDept || filterFrom || filterTo) && (
            <button
              type="button"
              onClick={() => {
                setFilterDept("");
                setFilterFrom("");
                setFilterTo("");
                void loadOverview("", "", "");
              }}
              className="btn-secondary px-3 py-1.5 text-xs"
            >
              Reset
            </button>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() =>
              void downloadBlob(
                `/analytics/overview/export/xlsx${buildFilterQuery()}`,
                "laporan_eksekutif_hr.xlsx"
              )
            }
            className="btn-secondary inline-flex items-center gap-1.5 px-3 py-1.5 text-xs"
          >
            <Download className="w-3.5 h-3.5" />
            Ekspor Excel
          </button>
          <button
            type="button"
            onClick={() =>
              void downloadBlob(
                `/analytics/overview/export/pdf${buildFilterQuery()}`,
                "laporan_eksekutif_hr.pdf"
              )
            }
            className="btn-primary inline-flex items-center gap-1.5 px-3 py-1.5 text-xs"
          >
            <Download className="w-3.5 h-3.5" />
            Ekspor PDF
          </button>
        </div>
      </div>

      {/* Alert Pills */}
      {overview && (overview.escalated_invites > 0 || overview.high_risk_attendance_anomalies > 0) && (
        <div className="flex flex-wrap gap-2">
          {overview.escalated_invites > 0 && (
            <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium bg-amber-50 text-amber-800 border border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800">
              <AlertTriangle className="w-3.5 h-3.5" />
              {overview.escalated_invites} undangan jadwal perlu eskalasi HR
            </div>
          )}
          {isHrAdmin && overview.high_risk_attendance_anomalies > 0 && (
            <Link
              to="/analytics"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium bg-rose-50 text-rose-800 border border-rose-200 hover:bg-rose-100 dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-800"
            >
              <AlertTriangle className="w-3.5 h-3.5" />
              {overview.high_risk_attendance_anomalies} anomali burnout/absensi risiko tinggi
            </Link>
          )}
        </div>
      )}

      {/* 4 KPI Summary Cards */}
      {loadingOverview ? (
        <div className="space-y-3" aria-busy="true" aria-live="polite">
          <p className="text-xs text-stone-500 dark:text-stone-400">
            Memuat ringkasan metrik rekrutmen...
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {[1, 2, 3, 4].map((i) => (
              <div
                key={i}
                className="surface-card p-4 h-24 bg-stone-50/80 dark:bg-stone-900/60"
              />
            ))}
          </div>
        </div>
      ) : overview ? (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="surface-card p-4 flex items-start justify-between">
              <div>
                <p className="text-xs font-medium text-stone-500 dark:text-stone-400">
                  Lowongan Aktif
                </p>
                <p className="text-2xl font-bold text-stone-900 dark:text-stone-100 mt-1 tabular-nums">
                  {overview.open_jobs}
                </p>
                <p className="text-xs text-stone-500 dark:text-stone-400 mt-1 tabular-nums">
                  dari {overview.total_jobs} total posisi
                </p>
              </div>
              <div className="p-2 rounded-lg bg-brand-50 text-brand-700 dark:bg-brand-950/50 dark:text-brand-300">
                <Briefcase className="w-5 h-5" />
              </div>
            </div>

            <div className="surface-card p-4 flex items-start justify-between">
              <div>
                <p className="text-xs font-medium text-stone-500 dark:text-stone-400">
                  Total Kandidat
                </p>
                <p className="text-2xl font-bold text-stone-900 dark:text-stone-100 mt-1 tabular-nums">
                  {overview.total_candidates}
                </p>
                <p className="text-xs text-emerald-700 dark:text-emerald-400 mt-1 font-medium tabular-nums">
                  {strongMatch} Strong Match
                </p>
              </div>
              <div className="p-2 rounded-lg bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300">
                <Users className="w-5 h-5" />
              </div>
            </div>

            <div className="surface-card p-4 flex items-start justify-between">
              <div>
                <p className="text-xs font-medium text-stone-500 dark:text-stone-400">
                  Interview & Jadwal
                </p>
                <p className="text-2xl font-bold text-stone-900 dark:text-stone-100 mt-1 tabular-nums">
                  {overview.total_interviews}
                </p>
                <p className="text-xs text-stone-500 dark:text-stone-400 mt-1 tabular-nums">
                  {overview.finalized_scorecards} scorecard · {overview.active_invites} undangan aktif
                </p>
              </div>
              <div className="p-2 rounded-lg bg-brand-50 text-brand-700 dark:bg-brand-950/50 dark:text-brand-300">
                <Calendar className="w-5 h-5" />
              </div>
            </div>

            <div className="surface-card p-4 flex items-start justify-between">
              <div>
                <p className="text-xs font-medium text-stone-500 dark:text-stone-400">
                  {isHrAdmin ? "Operasional HR" : "Dokumen Kebijakan"}
                </p>
                <p className="text-2xl font-bold text-stone-900 dark:text-stone-100 mt-1 tabular-nums">
                  {isHrAdmin ? overview.onboarding_active : overview.total_policy_docs}
                </p>
                <p className="text-xs text-stone-500 dark:text-stone-400 mt-1 tabular-nums">
                  {isHrAdmin
                    ? `${overview.total_letters} surat · ${overview.total_policy_docs} kebijakan`
                    : "dokumen tersedia di Copilot"}
                </p>
              </div>
              <div className="p-2 rounded-lg bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300">
                {isHrAdmin ? <UserCheck className="w-5 h-5" /> : <FileText className="w-5 h-5" />}
              </div>
            </div>
          </div>

          {/* Visual Recruitment Conversion Funnel & Match Tier Distribution */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            <div className="lg:col-span-2 surface-card p-5 space-y-4">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-sm font-semibold text-stone-900 dark:text-stone-100 flex items-center gap-2">
                  <TrendingUp className="w-4 h-4 text-brand-700 dark:text-brand-400" />
                  Seberapa lancar kandidat bergerak di pipeline?
                </h2>
                <span className="text-xs text-stone-500 dark:text-stone-400 tabular-nums">
                  Total: {totalCandidates} kandidat
                </span>
              </div>
              <div className="space-y-3">
                {FUNNEL_STAGES.map((stage) => {
                  const count = overview.pipeline_funnel?.[stage.key] ?? 0;
                  const widthPct = Math.round((count / maxFunnelCount) * 100);
                  const convPct =
                    totalCandidates > 0 ? Math.round((count / totalCandidates) * 100) : 0;
                  return (
                    <div key={stage.key} className="space-y-1">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-medium text-stone-700 dark:text-stone-300">
                          {stage.label}
                        </span>
                        <span className="text-stone-500 dark:text-stone-400 tabular-nums">
                          <strong className="text-stone-900 dark:text-stone-100">{count}</strong> kandidat ({convPct}%)
                        </span>
                      </div>
                      <div className="w-full h-2.5 rounded-full bg-stone-100 dark:bg-stone-800 overflow-hidden">
                        <div
                          className={`h-full rounded-full ${stage.color} transition-all duration-500 ease-out`}
                          style={{ width: `${count > 0 ? Math.max(widthPct, 4) : 0}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            <div className="surface-card p-5 space-y-4 flex flex-col justify-between">
              <div className="space-y-3">
                <h2 className="text-sm font-semibold text-stone-900 dark:text-stone-100">
                  Bagaimana kualitas kecocokan kandidat?
                </h2>
                {totalTiered === 0 ? (
                  <p className="text-xs text-stone-500 dark:text-stone-400 py-6 text-center">
                    Belum ada hasil screening CV untuk diringkas.
                  </p>
                ) : (
                  <>
                    <div className="w-full h-3.5 rounded-full overflow-hidden flex bg-stone-100 dark:bg-stone-800">
                      <div
                        className="bg-emerald-600 h-full transition-all duration-500 ease-out"
                        style={{ width: `${(strongMatch / totalTiered) * 100}%` }}
                        title={`Strong Match: ${strongMatch}`}
                      />
                      <div
                        className="bg-amber-400 h-full transition-all duration-500 ease-out"
                        style={{ width: `${(potentialMatch / totalTiered) * 100}%` }}
                        title={`Potential: ${potentialMatch}`}
                      />
                      <div
                        className="bg-stone-400 h-full transition-all duration-500 ease-out"
                        style={{ width: `${(needsReview / totalTiered) * 100}%` }}
                        title={`Needs Review: ${needsReview}`}
                      />
                    </div>
                    <div className="space-y-2 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="flex items-center gap-2 text-stone-700 dark:text-stone-300">
                          <span className="w-2.5 h-2.5 rounded-full bg-emerald-600" />
                          Strong Match
                        </span>
                        <span className="font-semibold text-stone-900 dark:text-stone-100 tabular-nums">
                          {strongMatch}
                        </span>
                      </div>
                      <div className="flex items-center justify-between">
                        <span className="flex items-center gap-2 text-stone-700 dark:text-stone-300">
                          <span className="w-2.5 h-2.5 rounded-full bg-amber-400" />
                          Potential
                        </span>
                        <span className="font-semibold text-stone-900 dark:text-stone-100 tabular-nums">
                          {potentialMatch}
                        </span>
                      </div>
                      <div className="flex items-center justify-between">
                        <span className="flex items-center gap-2 text-stone-700 dark:text-stone-300">
                          <span className="w-2.5 h-2.5 rounded-full bg-stone-400" />
                          Needs Review
                        </span>
                        <span className="font-semibold text-stone-900 dark:text-stone-100 tabular-nums">
                          {needsReview}
                        </span>
                      </div>
                    </div>
                  </>
                )}
              </div>
              <div className="pt-3 border-t border-stone-200 dark:border-stone-800 flex items-center justify-between text-xs text-stone-500 dark:text-stone-400 tabular-nums">
                <span>Rejected: {overview.pipeline_funnel?.rejected ?? 0}</span>
                <span>On Hold: {overview.pipeline_funnel?.on_hold ?? 0}</span>
              </div>
            </div>
          </div>
        </>
      ) : null}

      {jobs.length === 0 ? (
        <div className="surface-card p-10 text-center text-sm text-stone-500 dark:text-stone-400">
          Belum ada lowongan aktif.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {jobs.map((job) => (
            <div key={job.id} className="surface-card p-5 space-y-4">
              <div className="flex items-start justify-between">
                <div>
                  <h2 className="text-lg font-semibold text-stone-900 dark:text-stone-100">
                    {job.title}
                  </h2>
                  <p className="text-xs text-stone-500 dark:text-stone-400">
                    {job.department || "Umum"} · {job.level || "-"}
                  </p>
                </div>
                <span className="text-xs px-2.5 py-1 rounded-full bg-stone-100 text-stone-700 font-medium dark:bg-stone-800 dark:text-stone-300">
                  Rubrik: {job.rubric_status || "Belum ada"}
                </span>
              </div>

              <div className="grid grid-cols-3 gap-2 text-center bg-stone-50 dark:bg-stone-800/60 rounded-lg p-3 text-xs">
                <div>
                  <div className="text-lg font-bold text-stone-900 dark:text-stone-100 tabular-nums">
                    {job.candidate_count}
                  </div>
                  <div className="text-stone-500 dark:text-stone-400">Total CV</div>
                </div>
                <div>
                  <div className="text-lg font-bold text-emerald-700 dark:text-emerald-400 tabular-nums">
                    {job.strong_match_count}
                  </div>
                  <div className="text-stone-500 dark:text-stone-400">Strong Match</div>
                </div>
                <div>
                  <div className="text-lg font-bold text-brand-700 dark:text-brand-300 tabular-nums">
                    {job.shortlisted_count}
                  </div>
                  <div className="text-stone-500 dark:text-stone-400">Shortlisted</div>
                </div>
              </div>

              <div className="flex flex-wrap gap-2 pt-1">
                <Link
                  to={`/jobs/${job.id}/rubric`}
                  className="btn-secondary flex-1 inline-flex items-center justify-center gap-1.5 text-xs"
                >
                  <ClipboardList className="w-4 h-4" />
                  JD & Rubrik
                </Link>
                <Link
                  to={`/jobs/${job.id}/screening`}
                  className="btn-primary flex-1 inline-flex items-center justify-center gap-1.5 text-xs"
                >
                  <Users className="w-4 h-4" />
                  Screening CV
                </Link>
                <Link
                  to={`/jobs/${job.id}/interviews`}
                  className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg border border-brand-200 text-brand-700 text-xs font-medium hover:bg-brand-50 transition-colors dark:border-brand-800 dark:text-brand-300 dark:hover:bg-brand-950/40"
                >
                  Interview
                </Link>
                <Link
                  to={`/jobs/${job.id}/scheduling`}
                  className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg border border-brand-200 text-brand-700 text-xs font-medium hover:bg-brand-50 transition-colors dark:border-brand-800 dark:text-brand-300 dark:hover:bg-brand-950/40"
                >
                  <Calendar className="w-4 h-4" />
                  Penjadwalan
                </Link>
              </div>

              {/* Quick-assign hiring manager dropdown (HR admin only) */}
              {isHrAdmin && (
                <div className="pt-1">
                  <select
                    value={job.assigned_hm_id ?? ""}
                    onChange={(e) =>
                      handleAssignHiringManager(
                        job.id,
                        e.target.value ? parseInt(e.target.value, 10) : null
                      )
                    }
                    className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm bg-white text-stone-800 focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-600 dark:bg-stone-900 dark:border-stone-700 dark:text-stone-100"
                    aria-label="Assign Hiring Manager"
                  >
                    <option value="" disabled>
                      -- Pilih Hiring Manager --
                    </option>
                    {hiringManagers.map((hm) => (
                      <option key={hm.id} value={hm.id}>
                        {hm.name} ({hm.email})
                      </option>
                    ))}
                  </select>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {showModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-stone-950/45 px-4"
          onClick={(e) => {
            if (e.target === e.currentTarget) setShowModal(false);
          }}
        >
          <form
            onSubmit={handleCreate}
            role="dialog"
            aria-modal="true"
            aria-labelledby="create-job-modal-title"
            className="modal-enter w-full max-w-lg surface-card p-6 space-y-4 shadow-xl"
          >
            <h2
              id="create-job-modal-title"
              className="text-lg font-semibold text-stone-900 dark:text-stone-100"
            >
              Buat Lowongan Baru
            </h2>
            <input
              required
              placeholder="Judul Posisi (mis. Backend Engineer)"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm text-stone-800 focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-600 dark:bg-stone-900 dark:border-stone-700 dark:text-stone-100"
            />
            <div className="grid grid-cols-2 gap-3">
              <input
                placeholder="Departemen (mis. Engineering)"
                value={department}
                onChange={(e) => setDepartment(e.target.value)}
                className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm text-stone-800 focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-600 dark:bg-stone-900 dark:border-stone-700 dark:text-stone-100"
              />
              <input
                placeholder="Level (mis. Senior)"
                value={level}
                onChange={(e) => setLevel(e.target.value)}
                className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm text-stone-800 focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-600 dark:bg-stone-900 dark:border-stone-700 dark:text-stone-100"
              />
            </div>
            <textarea
              rows={4}
              placeholder="Brief singkat kebutuhan hiring manager..."
              value={jdMarkdown}
              onChange={(e) => setJdMarkdown(e.target.value)}
              className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm text-stone-800 focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-600 dark:bg-stone-900 dark:border-stone-700 dark:text-stone-100"
            />
            {isHrAdmin && (
              <div>
                <label
                  htmlFor="assign-hiring-manager"
                  className="block text-sm text-stone-600 dark:text-stone-400 font-medium mb-1"
                >
                  Assign Hiring Manager
                </label>
                <select
                  id="assign-hiring-manager"
                  value={selectedHmId ?? ""}
                  onChange={(e) =>
                    setSelectedHmId(e.target.value ? parseInt(e.target.value, 10) : null)
                  }
                  className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm bg-white text-stone-800 focus:outline-none focus:ring-2 focus:ring-brand-500/30 focus:border-brand-600 dark:bg-stone-900 dark:border-stone-700 dark:text-stone-100"
                >
                  <option value="" disabled>
                    -- Pilih Hiring Manager --
                  </option>
                  {hiringManagers.map((hm) => (
                    <option key={hm.id} value={hm.id}>
                      {hm.name} ({hm.email})
                    </option>
                  ))}
                </select>
              </div>
            )}
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowModal(false)}
                className="btn-secondary text-sm"
              >
                Batal
              </button>
              <button type="submit" className="btn-primary text-sm">
                Simpan
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
