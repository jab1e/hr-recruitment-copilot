import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Calendar, ClipboardList, Plus, Users } from "lucide-react";
import { apiFetch } from "../api/client";
import { useAuth } from "../hooks/useAuth";
import type { JobWithStats, User } from "../types";

export function JobsDashboardPage() {
  const { user } = useAuth();
  const isHrAdmin = user?.role === "hr_admin";
  const [jobs, setJobs] = useState<JobWithStats[]>([]);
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

  async function loadHiringManagers() {
    const users = await apiFetch<User[]>("/auth/users");
    const activeHMs = users.filter((u) => u.role === "hiring_manager" && u.is_active);
    setHiringManagers(activeHMs);
  }

  useEffect(() => {
    loadJobs();
    if (isHrAdmin) {
      loadHiringManagers();
    }
  }, [isHrAdmin]);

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
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Daftar Lowongan & Pipeline</h1>
          <p className="text-sm text-slate-500">
            Kelola rubrik kompetensi dan screening kandidat berbasis bukti CV.
          </p>
        </div>
        {isHrAdmin && (
          <button
            onClick={() => setShowModal(true)}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700"
          >
            <Plus className="w-4 h-4" />
            Buat Lowongan
          </button>
        )}
      </div>

      {jobs.length === 0 ? (
        <div className="bg-white border border-slate-200 rounded-xl p-10 text-center text-sm text-slate-500">
          Belum ada lowongan aktif.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {jobs.map((job) => (
            <div
              key={job.id}
              className="bg-white border border-slate-200 rounded-xl p-5 space-y-4"
            >
              <div className="flex items-start justify-between">
                <div>
                  <h2 className="text-lg font-semibold text-slate-900">{job.title}</h2>
                  <p className="text-xs text-slate-500">
                    {job.department || "Umum"} • {job.level || "-"}
                  </p>
                </div>
                <span className="text-xs px-2.5 py-1 rounded-full bg-slate-100 text-slate-700 font-medium">
                  Rubrik: {job.rubric_status || "Belum ada"}
                </span>
              </div>

              <div className="grid grid-cols-3 gap-2 text-center bg-slate-50 rounded-lg p-3 text-xs">
                <div>
                  <div className="text-lg font-bold text-slate-900">{job.candidate_count}</div>
                  <div className="text-slate-500">Total CV</div>
                </div>
                <div>
                  <div className="text-lg font-bold text-emerald-600">{job.strong_match_count}</div>
                  <div className="text-slate-500">Strong Match</div>
                </div>
                <div>
                  <div className="text-lg font-bold text-indigo-600">{job.shortlisted_count}</div>
                  <div className="text-slate-500">Shortlisted</div>
                </div>
              </div>

              <div className="flex flex-wrap gap-2 pt-1">
                <Link
                  to={`/jobs/${job.id}/rubric`}
                  className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 text-xs font-medium hover:bg-slate-50"
                >
                  <ClipboardList className="w-4 h-4" />
                  JD & Rubrik
                </Link>
                <Link
                  to={`/jobs/${job.id}/screening`}
                  className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg bg-indigo-600 text-white text-xs font-medium hover:bg-indigo-700"
                >
                  <Users className="w-4 h-4" />
                  Screening CV
                </Link>
                <Link
                  to={`/jobs/${job.id}/interviews`}
                  className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg border border-indigo-200 text-indigo-700 text-xs font-medium hover:bg-indigo-50"
                >
                  Interview
                </Link>
                <Link
                  to={`/jobs/${job.id}/scheduling`}
                  className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg border border-indigo-200 text-indigo-700 text-xs font-medium hover:bg-indigo-50"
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
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white shadow-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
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
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 px-4">
          <form
            onSubmit={handleCreate}
            className="w-full max-w-lg bg-white rounded-xl p-6 space-y-4 shadow-xl"
          >
            <h2 className="text-lg font-semibold text-slate-900">Buat Lowongan Baru</h2>
            <input
              required
              placeholder="Judul Posisi (mis. Backend Engineer)"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <div className="grid grid-cols-2 gap-3">
              <input
                placeholder="Departemen (mis. Engineering)"
                value={department}
                onChange={(e) => setDepartment(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                placeholder="Level (mis. Senior)"
                value={level}
                onChange={(e) => setLevel(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <textarea
              rows={4}
              placeholder="Brief singkat kebutuhan hiring manager..."
              value={jdMarkdown}
              onChange={(e) => setJdMarkdown(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            {isHrAdmin && (
              <div>
                <label
                  htmlFor="assign-hiring-manager"
                  className="block text-sm text-slate-600 font-medium mb-1"
                >
                  Assign Hiring Manager
                </label>
                <select
                  id="assign-hiring-manager"
                  value={selectedHmId ?? ""}
                  onChange={(e) =>
                    setSelectedHmId(e.target.value ? parseInt(e.target.value, 10) : null)
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white shadow-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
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
                className="px-4 py-2 rounded-lg border border-slate-300 text-sm"
              >
                Batal
              </button>
              <button
                type="submit"
                className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium"
              >
                Simpan
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
