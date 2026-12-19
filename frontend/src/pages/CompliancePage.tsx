import React, { useEffect, useState } from "react";
import { Download, Filter, RotateCcw, Trash2 } from "lucide-react";
import { apiFetch, downloadBlob } from "../api/client";
import type { AuditLog, RetentionPreview } from "../types";

const ACTION_OPTIONS = [
  "reveal_pii",
  "stage_change",
  "rubric_lock",
  "auto_purge",
  "audio_purge",
  "onboarding_purge",
  "invite_sent",
  "slot_booked",
  "scorecard_finalize",
  "hr_letter_generated",
  "policy_uploaded",
  "onboarding_created",
];

const TARGET_OPTIONS = ["CVFile", "Interview", "OnboardingDocument", "Candidate", "Job", "User"];

const CATEGORY_LABELS: Record<string, string> = {
  cv_file: "File CV",
  interview_audio: "Audio Wawancara",
  onboarding_document: "Dokumen Onboarding",
};

function wib(iso: string): string {
  if (!iso) return "-";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("id-ID", { timeZone: "Asia/Jakarta" });
}

function buildQuery(filters: { action: string; target_type: string; date_from: string; date_to: string }): string {
  const params = new URLSearchParams();
  if (filters.action) params.set("action", filters.action);
  if (filters.target_type) params.set("target_type", filters.target_type);
  if (filters.date_from) params.set("date_from", filters.date_from);
  if (filters.date_to) params.set("date_to", filters.date_to);
  const q = params.toString();
  return q ? `?${q}` : "";
}

