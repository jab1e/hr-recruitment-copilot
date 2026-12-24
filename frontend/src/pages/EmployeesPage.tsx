import React, { useEffect, useState } from "react";
import { Bell, Plus, Users } from "lucide-react";
import { apiFetch } from "../api/client";
import { useAuth } from "../hooks/useAuth";
import type { EmployeeOut } from "../types";

export function EmployeesPage() {
  const { user } = useAuth();
  const isHrAdmin = user?.role === "hr_admin";
  const [employees, setEmployees] = useState<EmployeeOut[]>([]);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [showAdd, setShowAdd] = useState(false);
  const [form, setForm] = useState({
    full_name: "",
    position_title: "",
    department: "",
    employment_type: "pkwt",
    start_date: new Date().toISOString().slice(0, 10),
    probation_end_date: "",
    contract_end_date: "",
    annual_leave_quota: 12,
  });

  async function loadEmployees() {
    const data = await apiFetch<EmployeeOut[]>("/employees");
    setEmployees(data);
  }

  useEffect(() => {
    void loadEmployees();
  }, []);

  async function handleAdd(e: React.FormEvent) {
    e.preventDefault();
    await apiFetch("/employees", {
      method: "POST",
      body: JSON.stringify({
        ...form,
        department: form.department || null,
        probation_end_date: form.probation_end_date || null,
        contract_end_date: form.contract_end_date || null,
      }),
    });
    setShowAdd(false);
    setStatusMsg("Karyawan baru berhasil ditambahkan.");
    await loadEmployees();
  }

  async function runReminders() {
    const res = await apiFetch<{ scanned: number; h30_sent: number; h7_sent: number }>(
      "/employees/reminders/run",
      { method: "POST" }
    );
    setStatusMsg(
      `Reminder selesai (${res.scanned} karyawan dicek): ${res.h7_sent} alert H-7, ${res.h30_sent} alert H-30 dikirim.`
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-stone-900 dark:text-stone-100 flex items-center gap-2 tracking-tight">
            <Users className="w-6 h-6 text-brand-600 dark:text-brand-400" />
            Direktori Karyawan Aktif
          </h1>
          <p className="text-sm text-stone-500 dark:text-stone-400">
            Pantau status kerja, masa probation, kontrak PKWT, dan alert otomatis H-30 / H-7.
          </p>
        </div>
        {isHrAdmin && (
          <div className="flex flex-wrap gap-2">
            <button
              onClick={runReminders}
              className="btn-secondary inline-flex items-center gap-1.5 text-sm"
            >
              <Bell className="w-4 h-4" />
              Jalankan Reminder H-30/H-7
            </button>
            <button
              onClick={() => setShowAdd(true)}
              className="btn-primary inline-flex items-center gap-1.5 text-sm"
            >
              <Plus className="w-4 h-4" />
              Tambah Karyawan
            </button>
          </div>
        )}
      </div>

      {statusMsg && (
        <div className="rounded-lg border border-brand-200 dark:border-brand-800 bg-brand-50 dark:bg-brand-950/60 px-4 py-2.5 text-sm text-brand-800 dark:text-brand-200">
          {statusMsg}
        </div>
      )}

      <div className="surface-card overflow-x-auto">
        <table className="w-full text-sm tabular-nums">
          <thead className="bg-stone-50 dark:bg-stone-800/60 text-xs text-stone-600 dark:text-stone-400 uppercase tracking-wide border-b border-stone-200 dark:border-stone-800">
            <tr>
              <th className="px-4 py-3 text-left font-medium">Kode</th>
              <th className="px-4 py-3 text-left font-medium">Nama</th>
              <th className="px-4 py-3 text-left font-medium">Jabatan / Dept</th>
              <th className="px-4 py-3 text-left font-medium">Tipe</th>
              <th className="px-4 py-3 text-left font-medium">Akhir Kontrak / Probation</th>
              <th className="px-4 py-3 text-left font-medium">Alert</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-stone-200 dark:divide-stone-800">
            {employees.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-stone-500 dark:text-stone-400">
                  Belum ada data karyawan aktif.
                </td>
              </tr>
            ) : (
              employees.map((emp) => (
                <tr key={emp.id} className="hover:bg-stone-50 dark:hover:bg-stone-800/40 transition-colors">
                  <td className="px-4 py-3 font-mono text-xs text-stone-600 dark:text-stone-400">{emp.employee_code}</td>
                  <td className="px-4 py-3 font-medium text-stone-900 dark:text-stone-100">{emp.full_name}</td>
                  <td className="px-4 py-3 text-stone-600 dark:text-stone-400">
                    {emp.position_title}
                    {emp.department ? ` / ${emp.department}` : ""}
                  </td>
                  <td className="px-4 py-3 uppercase text-xs font-mono font-medium text-stone-700 dark:text-stone-300">
                    {emp.employment_type}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-stone-600 dark:text-stone-400">
                    {emp.contract_end_date || emp.probation_end_date || "-"}
                  </td>
                  <td className="px-4 py-3">
                    {emp.alert_level === "h7" ? (
                      <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-rose-100 dark:bg-rose-950/60 text-rose-800 dark:text-rose-300">
                        H-7 Mendesak
                      </span>
                    ) : emp.alert_level === "h30" ? (
                      <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-amber-100 dark:bg-amber-950/60 text-amber-800 dark:text-amber-300">
                        H-30 Segera
                      </span>
                    ) : (
                      <span className="text-xs text-stone-400 dark:text-stone-500">Aman</span>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {showAdd && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-stone-900/50 px-4">
          <form onSubmit={handleAdd} className="w-full max-w-lg surface-card p-6 space-y-3 shadow-xl">
            <h2 className="text-lg font-semibold text-stone-900 dark:text-stone-100">Tambah Karyawan Aktif</h2>
            <input
              required
              placeholder="Nama Lengkap"
              value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })}
              className="w-full rounded-lg border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 text-stone-900 dark:text-stone-100 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
            />
            <div className="grid grid-cols-2 gap-3">
              <input
                required
                placeholder="Jabatan"
                value={form.position_title}
                onChange={(e) => setForm({ ...form, position_title: e.target.value })}
                className="w-full rounded-lg border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 text-stone-900 dark:text-stone-100 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
              />
              <input
                placeholder="Departemen"
                value={form.department}
                onChange={(e) => setForm({ ...form, department: e.target.value })}
                className="w-full rounded-lg border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 text-stone-900 dark:text-stone-100 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <select
                value={form.employment_type}
                onChange={(e) => setForm({ ...form, employment_type: e.target.value })}
                className="w-full rounded-lg border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 text-stone-900 dark:text-stone-100 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
              >
                <option value="pkwt">PKWT</option>
                <option value="pkwtt">PKWTT</option>
                <option value="probation">Probation</option>
                <option value="intern">Intern</option>
              </select>
              <input
                type="date"
                required
                value={form.start_date}
                onChange={(e) => setForm({ ...form, start_date: e.target.value })}
                className="w-full rounded-lg border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 text-stone-900 dark:text-stone-100 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <label className="text-xs text-stone-600 dark:text-stone-400">
                Akhir Kontrak
                <input
                  type="date"
                  value={form.contract_end_date}
                  onChange={(e) => setForm({ ...form, contract_end_date: e.target.value })}
                  className="mt-1 w-full rounded-lg border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 text-stone-900 dark:text-stone-100 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                />
              </label>
              <label className="text-xs text-stone-600 dark:text-stone-400">
                Akhir Probation
                <input
                  type="date"
                  value={form.probation_end_date}
                  onChange={(e) => setForm({ ...form, probation_end_date: e.target.value })}
                  className="mt-1 w-full rounded-lg border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 text-stone-900 dark:text-stone-100 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                />
              </label>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowAdd(false)}
                className="btn-secondary text-sm"
              >
                Batal
              </button>
              <button
                type="submit"
                className="btn-primary text-sm"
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
