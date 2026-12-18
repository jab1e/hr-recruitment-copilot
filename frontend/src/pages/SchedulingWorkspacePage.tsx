import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  Bell,
  Calendar,
  ChevronDown,
  ChevronUp,
  Copy,
  Download,
  Loader2,
  MessageCircle,
  Plus,
  Send,
  Trash2,
  X,
} from "lucide-react";
import { apiFetch, downloadBlob } from "../api/client";
import { useAuth } from "../hooks/useAuth";
import type {
  AvailabilitySlotCreate,
  AvailabilitySlotOut,
  Candidate,
  FollowupMessageLogOut,
  InviteChannel,
  InviteReplyOut,
  JobWithStats,
  ReminderRunOut,
  ScheduleInviteOut,
  User,
} from "../types";

const CHANNEL_LABELS: Record<InviteChannel, string> = {
  email: "Email",
  whatsapp: "WhatsApp",
  both: "Email + WhatsApp",
};

const MESSAGE_TYPE_LABELS: Record<string, string> = {
  invitation: "Undangan",
  reminder_h1: "Pengingat H-1",
  reminder_h2h: "Pengingat H-2 Jam",
  reschedule: "Penjadwalan Ulang",
  candidate_reply: "Balasan Kandidat",
  escalation: "Eskalasi ke HR",
};

const DELIVERY_LABELS: Record<string, string> = {
  sent_mock: "Terkirim (simulasi)",
  sent_smtp: "Terkirim (SMTP)",
  received: "Diterima",
  failed: "Gagal",
};

interface SlotFormState {
  start_time: string;
  end_time: string;
  location_or_link: string;
  interviewerId: string;
}

function pad(value: number): string {
  return String(value).padStart(2, "0");
}

function toDateTimeLocal(value: Date): string {
  return `${value.getFullYear()}-${pad(value.getMonth() + 1)}-${pad(value.getDate())}T${pad(value.getHours())}:${pad(value.getMinutes())}`;
}

function defaultSlotForm(): SlotFormState {
  const start = new Date();
  start.setDate(start.getDate() + 1);
  start.setHours(9, 0, 0, 0);
  const end = new Date(start);
  end.setHours(10, 0, 0, 0);
  return {
    start_time: toDateTimeLocal(start),
    end_time: toDateTimeLocal(end),
    location_or_link: "Google Meet / Kantor",
    interviewerId: "",
  };
}

function toIso(value: string): string | null {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? null : parsed.toISOString();
}