export function CompliancePage() {
  const [preview, setPreview] = useState<RetentionPreview | null>(null);
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [filters, setFilters] = useState({ action: "", target_type: "", date_from: "", date_to: "" });

  async function loadRetention() {
    try {
      setPreview(await apiFetch<RetentionPreview>("/settings/retention/preview"));
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Gagal memuat pratinjau retensi.");
    }
  }

  async function loadLogs(next = filters) {
    try {
      setLogs(await apiFetch<AuditLog[]>(`/settings/audit-logs${buildQuery(next)}`));
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Gagal memuat audit log.");
    }
  }

  useEffect(() => {
    void loadRetention();
    void loadLogs({ action: "", target_type: "", date_from: "", date_to: "" });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function runPurge() {
    if (!window.confirm("Jalankan purge retensi? Data kedaluwarsa akan dihapus permanen.")) return;
    void (async () => {
      try {
        await apiFetch("/settings/retention/run", { method: "POST" });
        await loadRetention();
        await loadLogs();
        setMessage("Purge retensi selesai dijalankan.");
      } catch (err) {
        setMessage(err instanceof Error ? err.message : "Gagal menjalankan purge retensi.");
      }
    })();
  }

  function resetFilters() {
    const empty = { action: "", target_type: "", date_from: "", date_to: "" };
    setFilters(empty);
    void loadLogs(empty);
  }

  async function exportCsv() {
    try {
      await downloadBlob(`/settings/audit-logs/export/csv${buildQuery(filters)}`, "audit_logs.csv");
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Gagal mengekspor audit log.");
    }
  }

  const stats = [
    { label: "Kedaluwarsa Siap Hapus", value: preview?.expired_count ?? 0, tone: "text-rose-600" },
    { label: "Kedaluwarsa <= 14 Hari", value: preview?.expiring_soon_count ?? 0, tone: "text-amber-600" },
    { label: "Total Berkas Terpantau", value: preview?.active_tracked_count ?? 0, tone: "text-slate-900" },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Kepatuhan &amp; Audit (UU PDP)</h1>
        <p className="text-sm text-slate-500 mt-1">
          Pantau retensi data pribadi dan telusuri jejak aktivitas sistem.
        </p>
      </div>

      {message && <div className="p-3 rounded-lg bg-indigo-50 text-indigo-800 text-sm">{message}</div>}

      {/* Monitor Retensi UU PDP */}
      <section className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
        <div className="flex items-center justify-between gap-3 flex-wrap">
          <div>
            <h2 className="font-semibold text-slate-900">Monitor Retensi UU PDP</h2>
            <p className="text-xs text-slate-500 mt-1">
              Berkas yang terpantau otomatis dihapus setelah batas retensi ({preview?.retention_days ?? 90} hari).
            </p>
          </div>
          <button
            type="button"
            onClick={runPurge}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-rose-600 text-white text-sm font-medium hover:bg-rose-700"
          >
            <Trash2 className="w-4 h-4" />
            Jalankan Purge Retensi
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          {stats.map((s) => (
            <div key={s.label} className="border border-slate-200 rounded-lg p-4">
              <p className="text-xs text-slate-500">{s.label}</p>
              <p className={`text-2xl font-bold mt-1 ${s.tone}`}>{s.value}</p>
            </div>
          ))}
        </div>

        <div className="overflow-x-auto">
          {!preview || preview.items.length === 0 ? (
            <p className="text-sm text-slate-500">Tidak ada berkas yang terpantau saat ini.</p>
          ) : (
            <table className="w-full text-sm text-slate-600">
              <thead className="text-slate-500 border-b border-slate-100">
                <tr>
                  <th className="text-left py-2">Kategori</th>
                  <th className="text-left py-2">Berkas</th>
                  <th className="text-left py-2">ID</th>
                  <th className="text-left py-2">Kedaluwarsa (WIB)</th>
                  <th className="text-left py-2">Sisa Hari</th>
                  <th className="text-left py-2">Status</th>
                </tr>
              </thead>
              <tbody>
                {preview.items.map((item) => (
                  <tr key={`${item.category}-${item.record_id}`} className="border-b border-slate-100 hover:bg-slate-50">
                    <td className="py-2">{CATEGORY_LABELS[item.category] ?? item.category}</td>
                    <td className="py-2 font-medium">{item.label}</td>
                    <td className="py-2">{item.record_id}</td>
                    <td className="py-2">{wib(item.expires_at)}</td>
                    <td className="py-2">{item.days_remaining}</td>
                    <td className="py-2">
                      {item.is_expired ? (
                        <span className="px-2 py-0.5 rounded-full bg-rose-50 text-rose-700 text-xs font-medium">
                          Kedaluwarsa
                        </span>
                      ) : item.days_remaining <= 14 ? (
                        <span className="px-2 py-0.5 rounded-full bg-amber-50 text-amber-700 text-xs font-medium">
                          Segera
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 text-xs font-medium">
                          Aktif
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>

      {/* Audit Log Viewer */}
      <section className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
        <div className="flex items-center justify-between gap-3 flex-wrap">
          <div>
            <h2 className="font-semibold text-slate-900">Audit Log Viewer</h2>
            <p className="text-xs text-slate-500 mt-1">Filter dan ekspor jejak aktivitas (aksi sensitif tercatat).</p>
          </div>
          <button
            type="button"
            onClick={() => void exportCsv()}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-slate-300 text-sm hover:bg-slate-50"
          >
            <Download className="w-4 h-4" />
            Ekspor CSV
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">Aksi</span>
            <select
              value={filters.action}
              onChange={(e) => setFilters({ ...filters, action: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="">Semua aksi</option>
              {ACTION_OPTIONS.map((a) => (
                <option key={a} value={a}>
                  {a}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">Tipe Target</span>
            <select
              value={filters.target_type}
              onChange={(e) => setFilters({ ...filters, target_type: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="">Semua target</option>
              {TARGET_OPTIONS.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">Dari Tanggal</span>
            <input
              type="date"
              value={filters.date_from}
              onChange={(e) => setFilters({ ...filters, date_from: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">Sampai Tanggal</span>
            <input
              type="date"
              value={filters.date_to}
              onChange={(e) => setFilters({ ...filters, date_to: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </label>
        </div>

        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => void loadLogs()}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700"
          >
            <Filter className="w-4 h-4" />
            Terapkan Filter
          </button>
          <button
            type="button"
            onClick={resetFilters}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-slate-300 text-sm hover:bg-slate-50"
          >
            <RotateCcw className="w-4 h-4" />
            Reset
          </button>
        </div>

        <div className="overflow-x-auto">
          {logs.length === 0 ? (
            <p className="text-sm text-slate-500">Tidak ada audit log yang cocok.</p>
          ) : (
            <table className="w-full text-sm text-slate-600">
              <thead className="text-slate-500 border-b border-slate-100">
                <tr>
                  <th className="text-left py-2">Waktu (WIB)</th>
                  <th className="text-left py-2">Actor ID</th>
                  <th className="text-left py-2">Aksi</th>
                  <th className="text-left py-2">Target</th>
                  <th className="text-left py-2">Detail</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((log) => (
                  <tr key={log.id} className="border-b border-slate-100 hover:bg-slate-50 align-top">
                    <td className="py-2 whitespace-nowrap">{wib(log.timestamp)}</td>
                    <td className="py-2">{log.actor_id ?? "-"}</td>
                    <td className="py-2">
                      <span className="px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700 text-xs font-medium">
                        {log.action}
                      </span>
                    </td>
                    <td className="py-2">
                      {log.target_type ? `${log.target_type}${log.target_id != null ? ` #${log.target_id}` : ""}` : "-"}
                    </td>
                    <td className="py-2 max-w-sm">
                      <span
                        className="block truncate text-xs text-slate-500"
                        title={log.details_json ? JSON.stringify(log.details_json) : ""}
                      >
                        {log.details_json ? JSON.stringify(log.details_json) : "-"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>
    </div>
  );
}
