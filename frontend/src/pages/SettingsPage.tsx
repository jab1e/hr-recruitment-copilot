import React, { useEffect, useState } from "react";
import { Trash2, Wifi } from "lucide-react";
import { apiFetch } from "../api/client";
import { useAuth } from "../hooks/useAuth";
import type { AISettings, AuditLog, CompanyProfile, NotificationSettingsOut, Role, User } from "../types";

export function SettingsPage() {
  const { user } = useAuth();
  const isHrAdmin = user?.role === "hr_admin";
  const [ai, setAi] = useState<AISettings>({
    provider: "mock",
    base_url: "",
    model: "gemini-2.5-flash",
    api_key_configured: false,
  });
  const [apiKey, setApiKey] = useState("");
  const [retentionDays, setRetentionDays] = useState(90);
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [users, setUsers] = useState<User[]>([]);
  const [notif, setNotif] = useState<NotificationSettingsOut>({
    smtp_host: "",
    smtp_port: 587,
    smtp_user: "",
    smtp_from: "",
    smtp_password_configured: false,
    public_booking_base_url: "http://127.0.0.1:5173/booking",
    webhook_url: "",
    webhook_enabled: false,
    webhook_events: ["escalation", "burnout_high_risk", "onboarding_upload", "contract_reminder"],
  });
  const [smtpPassword, setSmtpPassword] = useState("");
  const [testEmailTo, setTestEmailTo] = useState("");
  const [company, setCompany] = useState<CompanyProfile>({
    company_name: "PT Nusantara Talenta Indonesia",
    company_address: "",
    company_phone: "",
    company_email: "",
    company_website: "",
    hr_signer_name: "Kepala Departemen HR",
    hr_signer_title: "HR Manager",
    logo_filename: null,
    has_logo: false,
  });
  const [newUser, setNewUser] = useState<{ name: string; email: string; password: string; role: Role }>({
    name: "",
    email: "",
    password: "",
    role: "hiring_manager",
  });
  const [editingUser, setEditingUser] = useState<User | null>(null);
  const [editForm, setEditForm] = useState<{ name: string; role: string }>({ name: "", role: "" });

  async function load() {
    const requests: Promise<unknown>[] = [
      apiFetch<AISettings>("/settings/ai"),
      apiFetch<{ retention_days: number }>("/settings/retention"),
      apiFetch<AuditLog[]>("/settings/audit-logs"),
      apiFetch<User[]>("/auth/users"),
    ];
    if (isHrAdmin) {
      requests.push(apiFetch<NotificationSettingsOut>("/settings/notifications"));
      requests.push(apiFetch<CompanyProfile>("/settings/company-profile"));
    }

    const [aiRes, retRes, logRes, usersRes, notifRes, companyRes] = (await Promise.all(requests)) as [
      AISettings,
      { retention_days: number },
      AuditLog[],
      User[],
      NotificationSettingsOut?,
      CompanyProfile?,
    ];
    setAi(aiRes);
    setRetentionDays(retRes.retention_days);
    setLogs(logRes);
    setUsers(usersRes);
    if (notifRes) setNotif(notifRes);
    if (companyRes) setCompany(companyRes);
  }

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isHrAdmin]);

  async function saveAI(e: React.FormEvent) {
    e.preventDefault();
    const updated = await apiFetch<AISettings>("/settings/ai", {
      method: "PUT",
      body: JSON.stringify({
        provider: ai.provider,
        base_url: ai.base_url,
        model: ai.model,
        ...(apiKey ? { api_key: apiKey } : {}),
      }),
    });
    setAi(updated);
    setApiKey("");
    setStatusMsg("Pengaturan AI disimpan.");
    load();
  }

  async function testConnection() {
    const res = await apiFetch<{ ok: boolean; message: string }>("/settings/ai/test", { method: "POST" });
    setStatusMsg(res.message);
  }

  async function runPurge() {
    const res = await apiFetch<{ ok: boolean; purged: number }>("/settings/retention/run", { method: "POST" });
    setStatusMsg(`Pembersihan retensi selesai: ${res.purged} file CV kedaluwarsa dihapus.`);
    load();
  }

  async function saveCompanyProfile(e: React.FormEvent) {
    e.preventDefault();
    const updated = await apiFetch<CompanyProfile>("/settings/company-profile", {
      method: "PUT",
      body: JSON.stringify({
        company_name: company.company_name,
        company_address: company.company_address,
        company_phone: company.company_phone,
        company_email: company.company_email,
        company_website: company.company_website,
        hr_signer_name: company.hr_signer_name,
        hr_signer_title: company.hr_signer_title,
      }),
    });
    setCompany(updated);
    setStatusMsg("Profil perusahaan & kop surat berhasil disimpan.");
  }

  async function uploadCompanyLogoFile(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const formData = new FormData();
    formData.append("file", file);
    try {
      const updated = await apiFetch<CompanyProfile>("/settings/company-profile/logo", {
        method: "POST",
        body: formData,
      });
      setCompany(updated);
      setStatusMsg("Logo perusahaan berhasil diunggah.");
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : "Gagal mengunggah logo.");
    }
  }

  async function saveNotifications(e: React.FormEvent) {
    e.preventDefault();
    const updated = await apiFetch<NotificationSettingsOut>("/settings/notifications", {
      method: "PUT",
      body: JSON.stringify({
        smtp_host: notif.smtp_host,
        smtp_port: notif.smtp_port,
        smtp_user: notif.smtp_user,
        smtp_from: notif.smtp_from,
        public_booking_base_url: notif.public_booking_base_url,
        webhook_url: notif.webhook_url,
        webhook_enabled: notif.webhook_enabled,
        webhook_events: notif.webhook_events,
        ...(smtpPassword ? { smtp_password: smtpPassword } : {}),
      }),
    });
    setNotif(updated);
    setSmtpPassword("");
    setStatusMsg("Pengaturan notifikasi & webhook berhasil disimpan.");
  }

  async function sendTestEmailNow() {
    if (!testEmailTo.trim()) {
      setStatusMsg("Masukkan alamat email tujuan untuk tes SMTP.");
      return;
    }
    const res = await apiFetch<{ ok: boolean; message: string }>("/settings/notifications/test-email", {
      method: "POST",
      body: JSON.stringify({ to_email: testEmailTo.trim() }),
    });
    setStatusMsg(res.message);
  }

  async function sendTestWebhookNow() {
    const res = await apiFetch<{ ok: boolean; message: string }>("/settings/notifications/test-webhook", {
      method: "POST",
    });
    setStatusMsg(res.message);
  }

  function toggleWebhookEvent(ev: string) {
    const exists = notif.webhook_events.includes(ev);
    setNotif({
      ...notif,
      webhook_events: exists
        ? notif.webhook_events.filter((x) => x !== ev)
        : [...notif.webhook_events, ev],
    });
  }

  async function loadUsers() {
    const usersRes = await apiFetch<User[]>("/auth/users");
    setUsers(usersRes);
  }

  async function createUser(e: React.FormEvent) {
    e.preventDefault();
    await apiFetch<User>("/auth/users", {
      method: "POST",
      body: JSON.stringify(newUser),
    });
    setNewUser({ name: "", email: "", password: "", role: "hiring_manager" });
    setStatusMsg("Pengguna baru berhasil dibuat.");
    loadUsers();
  }

  async function handleEditClick(user: User) {
    setEditingUser(user);
    setEditForm({ name: user.name, role: user.role });
  }

  async function cancelEdit() {
    setEditingUser(null);
    setEditForm({ name: "", role: "" });
  }

  async function saveEdit() {
    if (!editingUser) return;
    await apiFetch<User>(`/auth/users/${editingUser.id}`, {
      method: "PATCH",
      body: JSON.stringify({
        name: editForm.name,
        role: editForm.role,
        is_active: editingUser.is_active,
      }),
    });
    setStatusMsg("Data pengguna diperbarui.");
    setEditingUser(null);
    loadUsers();
  }

  async function toggleActive(user: User) {
    await apiFetch<User>(`/auth/users/${user.id}`, {
      method: "PATCH",
      body: JSON.stringify({ is_active: !user.is_active }),
    });
    setStatusMsg(`Pengguna ${!user.is_active ? "diaktifkan" : "dinonaktifkan"}.`);
    loadUsers();
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Pengaturan Sistem (HR Admin)</h1>
      {statusMsg && <div className="p-3 rounded-lg bg-indigo-50 text-indigo-800 text-sm">{statusMsg}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <form onSubmit={saveAI} className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
          <h2 className="font-semibold text-slate-900">Hybrid AI Provider</h2>
          <select
            value={ai.provider}
            onChange={(e) => setAi({ ...ai, provider: e.target.value as AISettings["provider"] })}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
          >
            <option value="mock">Mock Provider (Demo / Tanpa API Key)</option>
            <option value="gemini">Google Gemini API</option>
            <option value="openai_compatible">OpenAI-Compatible / Ollama / llama-server</option>
          </select>
          <input
            placeholder="Base URL (untuk Ollama/llama-server, mis. http://localhost:11434/v1)"
            value={ai.base_url}
            onChange={(e) => setAi({ ...ai, base_url: e.target.value })}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            placeholder="Nama Model"
            value={ai.model}
            onChange={(e) => setAi({ ...ai, model: e.target.value })}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            type="password"
            placeholder={ai.api_key_configured ? "API Key sudah tersimpan (isi untuk ganti)" : "API Key"}
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <div className="flex gap-2">
            <button type="submit" className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium">
              Simpan
            </button>
            <button
              type="button"
              onClick={testConnection}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-slate-300 text-sm"
            >
              <Wifi className="w-4 h-4" />
              Test Koneksi
            </button>
          </div>
        </form>

        <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
          <h2 className="font-semibold text-slate-900">Retensi Data CV (UU PDP)</h2>
          <p className="text-xs text-slate-500">
            File CV mentah otomatis dihapus setelah melewati batas hari retensi.
          </p>
          <div className="flex gap-2 items-center">
            <input
              type="number"
              min={1}
              max={3650}
              value={retentionDays}
              onChange={(e) => setRetentionDays(Number(e.target.value))}
              className="w-28 rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <span className="text-sm text-slate-600">hari</span>
            <button
              onClick={async () => {
                await apiFetch("/settings/retention", {
                  method: "PUT",
                  body: JSON.stringify({ retention_days: retentionDays }),
                });
                setStatusMsg("Durasi retensi diperbarui.");
              }}
              className="px-3 py-2 rounded-lg border border-slate-300 text-sm"
            >
              Simpan
            </button>
          </div>
          <button
            onClick={runPurge}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-rose-600 text-white text-sm font-medium hover:bg-rose-700"
          >
            <Trash2 className="w-4 h-4" />
            Jalankan Pembersihan Sekarang
          </button>
        </div>
      </div>

      <form onSubmit={saveCompanyProfile} className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-semibold text-slate-900">Profil Perusahaan &amp; Kop Surat Resmi</h2>
            <p className="text-xs text-slate-500 mt-1">
              Otomatis tampil di PDF Surat HR (Offering, PKWT, PKWTT, Paklaring) dan Laporan Eksekutif PDF.
            </p>
          </div>
          {company.has_logo && (
            <span className="text-xs px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 font-medium">
              Logo aktif: {company.logo_filename}
            </span>
          )}
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">Nama Perusahaan (PT)</span>
            <input
              value={company.company_name}
              onChange={(e) => setCompany({ ...company, company_name: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">Alamat Kantor</span>
            <input
              value={company.company_address}
              onChange={(e) => setCompany({ ...company, company_address: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">Telepon</span>
            <input
              value={company.company_phone}
              onChange={(e) => setCompany({ ...company, company_phone: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">Email Resmi</span>
            <input
              value={company.company_email}
              onChange={(e) => setCompany({ ...company, company_email: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">Website</span>
            <input
              value={company.company_website}
              onChange={(e) => setCompany({ ...company, company_website: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">Logo Perusahaan (PNG/JPG, maks 2 MB)</span>
            <input
              type="file"
              accept=".png,.jpg,.jpeg"
              onChange={uploadCompanyLogoFile}
              className="w-full text-xs text-slate-600 file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:bg-indigo-50 file:text-indigo-700 file:font-medium"
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">Nama Penandatangan HRD</span>
            <input
              value={company.hr_signer_name}
              onChange={(e) => setCompany({ ...company, hr_signer_name: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">Jabatan Penandatangan</span>
            <input
              value={company.hr_signer_title}
              onChange={(e) => setCompany({ ...company, hr_signer_title: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </label>
        </div>
        <button type="submit" className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700">
          Simpan Profil Perusahaan
        </button>
      </form>

      <form onSubmit={saveNotifications} className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
        <div>
          <h2 className="font-semibold text-slate-900">Pengaturan Notifikasi (SMTP & Link Booking)</h2>
          <p className="text-xs text-slate-500 mt-1">
            Konfigurasi pengiriman email undangan dan tautan booking publik. Jika dikosongkan, sistem memakai fallback environment variable.
          </p>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">SMTP Host</span>
            <input
              placeholder="smtp.gmail.com"
              value={notif.smtp_host}
              onChange={(e) => setNotif({ ...notif, smtp_host: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">SMTP Port</span>
            <input
              type="number"
              min={1}
              max={65535}
              value={notif.smtp_port}
              onChange={(e) => setNotif({ ...notif, smtp_port: Number(e.target.value) || 587 })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">SMTP User</span>
            <input
              placeholder="user@example.com"
              value={notif.smtp_user}
              onChange={(e) => setNotif({ ...notif, smtp_user: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">SMTP From (Pengirim)</span>
            <input
              placeholder="HR Team <hr@example.com>"
              value={notif.smtp_from}
              onChange={(e) => setNotif({ ...notif, smtp_from: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">SMTP Password</span>
            <input
              type="password"
              placeholder={notif.smtp_password_configured ? "Password sudah tersimpan (isi untuk ganti)" : "Password SMTP"}
              value={smtpPassword}
              onChange={(e) => setSmtpPassword(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <p className="mt-1 text-[11px] text-slate-400">
              Status: {notif.smtp_password_configured ? "Terkonfigurasi" : "Belum dikonfigurasi"}
            </p>
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">Public Booking Base URL</span>
            <input
              placeholder="https://hr.example.com/booking"
              value={notif.public_booking_base_url}
              onChange={(e) => setNotif({ ...notif, public_booking_base_url: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <p className="mt-1 text-[11px] text-slate-400">
              Contoh: <code className="bg-slate-100 px-1 rounded">http://192.168.1.10:5173/booking</code> atau domain HTTPS produksi.
            </p>
          </label>
        </div>
        <div className="pt-4 border-t border-slate-200 space-y-3">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">Webhook Alert (Slack / Google Chat / WhatsApp Bridge)</h3>
            <p className="text-xs text-slate-500">
              Kirim notifikasi real-time ke channel tim HR saat event penting terjadi.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-4">
            <label className="inline-flex items-center gap-2 text-sm text-slate-700">
              <input
                type="checkbox"
                checked={notif.webhook_enabled}
                onChange={(e) => setNotif({ ...notif, webhook_enabled: e.target.checked })}
                className="rounded border-slate-300 text-indigo-600"
              />
              Aktifkan Webhook Alert
            </label>
          </div>
          <input
            placeholder="https://hooks.slack.com/services/... atau endpoint webhook WA"
            value={notif.webhook_url}
            onChange={(e) => setNotif({ ...notif, webhook_url: e.target.value })}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <div className="flex flex-wrap gap-4 text-xs text-slate-700">
            {[
              { id: "escalation", label: "Eskalasi Jadwal Kandidat" },
              { id: "burnout_high_risk", label: "Anomali Burnout Risiko Tinggi" },
              { id: "onboarding_upload", label: "Dokumen Onboarding Masuk" },
              { id: "contract_reminder", label: "Reminder Kontrak PKWT / Probation" },
            ].map((item) => (
              <label key={item.id} className="inline-flex items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={notif.webhook_events.includes(item.id)}
                  onChange={() => toggleWebhookEvent(item.id)}
                  className="rounded border-slate-300 text-indigo-600"
                />
                {item.label}
              </label>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 pt-2">
          <button type="submit" className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700">
            Simpan Pengaturan Notifikasi
          </button>
          <button
            type="button"
            onClick={sendTestWebhookNow}
            className="px-4 py-2 rounded-lg border border-slate-300 text-sm font-medium hover:bg-slate-50"
          >
            Tes Webhook
          </button>
        </div>

        <div className="pt-3 border-t border-slate-200 flex flex-wrap items-center gap-2">
          <input
            type="email"
            placeholder="email-tujuan@kantor.local"
            value={testEmailTo}
            onChange={(e) => setTestEmailTo(e.target.value)}
            className="flex-1 min-w-[220px] rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="button"
            onClick={sendTestEmailNow}
            className="px-4 py-2 rounded-lg border border-indigo-200 text-indigo-700 text-sm font-medium hover:bg-indigo-50"
          >
            Kirim Email Tes
          </button>
        </div>
      </form>

      <div className="bg-white border border-slate-200 rounded-xl p-5">
        <h2 className="font-semibold text-slate-900 mb-3">Manajemen Akun Pengguna (HR & Hiring Manager)</h2>
        
        {/* Form tambah pengguna baru */}
        <div className="space-y-3 mb-4">
          <form onSubmit={createUser} className="grid grid-cols-2 gap-3">
            <input
              placeholder="Nama"
              value={newUser.name}
              onChange={(e) => setNewUser({ ...newUser, name: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              placeholder="Email"
              type="email"
              value={newUser.email}
              onChange={(e) => setNewUser({ ...newUser, email: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              type="password"
              placeholder="Password (min 8 karakter)"
              value={newUser.password}
              onChange={(e) => setNewUser({ ...newUser, password: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <select
              value={newUser.role}
              onChange={(e) => setNewUser({ ...newUser, role: e.target.value as Role })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="hr_admin">HR Admin</option>
              <option value="hiring_manager">Hiring Manager</option>
            </select>
            <button
              type="submit"
              className="col-span-2 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700"
            >
              Buat Pengguna
            </button>
          </form>
        </div>

        {/* Tabel daftar pengguna */}
        <div>
          {users.length === 0 ? (
            <p className="text-sm text-slate-500">Belum ada pengguna terdaftar.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-slate-600">
                <thead className="text-slate-500 border-b border-slate-100">
                  <tr>
                    <th className="text-left">Nama</th>
                    <th className="text-left">Email</th>
                    <th className="text-left">Role</th>
                    <th className="text-left">Status</th>
                    <th className="text-right">Aksi</th>
                  </tr>
                </thead>
                <tbody>
                  {users.map((user) => (
                    <tr key={user.id} className="border-b border-slate-100 hover:bg-slate-50">
                      <td className="font-medium">{user.name}</td>
                      <td>{user.email}</td>
                      <td>
                        <span className={user.role === "hr_admin" ? "text-indigo-600" : "text-indigo-500"}>
                          {user.role}
                        </span>
                      </td>
                      <td>
                        <span className={user.is_active ? "text-green-600" : "text-red-600"}>
                          {user.is_active ? "Aktif" : "Non-aktif"}
                        </span>
                      </td>
                      <td className="text-right">
                        <div className="inline-flex items-center justify-end gap-3">
                          <button
                            onClick={() => handleEditClick(user)}
                            className="text-indigo-600 hover:underline text-sm"
                          >
                            Edit
                          </button>
                          <button
                            onClick={() => toggleActive(user)}
                            className={user.is_active ? "text-red-600 hover:underline text-sm" : "text-green-600 hover:underline text-sm"}
                          >
                            {user.is_active ? "Nonaktifkan" : "Aktifkan"}
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Form edit pengguna (diasanpan inline) */}
        {editingUser && (
          <div className="mt-4 bg-white border border-slate-200 rounded-xl p-4">
            <h3 className="font-semibold text-slate-900 mb-3">Edit Pengguna</h3>
            <form onSubmit={saveEdit} className="space-y-3">
              <input
                placeholder="Nama"
                value={editForm.name}
                onChange={(e) => setEditForm({ name: e.target.value, role: editForm.role })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <select
                value={editForm.role}
                onChange={(e) => setEditForm({ name: editForm.name, role: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="hr_admin">HR Admin</option>
                <option value="hiring_manager">Hiring Manager</option>
              </select>
              <div className="flex gap-2">
                <button
                  type="submit"
                  className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium"
                >
                  Simpan Perubahan
                </button>
                <button
                  type="button"
                  onClick={cancelEdit}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-slate-300 text-sm"
                >
                  Batal
                </button>
              </div>
            </form>
          </div>
        )}
      </div>
    </div>
  );
}