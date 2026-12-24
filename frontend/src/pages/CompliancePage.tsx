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
    { label: "Kedaluwarsa Siap Hapus", value: preview?.expired_count ?? 0, tone: "text-rose-700 dark:text-rose-400" },
    { label: "Kedaluwarsa <= 14 Hari", value: preview?.expiring_soon_count ?? 0, tone: "text-amber-700 dark:text-amber-400" },
    { label: "Total Berkas Terpantau", value: preview?.active_tracked_count ?? 0, tone: "text-stone-900 dark:text-stone-100" },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-stone-900 dark:text-stone-100 tracking-tight">Kepatuhan &amp; Audit (UU PDP)</h1>
        <p className="text-sm text-stone-500 dark:text-stone-400 mt-1">
          Pantau retensi data pribadi dan telusuri jejak aktivitas sistem.
        </p>
      </div>

      {message && (
        <div className="p-3 rounded-lg border border-brand-200 dark:border-brand-800 bg-brand-50 dark:bg-brand-950/60 text-brand-800 dark:text-brand-200 text-sm">
          {message}
        </div>
      )}

      {/* Monitor Retensi UU PDP */}
      <section className="surface-card p-5 space-y-5">
        <div className="flex items-center justify-between gap-3 flex-wrap">
          <div>
            <h2 className="font-semibold text-stone-900 dark:text-stone-100">Monitor Retensi UU PDP</h2>
            <p className="text-xs text-stone-500 dark:text-stone-400 mt-1">
              Berkas yang terpantau otomatis dihapus setelah batas retensi (
              <span className="tabular-nums font-medium">{preview?.retention_days ?? 90}</span> hari).
            </p>
          </div>
          <button
            type="button"
            onClick={runPurge}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-rose-600 text-white text-sm font-medium hover:bg-rose-700 transition-colors"
          >
            <Trash2 className="w-4 h-4" />
            Jalankan Purge Retensi
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 border-y border-stone-200 dark:border-stone-800 divide-y sm:divide-y-0 sm:divide-x divide-stone-200 dark:divide-stone-800">
          {stats.map((s) => (
            <div key={s.label} className="py-4 sm:px-5 first:sm:pl-0 last:sm:pr-0">
              <p className="text-xs text-stone-500 dark:text-stone-400">{s.label}</p>
              <p className={`text-2xl font-bold mt-1 tabular-nums ${s.tone}`}>{s.value}</p>
            </div>
          ))}
        </div>

        <div className="overflow-x-auto">
          {!preview || preview.items.length === 0 ? (
            <p className="text-sm text-stone-500 dark:text-stone-400 py-4">Tidak ada berkas yang terpantau saat ini.</p>
          ) : (
            <table className="w-full text-sm text-stone-700 dark:text-stone-300 tabular-nums">
              <thead className="text-stone-500 dark:text-stone-400 border-b border-stone-200 dark:border-stone-800 text-xs uppercase tracking-wide">
                <tr>
                  <th className="text-left py-2.5 pr-3 font-medium">Kategori</th>
                  <th className="text-left py-2.5 pr-3 font-medium">Berkas</th>
                  <th className="text-left py-2.5 pr-3 font-medium">ID</th>
                  <th className="text-left py-2.5 pr-3 font-medium">Kedaluwarsa (WIB)</th>
                  <th className="text-left py-2.5 pr-3 font-medium">Sisa Hari</th>
                  <th className="text-left py-2.5 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100 dark:divide-stone-800/70">
                {preview.items.map((item) => (
                  <tr
                    key={`${item.category}-${item.record_id}`}
                    className="hover:bg-stone-50 dark:hover:bg-stone-800/50 transition-colors"
                  >
                    <td className="py-2.5 pr-3">{CATEGORY_LABELS[item.category] ?? item.category}</td>
                    <td className="py-2.5 pr-3 font-medium text-stone-900 dark:text-stone-100">{item.label}</td>
                    <td className="py-2.5 pr-3 font-mono text-xs text-stone-600 dark:text-stone-400">#{item.record_id}</td>
                    <td className="py-2.5 pr-3 font-mono text-xs whitespace-nowrap">{wib(item.expires_at)}</td>
                    <td className="py-2.5 pr-3 tabular-nums">{item.days_remaining}</td>
                    <td className="py-2.5">
                      {item.is_expired ? (
                        <span className="px-2 py-0.5 rounded-full bg-rose-50 dark:bg-rose-950/60 text-rose-700 dark:text-rose-300 text-xs font-medium">
                          Kedaluwarsa
                        </span>
                      ) : item.days_remaining <= 14 ? (
                        <span className="px-2 py-0.5 rounded-full bg-amber-50 dark:bg-amber-950/60 text-amber-700 dark:text-amber-300 text-xs font-medium">
                          Segera
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded-full bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 text-xs font-medium">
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
      <section className="surface-card p-5 space-y-5">
        <div className="flex items-center justify-between gap-3 flex-wrap">
          <div>
            <h2 className="font-semibold text-stone-900 dark:text-stone-100">Audit Log Viewer</h2>
            <p className="text-xs text-stone-500 dark:text-stone-400 mt-1">
              Filter dan ekspor jejak aktivitas (aksi sensitif tercatat).
            </p>
          </div>
          <button
            type="button"
            onClick={() => void exportCsv()}
            className="btn-secondary inline-flex items-center gap-1.5 text-sm"
          >
            <Download className="w-4 h-4" />
            Ekspor CSV
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 pt-1">
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-stone-600 dark:text-stone-400">Aksi</span>
            <select
              value={filters.action}
              onChange={(e) => setFilters({ ...filters, action: e.target.value })}
              className="w-full rounded-lg border border-stone-300 dark:border-stone-700 px-3 py-2 text-sm bg-white dark:bg-stone-900 text-stone-900 dark:text-stone-100 focus:outline-none focus:ring-2 focus:ring-brand-500"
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
            <span className="mb-1 block text-xs font-medium text-stone-600 dark:text-stone-400">Tipe Target</span>
            <select
              value={filters.target_type}
              onChange={(e) => setFilters({ ...filters, target_type: e.target.value })}
              className="w-full rounded-lg border border-stone-300 dark:border-stone-700 px-3 py-2 text-sm bg-white dark:bg-stone-900 text-stone-900 dark:text-stone-100 focus:outline-none focus:ring-2 focus:ring-brand-500"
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
            <span className="mb-1 block text-xs font-medium text-stone-600 dark:text-stone-400">Dari Tanggal</span>
            <input
              type="date"
              value={filters.date_from}
              onChange={(e) => setFilters({ ...filters, date_from: e.target.value })}
              className="w-full rounded-lg border border-stone-300 dark:border-stone-700 px-3 py-2 text-sm bg-white dark:bg-stone-900 text-stone-900 dark:text-stone-100 focus:outline-none focus:ring-2 focus:ring-brand-500"
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-stone-600 dark:text-stone-400">Sampai Tanggal</span>
            <input
              type="date"
              value={filters.date_to}
              onChange={(e) => setFilters({ ...filters, date_to: e.target.value })}
              className="w-full rounded-lg border border-stone-300 dark:border-stone-700 px-3 py-2 text-sm bg-white dark:bg-stone-900 text-stone-900 dark:text-stone-100 focus:outline-none focus:ring-2 focus:ring-brand-500"
            />
          </label>
        </div>

        <div className="flex gap-2 pb-1">
          <button
            type="button"
            onClick={() => void loadLogs()}
            className="btn-primary inline-flex items-center gap-1.5 text-sm"
          >
            <Filter className="w-4 h-4" />
            Terapkan Filter
          </button>
          <button
            type="button"
            onClick={resetFilters}
            className="btn-secondary inline-flex items-center gap-1.5 text-sm"
          >
            <RotateCcw className="w-4 h-4" />
            Reset
          </button>
        </div>

        <div className="overflow-x-auto">
          {logs.length === 0 ? (
            <p className="text-sm text-stone-500 dark:text-stone-400 py-4">Tidak ada audit log yang cocok.</p>
          ) : (
            <table className="w-full text-sm text-stone-700 dark:text-stone-300 tabular-nums">
              <thead className="text-stone-500 dark:text-stone-400 border-b border-stone-200 dark:border-stone-800 text-xs uppercase tracking-wide">
                <tr>
                  <th className="text-left py-2.5 pr-3 font-medium">Waktu (WIB)</th>
                  <th className="text-left py-2.5 pr-3 font-medium">Actor ID</th>
                  <th className="text-left py-2.5 pr-3 font-medium">Aksi</th>
                  <th className="text-left py-2.5 pr-3 font-medium">Target</th>
                  <th className="text-left py-2.5 font-medium">Detail</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100 dark:divide-stone-800/70">
                {logs.map((log) => (
                  <tr
                    key={log.id}
                    className="hover:bg-stone-50 dark:hover:bg-stone-800/50 transition-colors align-top"
                  >
                    <td className="py-2.5 pr-3 font-mono text-xs text-stone-600 dark:text-stone-400 whitespace-nowrap">
                      {wib(log.timestamp)}
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-xs text-stone-600 dark:text-stone-400">
                      {log.actor_id ?? "-"}
                    </td>
                    <td className="py-2.5 pr-3">
                      <span className="inline-block px-2 py-0.5 rounded bg-brand-50 dark:bg-brand-950/60 text-brand-700 dark:text-brand-300 border border-brand-200/70 dark:border-brand-800/70 text-xs font-mono font-medium">
                        {log.action}
                      </span>
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-xs text-stone-700 dark:text-stone-300 whitespace-nowrap">
                      {log.target_type ? `${log.target_type}${log.target_id != null ? ` #${log.target_id}` : ""}` : "-"}
                    </td>
                    <td className="py-2.5 max-w-sm">
                      <span
                        className="block truncate text-xs font-mono text-stone-500 dark:text-stone-400"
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
