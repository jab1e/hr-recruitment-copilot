import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import {
  AlertCircle,
  Calendar,
  CheckCircle2,
  Download,
  Loader2,
  MessageCircle,
  Send,
} from "lucide-react";
import { apiFetch, downloadBlob } from "../api/client";
import type { AvailabilitySlotOut, InviteReplyOut, PublicBookingOut } from "../types";

function formatDateTime(value?: string | null): string {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("id-ID", {
    dateStyle: "full",
    timeStyle: "short",
  }).format(date);
}

function formatSlot(slot: AvailabilitySlotOut): string {
  return `${formatDateTime(slot.start_time)} s/d ${formatDateTime(slot.end_time)}`;
}

export function PublicBookingPage() {
  const { token } = useParams<{ token: string }>();

  const [booking, setBooking] = useState<PublicBookingOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [selectedSlotId, setSelectedSlotId] = useState<number | null>(null);
  const [message, setMessage] = useState("");
  const [reply, setReply] = useState<InviteReplyOut | null>(null);

  async function loadBooking() {
    if (!token) {
      setError("Tautan undangan tidak valid.");
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const data = await apiFetch<PublicBookingOut>(`/public/booking/${encodeURIComponent(token)}`);
      setBooking(data);
      setSelectedSlotId((current) =>
        current && data.available_slots.some((slot) => slot.id === current)
          ? current
          : data.available_slots[0]?.id ?? null,
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal memuat halaman penjadwalan.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadBooking();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  async function handleBook() {
    if (!token || !selectedSlotId) {
      setError("Pilih salah satu jadwal yang tersedia terlebih dahulu.");
      return;
    }

    const hadBooking = Boolean(booking?.booked_slot);
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await apiFetch(`/public/booking/${encodeURIComponent(token)}/book`, {
        method: "POST",
        body: JSON.stringify({ slot_id: selectedSlotId }),
      });
      await loadBooking();
      setNotice(
        hadBooking
          ? "Jadwal interview berhasil diubah."
          : "Jadwal interview berhasil dikonfirmasi.",
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal mengonfirmasi jadwal interview.");
    } finally {
      setBusy(false);
    }
  }

  async function handleDownloadCalendar() {
    if (!token) return;
    setError("");
    try {
      await downloadBlob(
        `/public/booking/${encodeURIComponent(token)}/calendar.ics`,
        `interview-${token}.ics`,
      );
      setNotice("Kalender interview (.ics) berhasil diunduh.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal mengunduh kalender interview.");
    }
  }

  async function handleQuestion(event: React.FormEvent) {
    event.preventDefault();
    if (!token) return;
    const text = message.trim();
    if (!text) {
      setError("Tulis pertanyaan Anda terlebih dahulu.");
      return;
    }

    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await apiFetch<InviteReplyOut>(
        `/public/booking/${encodeURIComponent(token)}/message`,
        {
          method: "POST",
          body: JSON.stringify({ message: text }),
        },
      );
      setReply(result);
      setMessage("");
      setNotice("Pertanyaan Anda telah terkirim.");
      await loadBooking();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal mengirim pertanyaan ke HR.");
    } finally {
      setBusy(false);
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500">
        <Loader2 className="mr-2 animate-spin" size={18} />
        Memuat halaman penjadwalan...
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 px-4 py-10">
      <div className="mx-auto max-w-3xl space-y-6">
        <header className="rounded-xl border border-slate-200 bg-white p-6">
          <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-indigo-600">
            <Calendar size={16} />
            Penjadwalan Interview
          </div>
          <h1 className="text-2xl font-bold text-slate-900">
            {booking?.job_title || "Jadwal Interview"}
          </h1>
          <p className="mt-2 text-sm text-slate-600">
            Silakan pilih salah satu slot yang tersedia, lalu konfirmasi jadwal interview Anda.
            {booking?.candidate_anon_code
              ? ` Kode kandidat Anda: ${booking.candidate_anon_code}.`
              : ""}
          </p>
          {booking?.booked_slot && (
            <p className="mt-3 inline-flex items-center gap-1.5 rounded-lg bg-emerald-50 px-3 py-2 text-sm font-medium text-emerald-800">
              <CheckCircle2 size={16} />
              Jadwal saat ini: {formatSlot(booking.booked_slot)} •{" "}
              {booking.booked_slot.location_or_link}
            </p>
          )}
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

        {booking?.status === "escalated_to_hr" && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
            <span className="font-semibold">Eskalasi ke HR:</span>{" "}
            {booking.escalation_reason || "Pertanyaan Anda sedang ditangani tim HR."}
          </div>
        )}

        <section className="rounded-xl border border-slate-200 bg-white p-6">
          <h2 className="text-lg font-bold text-slate-900">Slot Tersedia</h2>
          <p className="mt-1 text-sm text-slate-500">
            Klik slot yang paling sesuai untuk Anda. Anda dapat mengubah jadwal kapan saja sebelum
            interview berlangsung.
          </p>

          {booking?.available_slots.length === 0 ? (
            <p className="mt-4 rounded-lg bg-slate-50 p-4 text-sm text-slate-500">
              Saat ini belum ada slot yang tersedia. Silakan hubungi HR untuk informasi lebih lanjut.
            </p>
          ) : (
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              {(booking?.available_slots || []).map((slot) => {
                const selected = selectedSlotId === slot.id;
                return (
                  <button
                    key={slot.id}
                    type="button"
                    onClick={() => setSelectedSlotId(slot.id)}
                    aria-pressed={selected}
                    className={`rounded-xl border p-4 text-left transition ${
                      selected
                        ? "border-indigo-500 bg-indigo-50 ring-2 ring-indigo-200"
                        : "border-slate-200 bg-white hover:border-indigo-300 hover:bg-slate-50"
                    }`}
                  >
                    <span className="block text-sm font-semibold text-slate-900">
                      {formatSlot(slot)}
                    </span>
                    <span className="mt-1 block text-xs text-slate-600">
                      {slot.location_or_link}
                    </span>
                    <span className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-indigo-700">
                      {selected ? (
                        <>
                          <CheckCircle2 size={14} /> Slot dipilih
                        </>
                      ) : (
                        "Pilih slot ini"
                      )}
                    </span>
                  </button>
                );
              })}
            </div>
          )}

          <div className="mt-5 flex flex-wrap gap-3">
            <button
              type="button"
              onClick={() => void handleBook()}
              disabled={!selectedSlotId || busy}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300"
            >
              {busy && <Loader2 className="animate-spin" size={16} />}
              Konfirmasi / Ubah Jadwal
            </button>
            {booking?.booked_slot && (
              <button
                type="button"
                onClick={() => void handleDownloadCalendar()}
                className="inline-flex items-center gap-2 rounded-lg border border-emerald-300 px-4 py-2.5 text-sm font-semibold text-emerald-700 hover:bg-emerald-50"
              >
                <Download size={16} />
                Unduh Kalender (.ics)
              </button>
            )}
          </div>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-6">
          <div className="flex items-center gap-2">
            <MessageCircle className="text-indigo-600" size={19} />
            <h2 className="text-lg font-bold text-slate-900">Ajukan Pertanyaan ke HR</h2>
          </div>
          <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
            <AlertCircle className="mr-1 inline-block align-[-2px]" size={14} />
            Pertanyaan seputar gaji, salary, tunjangan, benefit, BPJS, THR, kompensasi, negosiasi,
            kontrak/PKWT, offering, atau bonus akan diteruskan ke tim HR dan ditangani secara
            khusus. Tim HR akan menghubungi Anda langsung.
          </div>

          <form onSubmit={handleQuestion} className="mt-4 space-y-3">
            <textarea
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              rows={4}
              placeholder="Tulis pertanyaan Anda untuk tim HR..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
            />
            <button
              type="submit"
              disabled={busy || !message.trim()}
              className="inline-flex items-center gap-2 rounded-lg bg-slate-800 px-4 py-2.5 text-sm font-semibold text-white hover:bg-slate-900 disabled:bg-slate-300"
            >
              <Send size={16} />
              Kirim Pertanyaan
            </button>
          </form>

          {reply?.escalation_notice && (
            <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3 py-3 text-sm text-red-800">
              <p className="font-semibold">Pertanyaan Anda diteruskan ke HR</p>
              <p className="mt-1">
                Topik terdeteksi: {reply.detected_topic}. {reply.escalation_notice}
              </p>
              <p className="mt-1 text-xs">
                Tim HR akan menindaklanjuti pertanyaan Anda. Anda tidak perlu mengirim ulang.
              </p>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}

export default PublicBookingPage;
