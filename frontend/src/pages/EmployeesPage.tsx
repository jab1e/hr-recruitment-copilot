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
          <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
            <Users className="w-6 h-6 text-indigo-600" />
            Direktori Karyawan Aktif
          </h1>
          <p className="text-sm text-slate-500">
            Pantau status kerja, masa probation, kontrak PKWT, dan alert otomatis H-30 / H-7.
          </p>
        </div>
        {isHrAdmin && (
          <div className="flex flex-wrap gap-2">
            <button
              onClick={runReminders}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-indigo-200 text-indigo-700 text-sm font-medium hover:bg-indigo-50"
            >
              <Bell className="w-4 h-4" />
              Jalankan Reminder H-30/H-7
            </button>
            <button
              onClick={() => setShowAdd(true)}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700"
            >
              <Plus className="w-4 h-4" />
              Tambah Karyawan
            </button>
          </div>
        )}
      </div>

      {statusMsg && (
        <div className="rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-sm text-indigo-800">
          {statusMsg}
        </div>
      )}

      <div className="bg-white border border-slate-200 rounded-xl overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-xs text-slate-600 uppercase">
            <tr>
              <th className="px-4 py-3 text-left">Kode</th>
              <th className="px-4 py-3 text-left">Nama</th>
              <th className="px-4 py-3 text-left">Jabatan / Dept</th>
              <th className="px-4 py-3 text-left">Tipe</th>
              <th className="px-4 py-3 text-left">Akhir Kontrak / Probation</th>
              <th className="px-4 py-3 text-left">Alert</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {employees.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                  Belum ada data karyawan aktif.
                </td>
              </tr>
            ) : (
              employees.map((emp) => (
                <tr key={emp.id}>
                  <td className="px-4 py-3 font-mono text-xs">{emp.employee_code}</td>
                  <td className="px-4 py-3 font-medium text-slate-900">{emp.full_name}</td>
                  <td className="px-4 py-3 text-slate-600">
                    {emp.position_title}
                    {emp.department ? ` • ${emp.department}` : ""}
                  </td>
                  <td className="px-4 py-3 uppercase text-xs font-medium">{emp.employment_type}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">
                    {emp.contract_end_date || emp.probation_end_date || "-"}
                  </td>
                  <td className="px-4 py-3">
                    {emp.alert_level === "h7" ? (
                      <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-rose-100 text-rose-800">
                        H-7 Mendesak
                      </span>
                    ) : emp.alert_level === "h30" ? (
                      <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-amber-100 text-amber-800">
                        H-30 Segera
                      </span>
                    ) : (
                      <span className="text-xs text-slate-400">Aman</span>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {showAdd && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 px-4">
          <form onSubmit={handleAdd} className="w-full max-w-lg bg-white rounded-xl p-6 space-y-3 shadow-xl">
            <h2 className="text-lg font-semibold text-slate-900">Tambah Karyawan Aktif</h2>
            <input
              required
              placeholder="Nama Lengkap"
              value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <div className="grid grid-cols-2 gap-3">
              <input
                required
                placeholder="Jabatan"
                value={form.position_title}
                onChange={(e) => setForm({ ...form, position_title: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                placeholder="Departemen"
                value={form.department}
                onChange={(e) => setForm({ ...form, department: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <select
                value={form.employment_type}
                onChange={(e) => setForm({ ...form, employment_type: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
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
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <label className="text-xs text-slate-600">
                Akhir Kontrak
                <input
                  type="date"
                  value={form.contract_end_date}
                  onChange={(e) => setForm({ ...form, contract_end_date: e.target.value })}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </label>
              <label className="text-xs text-slate-600">
                Akhir Probation
                <input
                  type="date"
                  value={form.probation_end_date}
                  onChange={(e) => setForm({ ...form, probation_end_date: e.target.value })}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </label>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowAdd(false)}
                className="px-4 py-2 rounded-lg border border-slate-300 text-sm"
              >
                Batal
              </button>
              <button
                type="submit"
                className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700"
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
