import React, { useEffect, useState } from "react";
import { CalendarDays, Check, X } from "lucide-react";
import { apiFetch } from "../api/client";
import type { EmployeeOut, LeaveBalanceOut, LeaveRequestOut } from "../types";

export function LeavesPage() {
  const [balances, setBalances] = useState<LeaveBalanceOut[]>([]);
  const [leaves, setLeaves] = useState<LeaveRequestOut[]>([]);
  const [employees, setEmployees] = useState<EmployeeOut[]>([]);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [form, setForm] = useState({
    employee_id: "",
    leave_type: "annual",
    start_date: new Date().toISOString().slice(0, 10),
    end_date: new Date().toISOString().slice(0, 10),
    reason: "",
  });

  async function loadAll() {
    const [b, l, e] = await Promise.all([
      apiFetch<LeaveBalanceOut[]>("/leaves/balances"),
      apiFetch<LeaveRequestOut[]>("/leaves"),
      apiFetch<EmployeeOut[]>("/employees"),
    ]);
    setBalances(b);
    setLeaves(l);
    setEmployees(e);
    if (!form.employee_id && e.length > 0) {
      setForm((prev) => ({ ...prev, employee_id: String(e[0].id) }));
    }
  }

  useEffect(() => {
    void loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/leaves", {
        method: "POST",
        body: JSON.stringify({
          employee_id: Number(form.employee_id),
          leave_type: form.leave_type,
          start_date: form.start_date,
          end_date: form.end_date,
          reason: form.reason,
        }),
      });
      setForm((prev) => ({ ...prev, reason: "" }));
      setStatusMsg("Pengajuan cuti/izin berhasil dikirim.");
      await loadAll();
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : "Gagal mengajukan cuti.");
    }
  }

  async function decide(id: number, decision: "approved" | "rejected") {
    try {
      await apiFetch(`/leaves/${id}/decision`, {
        method: "PATCH",
        body: JSON.stringify({ decision }),
      });
      setStatusMsg(`Pengajuan #${id} telah di-${decision === "approved" ? "setujui" : "tolak"}.`);
      await loadAll();
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : "Gagal memproses keputusan.");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <CalendarDays className="w-6 h-6 text-indigo-600" />
          Manajemen Cuti &amp; Izin
        </h1>
        <p className="text-sm text-slate-500">
          Kuota cuti tahunan otomatis (12 hari kerja/tahun) dengan approval HR / Hiring Manager.
        </p>
      </div>

      {statusMsg && (
        <div className="rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-sm text-indigo-800">
          {statusMsg}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <form onSubmit={handleSubmit} className="bg-white border border-slate-200 rounded-xl p-5 space-y-3">
          <h2 className="font-semibold text-slate-900">Ajukan Cuti / Izin</h2>
          <select
            required
            value={form.employee_id}
            onChange={(e) => setForm({ ...form, employee_id: e.target.value })}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
          >
            <option value="">-- Pilih Karyawan --</option>
            {employees.map((emp) => (
              <option key={emp.id} value={emp.id}>
                {emp.full_name} ({emp.employee_code})
              </option>
            ))}
          </select>
          <select
            value={form.leave_type}
            onChange={(e) => setForm({ ...form, leave_type: e.target.value })}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
          >
            <option value="annual">Cuti Tahunan</option>
            <option value="sick">Izin Sakit</option>
            <option value="unpaid">Cuti Di Luar Tanggungan</option>
            <option value="special">Cuti Khusus</option>
          </select>
          <div className="grid grid-cols-2 gap-2">
            <input
              type="date"
              required
              value={form.start_date}
              onChange={(e) => setForm({ ...form, start_date: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              type="date"
              required
              value={form.end_date}
              onChange={(e) => setForm({ ...form, end_date: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <textarea
            required
            rows={2}
            placeholder="Alasan cuti/izin..."
            value={form.reason}
            onChange={(e) => setForm({ ...form, reason: e.target.value })}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            disabled={!employees.length}
            className="w-full py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
          >
            Kirim Pengajuan
          </button>
        </form>

        <div className="lg:col-span-2 bg-white border border-slate-200 rounded-xl overflow-x-auto">
          <div className="px-5 py-3 border-b border-slate-200 font-semibold text-sm text-slate-900">
            Saldo Cuti Tahunan
          </div>
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-xs text-slate-600 uppercase">
              <tr>
                <th className="px-4 py-2 text-left">Karyawan</th>
                <th className="px-4 py-2 text-center">Kuota</th>
                <th className="px-4 py-2 text-center">Terpakai</th>
                <th className="px-4 py-2 text-center">Pending</th>
                <th className="px-4 py-2 text-center">Sisa</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {balances.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-6 text-center text-slate-500">
                    Belum ada karyawan aktif.
                  </td>
                </tr>
              ) : (
                balances.map((b) => (
                  <tr key={b.employee_id}>
                    <td className="px-4 py-2 font-medium text-slate-900">{b.employee_name}</td>
                    <td className="px-4 py-2 text-center">{b.quota_days}</td>
                    <td className="px-4 py-2 text-center">{b.used_days}</td>
                    <td className="px-4 py-2 text-center">{b.pending_days}</td>
                    <td className="px-4 py-2 text-center font-semibold text-emerald-600">
                      {b.remaining_days}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl overflow-x-auto">
        <div className="px-5 py-3 border-b border-slate-200 font-semibold text-sm text-slate-900">
          Daftar Pengajuan Cuti / Izin
        </div>
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-xs text-slate-600 uppercase">
            <tr>
              <th className="px-4 py-2 text-left">Karyawan</th>
              <th className="px-4 py-2 text-left">Jenis</th>
              <th className="px-4 py-2 text-left">Tanggal</th>
              <th className="px-4 py-2 text-center">Hari</th>
              <th className="px-4 py-2 text-left">Alasan</th>
              <th className="px-4 py-2 text-left">Status</th>
              <th className="px-4 py-2 text-right">Aksi</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {leaves.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-6 text-center text-slate-500">
                  Belum ada pengajuan cuti/izin.
                </td>
              </tr>
            ) : (
              leaves.map((l) => (
                <tr key={l.id}>
                  <td className="px-4 py-2 font-medium text-slate-900">{l.employee_name}</td>
                  <td className="px-4 py-2 text-xs uppercase">{l.leave_type}</td>
                  <td className="px-4 py-2 text-xs text-slate-600">
                    {l.start_date} s/d {l.end_date}
                  </td>
                  <td className="px-4 py-2 text-center">{l.days_count}</td>
                  <td className="px-4 py-2 text-xs text-slate-600">{l.reason}</td>
                  <td className="px-4 py-2 text-xs font-medium">{l.status}</td>
                  <td className="px-4 py-2 text-right">
                    {l.status === "pending" && (
                      <div className="inline-flex gap-1">
                        <button
                          onClick={() => decide(l.id, "approved")}
                          className="inline-flex items-center gap-1 px-2 py-1 rounded bg-emerald-600 text-white text-xs hover:bg-emerald-700"
                        >
                          <Check className="w-3 h-3" /> Setujui
                        </button>
                        <button
                          onClick={() => decide(l.id, "rejected")}
                          className="inline-flex items-center gap-1 px-2 py-1 rounded bg-rose-600 text-white text-xs hover:bg-rose-700"
                        >
                          <X className="w-3 h-3" /> Tolak
                        </button>
                      </div>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