function formatDateTime(value?: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("id-ID", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

function formatSlot(slot: AvailabilitySlotOut): string {
  return `${formatDateTime(slot.start_time)} – ${formatDateTime(slot.end_time)}`;
}

function statusBadge(status: string): { label: string; className: string } {
  switch (status) {
    case "booked":
      return { label: "Terkonfirmasi", className: "bg-emerald-100 text-emerald-800" };
    case "rescheduled":
      return { label: "Dijadwalkan Ulang", className: "bg-sky-100 text-sky-800" };
    case "escalated_to_hr":
      return { label: "Eskalasi ke HR", className: "bg-red-100 text-red-800" };
    case "expired":
      return { label: "Kedaluwarsa", className: "bg-slate-100 text-slate-600" };
    default:
      return { label: "Terkirim", className: "bg-indigo-100 text-indigo-800" };
  }
}

function candidateLabel(invite: ScheduleInviteOut): string {
  return invite.candidate_anon_code || `Kandidat #${invite.candidate_id}`;
}

export function SchedulingWorkspacePage() {
  const { id } = useParams<{ id: string }>();
  const jobId = Number(id);
  const { user } = useAuth();

  const [job, setJob] = useState<JobWithStats | null>(null);
  const [slots, setSlots] = useState<AvailabilitySlotOut[]>([]);
  const [invites, setInvites] = useState<ScheduleInviteOut[]>([]);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [interviewers, setInterviewers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [slotForm, setSlotForm] = useState<SlotFormState>(defaultSlotForm);
  const [showInviteModal, setShowInviteModal] = useState(false);
  const [inviteCandidateId, setInviteCandidateId] = useState("");
  const [inviteChannel, setInviteChannel] = useState<InviteChannel>("email");
  const [replyTexts, setReplyTexts] = useState<Record<number, string>>({});
  const [replyResults, setReplyResults] = useState<Record<number, InviteReplyOut>>({});
  const [expandedLogs, setExpandedLogs] = useState<Record<number, boolean>>({});
  const [reminderResult, setReminderResult] = useState<ReminderRunOut | null>(null);

  async function loadWorkspace() {
    if (!Number.isFinite(jobId) || jobId <= 0) return;
    setLoading(true);
    setError("");
    try {
      const [jobData, slotRows, inviteRows, candidateRows] = await Promise.all([
        apiFetch<JobWithStats>(`/jobs/${jobId}`),
        apiFetch<AvailabilitySlotOut[]>(`/jobs/${jobId}/slots`),
        apiFetch<ScheduleInviteOut[]>(`/jobs/${jobId}/invites`),
        apiFetch<Candidate[]>(`/jobs/${jobId}/candidates`),
      ]);
      setJob(jobData);
      setSlots(slotRows);
      setInvites(inviteRows);
      setCandidates(candidateRows);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal memuat workspace penjadwalan.");
    } finally {
      setLoading(false);
    }
  }

  async function loadInvites() {
    const rows = await apiFetch<ScheduleInviteOut[]>(`/jobs/${jobId}/invites`);
    setInvites(rows);
  }

  useEffect(() => {
    void loadWorkspace();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [jobId]);

  useEffect(() => {
    if (user?.role === "hr_admin") {
      void apiFetch<User[]>("/auth/users")
        .then(setInterviewers)
        .catch(() => setInterviewers([]));
    } else {
      setInterviewers([]);
    }
  }, [user?.role]);

  async function handleCreateSlot(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    setNotice("");

    const start = toIso(slotForm.start_time);
    const end = toIso(slotForm.end_time);
    if (!start || !end) {
      setError("Waktu mulai dan waktu selesai wajib diisi.");
      return;
    }

    const payload: AvailabilitySlotCreate = {
      interviewer_id: slotForm.interviewerId ? Number(slotForm.interviewerId) : null,
      start_time: start,
      end_time: end,
      location_or_link: slotForm.location_or_link || "Google Meet / Kantor",
    };

    setBusy(true);
    try {
      await apiFetch<AvailabilitySlotOut>(`/jobs/${jobId}/slots`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setSlotForm(defaultSlotForm());
      await loadWorkspace();
      setNotice("Slot jadwal interviewer berhasil ditambahkan.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal menambahkan slot jadwal.");
    } finally {
      setBusy(false);
    }
  }

  async function handleDeleteSlot(slotId: number) {
    setError("");
    setNotice("");
    setBusy(true);
    try {
      await apiFetch(`/slots/${slotId}`, { method: "DELETE" });
      setSlots((current) => current.filter((slot) => slot.id !== slotId));
      setNotice("Slot jadwal berhasil dihapus.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal menghapus slot jadwal.");
    } finally {
      setBusy(false);
    }
  }

  async function handleCreateInvite(event: React.FormEvent) {
    event.preventDefault();
    if (!inviteCandidateId) {
      setError("Pilih kandidat terlebih dahulu.");
      return;
    }

    setBusy(true);
    setError("");
    setNotice("");
    try {
      await apiFetch<ScheduleInviteOut>(`/candidates/${Number(inviteCandidateId)}/invite`, {
        method: "POST",
        body: JSON.stringify({ channel: inviteChannel }),
      });
      setShowInviteModal(false);
      setInviteCandidateId("");
      setInviteChannel("email");
      await loadInvites();
      setNotice("Undangan jadwal berhasil dikirim. Tautan booking unik telah dibuat.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal mengirim undangan jadwal.");
    } finally {
      setBusy(false);
    }
  }

  async function handleCopyBookingLink(invite: ScheduleInviteOut) {
    const link = `${window.location.origin}/booking/${invite.token}`;
    setError("");
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(link);
      } else {
        const input = document.createElement("textarea");
        input.value = link;
        document.body.appendChild(input);
        input.select();
        document.execCommand("copy");
        input.remove();
      }
      setNotice(`Tautan booking berhasil disalin: ${link}`);
    } catch {
      setError("Tautan booking tidak dapat disalin dari browser ini.");
    }
  }

  async function handleFollowup(invite: ScheduleInviteOut) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const updated = await apiFetch<ScheduleInviteOut>(`/invites/${invite.id}/followup`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      setInvites((current) => current.map((item) => (item.id === updated.id ? updated : item)));
      setNotice(
        updated.status === "escalated_to_hr"
          ? "Follow-up kedua terkirim. Undangan otomatis dieskalasi ke HR."
          : "Follow-up berhasil dikirim kepada kandidat.",
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal mengirim follow-up.");
    } finally {
      setBusy(false);
    }
  }

  async function handleCandidateReply(invite: ScheduleInviteOut) {
    const message = (replyTexts[invite.id] || "").trim();
    if (!message) {
      setError("Tulis balasan kandidat terlebih dahulu.");
      return;
    }

    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await apiFetch<InviteReplyOut>(`/invites/${invite.id}/reply`, {
        method: "POST",
        body: JSON.stringify({ message }),
      });
      setReplyResults((current) => ({ ...current, [invite.id]: result }));
      setInvites((current) => current.map((item) => (item.id === result.id ? result : item)));
      setReplyTexts((current) => ({ ...current, [invite.id]: "" }));
      setNotice(
        result.escalation_notice
          ? `Topik sensitif terdeteksi (${result.detected_topic}). ${result.escalation_notice}`
          : "Simulasi balasan kandidat berhasil dicatat.",
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal menyimpan balasan kandidat.");
    } finally {
      setBusy(false);
    }
  }

  async function handleDownloadIcs(invite: ScheduleInviteOut) {
    setError("");
    try {
      await downloadBlob(`/invites/${invite.id}/calendar.ics`, `interview-${invite.id}.ics`);
      setNotice("Kalender interview (.ics) berhasil diunduh.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal mengunduh kalender interview.");
    }
  }

  async function handleRunReminders() {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await apiFetch<ReminderRunOut>("/scheduling/reminders/run", {
        method: "POST",
        body: JSON.stringify({}),
      });
      setReminderResult(result);
      await loadInvites();
      setNotice(
        `Reminder selesai. H-1 terkirim: ${result.h1_sent ?? result.h1 ?? 0}. H-2 jam terkirim: ${result.h2h_sent ?? result.h2h ?? 0}.`,
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal menjalankan reminder.");
    } finally {
      setBusy(false);
    }
  }

  function renderMessageLog(messages: FollowupMessageLogOut[]) {
    if (messages.length === 0) {
      return <p className="py-2 text-xs text-slate-500">Belum ada pesan yang tercatat.</p>;
    }
    return (
      <ul className="mt-2 space-y-2">
        {messages.map((message) => (
          <li
            key={message.id}
            className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-semibold text-slate-800">
                {MESSAGE_TYPE_LABELS[message.message_type] || message.message_type}
              </span>
              <span className="text-slate-500">
                {message.direction === "inbound" ? "Masuk" : "Keluar"} • {message.channel} •{" "}
                {DELIVERY_LABELS[message.delivery_status] || message.delivery_status} •{" "}
                {formatDateTime(message.created_at)}
              </span>
            </div>
            <p className="mt-1 whitespace-pre-wrap text-slate-700">{message.content_text}</p>
          </li>
        ))}
      </ul>
    );
  }

  return (
    <div className="mx-auto max-w-7xl space-y-6 p-4 md:p-8">
      <header className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <Link to="/" className="mb-3 inline-flex text-sm text-slate-500 hover:text-slate-800">
            ← Kembali ke daftar lowongan
          </Link>
          <h1 className="text-2xl font-bold text-slate-900">
            Workspace Penjadwalan — {job?.title || "Lowongan"}
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Kelola slot interviewer, undangan jadwal, follow-up, dan eskalasi kandidat.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            to={`/jobs/${jobId}/screening`}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Screening
          </Link>
          <Link
            to={`/jobs/${jobId}/interviews`}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Interview
          </Link>
        </div>
      </header>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {notice}
        </div>
      )}

      {loading ? (
        <div className="flex items-center gap-2 py-16 text-sm text-slate-500">
          <Loader2 className="animate-spin" size={18} />
          Memuat data penjadwalan...
        </div>
      ) : (
        <>
          <section className="rounded-xl border border-slate-200 bg-white p-5">
            <div className="mb-4 flex items-center gap-2">
              <Calendar className="text-indigo-600" size={19} />
              <h2 className="text-lg font-bold text-slate-900">Slot Tersedia Interviewer</h2>
            </div>

            <form
              onSubmit={handleCreateSlot}
              className="mb-5 grid gap-3 rounded-lg border border-slate-200 bg-slate-50 p-4 md:grid-cols-[1fr_1fr_1.2fr_auto_auto]"
            >
              <label className="block">
                <span className="mb-1 block text-xs font-medium text-slate-600">Waktu Mulai</span>
                <input
                  type="datetime-local"
                  value={slotForm.start_time}
                  onChange={(event) =>
                    setSlotForm((current) => ({ ...current, start_time: event.target.value }))
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </label>
              <label className="block">
                <span className="mb-1 block text-xs font-medium text-slate-600">Waktu Selesai</span>
                <input
                  type="datetime-local"
                  value={slotForm.end_time}
                  onChange={(event) =>
                    setSlotForm((current) => ({ ...current, end_time: event.target.value }))
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </label>
              <label className="block">
                <span className="mb-1 block text-xs font-medium text-slate-600">
                  Lokasi / Link Meeting
                </span>
                <input
                  value={slotForm.location_or_link}
                  onChange={(event) =>
                    setSlotForm((current) => ({
                      ...current,
                      location_or_link: event.target.value,
                    }))
                  }
                  placeholder="Google Meet / Kantor"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </label>
              <label className="block">
                <span className="mb-1 block text-xs font-medium text-slate-600">Pewawancara</span>
                {interviewers.length > 0 ? (
                  <select
                    value={slotForm.interviewerId}
                    onChange={(event) =>
                      setSlotForm((current) => ({ ...current, interviewerId: event.target.value }))
                    }
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="">Akun saya</option>
                    {interviewers.map((interviewer) => (
                      <option key={interviewer.id} value={interviewer.id}>
                        {interviewer.name} ({interviewer.email})
                      </option>
                    ))}
                  </select>
                ) : (
                  <input
                    type="number"
                    min={1}
                    value={slotForm.interviewerId}
                    onChange={(event) =>
                      setSlotForm((current) => ({ ...current, interviewerId: event.target.value }))
                    }
                    placeholder="ID (opsional)"
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  />
                )}
              </label>
              <button
                type="submit"
                disabled={busy}
                className="inline-flex items-center justify-center gap-1.5 self-end rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:bg-slate-300"
              >
                <Plus size={16} />
                Tambah Slot
              </button>
            </form>

            {slots.length === 0 ? (
              <p className="rounded-lg bg-slate-50 p-4 text-sm text-slate-500">
                Belum ada slot jadwal interviewer untuk lowongan ini.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                    <tr>
                      <th className="px-3 py-2">Waktu</th>
                      <th className="px-3 py-2">Pewawancara</th>
                      <th className="px-3 py-2">Lokasi / Link</th>
                      <th className="px-3 py-2">Status</th>
                      <th className="px-3 py-2 text-right">Aksi</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {slots.map((slot) => (
                      <tr key={slot.id}>
                        <td className="px-3 py-3 font-medium text-slate-800">{formatSlot(slot)}</td>
                        <td className="px-3 py-3 text-slate-600">
                          {slot.interviewer_name || `#${slot.interviewer_id}`}
                        </td>
                        <td className="px-3 py-3 text-slate-600">{slot.location_or_link}</td>
                        <td className="px-3 py-3">
                          <span
                            className={`rounded-full px-2.5 py-1 text-xs font-medium ${
                              slot.is_booked
                                ? "bg-emerald-100 text-emerald-800"
                                : "bg-slate-100 text-slate-700"
                            }`}
                          >
                            {slot.is_booked ? "Dipesan" : "Tersedia"}
                          </span>
                        </td>
                        <td className="px-3 py-3 text-right">
                          <button
                            type="button"
                            onClick={() => void handleDeleteSlot(slot.id)}
                            disabled={busy || slot.is_booked}
                            title={
                              slot.is_booked
                                ? "Slot sudah dipesan dan tidak dapat dihapus"
                                : "Hapus slot"
                            }
                            className="inline-flex items-center gap-1 rounded-md border border-rose-200 px-2.5 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-50 disabled:cursor-not-allowed disabled:opacity-50"
                          >
                            <Trash2 size={14} />
                            Hapus
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5">
            <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <MessageCircle className="text-indigo-600" size={19} />
                  <h2 className="text-lg font-bold text-slate-900">
                    Undangan &amp; Follow-up Kandidat
                  </h2>
                </div>
                <p className="mt-1 text-sm text-slate-500">
                  Kirim undangan berbasis token, pantau konfirmasi, dan eskalasi pertanyaan sensitif
                  ke HR.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => void handleRunReminders()}
                  disabled={busy}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-amber-300 px-3 py-2 text-xs font-medium text-amber-800 hover:bg-amber-50 disabled:opacity-50"
                >
                  <Bell size={15} />
                  Jalankan Reminder H-1 / H-2 Jam
                </button>
                <button
                  type="button"
                  onClick={() => setShowInviteModal(true)}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  + Kirim Undangan Jadwal
                </button>
              </div>
            </div>

            {reminderResult && (
              <div className="mb-4 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700">
                Hasil reminder terakhir — dipindai: {reminderResult.scanned ?? 0}, H-1 dikirim:{" "}
                {reminderResult.h1_sent ?? reminderResult.h1 ?? 0}, H-2 jam dikirim:{" "}
                {reminderResult.h2h_sent ?? reminderResult.h2h ?? 0}.
              </div>
            )}

            {invites.length === 0 ? (
              <p className="rounded-lg bg-slate-50 p-4 text-sm text-slate-500">
                Belum ada undangan jadwal untuk lowongan ini.
              </p>
            ) : (
              <div className="space-y-4">
                {invites.map((invite) => {
                  const badge = statusBadge(invite.status);
                  const logOpen = Boolean(expandedLogs[invite.id]);
                  const replyResult = replyResults[invite.id];
                  const canDownload = Boolean(invite.booked_slot_id && invite.interview_id);
                  return (
                    <article key={invite.id} className="rounded-xl border border-slate-200 p-4">
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <h3 className="font-semibold text-slate-900">
                              {candidateLabel(invite)}
                            </h3>
                            <span
                              className={`rounded-full px-2.5 py-1 text-xs font-semibold ${badge.className}`}
                            >
                              {badge.label}
                            </span>
                          </div>
                          <p className="mt-1 text-xs text-slate-500">
                            Undangan #{invite.id} • Kanal:{" "}
                            {CHANNEL_LABELS[invite.channel as InviteChannel] || invite.channel} •{" "}
                            Follow-up: {invite.followup_count}x • Dibuat{" "}
                            {formatDateTime(invite.created_at)}
                          </p>
                        </div>
                      </div>

                      {invite.status === "escalated_to_hr" && (
                        <div className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800">
                          <span className="font-semibold">Eskalasi ke HR:</span>{" "}
                          {invite.escalation_reason || "Perlu penanganan tim HR."}
                        </div>
                      )}

                      {invite.booked_slot && (
                        <p className="mt-3 rounded-lg bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
                          <span className="font-semibold">Jadwal dikonfirmasi:</span>{" "}
                          {formatSlot(invite.booked_slot)} • {invite.booked_slot.location_or_link}
                        </p>
                      )}

                      <div className="mt-3 flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={() => void handleCopyBookingLink(invite)}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          <Copy size={14} />
                          Salin Link Booking
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleFollowup(invite)}
                          disabled={busy}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-300 px-3 py-2 text-xs font-medium text-indigo-700 hover:bg-indigo-50 disabled:opacity-50"
                        >
                          <Send size={14} />
                          Kirim Follow-up
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleDownloadIcs(invite)}
                          disabled={!canDownload}
                          title={canDownload ? "Unduh kalender interview" : "Jadwal belum dikonfirmasi"}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
                        >
                          <Download size={14} />
                          Unduh .ICS
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            setExpandedLogs((current) => ({
                              ...current,
                              [invite.id]: !current[invite.id],
                            }))
                          }
                          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          {logOpen ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                          Riwayat Pesan ({invite.messages.length})
                        </button>
                      </div>

                      <div className="mt-3 flex flex-col gap-2 sm:flex-row">
                        <input
                          value={replyTexts[invite.id] || ""}
                          onChange={(event) =>
                            setReplyTexts((current) => ({
                              ...current,
                              [invite.id]: event.target.value,
                            }))
                          }
                          placeholder="Contoh: Boleh tahu detail tunjangan posisi ini?"
                          className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
                        />
                        <button
                          type="button"
                          onClick={() => void handleCandidateReply(invite)}
                          disabled={busy}
                          className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-violet-600 px-3 py-2 text-xs font-semibold text-white hover:bg-violet-700 disabled:bg-slate-300"
                        >
                          <MessageCircle size={14} />
                          Simulasi Balasan Kandidat
                        </button>
                      </div>

                      {replyResult && (
                        <div
                          className={`mt-2 rounded-lg px-3 py-2 text-xs ${
                            replyResult.escalation_notice
                              ? "border border-red-200 bg-red-50 text-red-800"
                              : "border border-slate-200 bg-slate-50 text-slate-700"
                          }`}
                        >
                          {replyResult.escalation_notice
                            ? `Topik sensitif terdeteksi: ${replyResult.detected_topic}. ${replyResult.escalation_notice}`
                            : "Balasan kandidat tercatat. Tidak ada topik sensitif yang terdeteksi."}
                        </div>
                      )}

                      {logOpen && renderMessageLog(invite.messages)}
                    </article>
                  );
                })}
              </div>
            )}
          </section>
        </>
      )}

      {showInviteModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/40 p-4">
          <form
            onSubmit={handleCreateInvite}
            role="dialog"
            aria-modal="true"
            aria-labelledby="invite-modal-title"
            className="w-full max-w-md rounded-xl bg-white p-5 shadow-xl"
          >
            <div className="mb-4 flex items-center justify-between">
              <h2 id="invite-modal-title" className="text-lg font-bold text-slate-900">
                Kirim Undangan Jadwal
              </h2>
              <button
                type="button"
                aria-label="Tutup"
                onClick={() => setShowInviteModal(false)}
                className="rounded-md p-1 text-slate-500 hover:bg-slate-100"
              >
                <X size={19} />
              </button>
            </div>

            <label className="block">
              <span className="mb-1.5 block text-sm font-medium text-slate-700">Kandidat</span>
              <select
                value={inviteCandidateId}
                onChange={(event) => setInviteCandidateId(event.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-indigo-500"
              >
                <option value="">Pilih kandidat...</option>
                {candidates.map((candidate) => (
                  <option key={candidate.id} value={candidate.id}>
                    {candidate.pii?.name
                      ? `${candidate.pii.name} (${candidate.anon_code})`
                      : candidate.anon_code}
                  </option>
                ))}
              </select>
            </label>

            <label className="mt-4 block">
              <span className="mb-1.5 block text-sm font-medium text-slate-700">Kanal Pengiriman</span>
              <select
                value={inviteChannel}
                onChange={(event) => setInviteChannel(event.target.value as InviteChannel)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-indigo-500"
              >
                <option value="email">Email</option>
                <option value="whatsapp">WhatsApp</option>
                <option value="both">Email + WhatsApp</option>
              </select>
            </label>

            <p className="mt-4 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600">
              Sistem akan membuat tautan booking unik untuk kandidat. Kandidat dapat memilih atau
              mengubah jadwal secara mandiri tanpa login.
            </p>

            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowInviteModal(false)}
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Batal
              </button>
              <button
                type="submit"
                disabled={!inviteCandidateId || busy}
                className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:bg-slate-300"
              >
                {busy && <Loader2 className="animate-spin" size={15} />}
                Kirim Undangan
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}

export default SchedulingWorkspacePage;
