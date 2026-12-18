import React, { ChangeEvent, useEffect, useMemo, useState } from "react";
import {
  CheckCircle2,
  ClipboardCheck,
  Copy,
  Download,
  FileAudio,
  FileText,
  Loader2,
  Plus,
  Save,
  Sparkles,
  Upload,
  X,
} from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { apiFetch, downloadBlob } from "../api/client";
import type {
  Candidate,
  InterviewSession,
  InterviewUpdatePayload,
  Scorecard,
  ScorecardCategory,
  ScorecardCriterion,
  ScorecardRecommendation,
  ScorecardUpdatePayload,
} from "../types";

interface InterviewDetail extends InterviewSession {
  scorecard: Scorecard | null;
}

const recommendationLabels: Record<ScorecardRecommendation, string> = {
  strong_hire: "Sangat direkomendasikan",
  hire: "Direkomendasikan",
  consider: "Pertimbangkan",
  do_not_proceed: "Tidak dilanjutkan",
};

function candidateLabel(candidate?: Candidate | null): string {
  if (!candidate) return "Kandidat";
  return candidate.pii?.name || candidate.anon_code || `Kandidat #${candidate.id}`;
}

function formatDate(value?: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("id-ID", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

function newScorecardDraft(scorecard: Scorecard | null): ScorecardUpdatePayload {
  return {
    criteria_scores_json: scorecard?.criteria_scores_json ?? scorecard?.scores_json ?? [],
    strengths_json: scorecard?.strengths_json ?? [],
    red_flags_json: scorecard?.red_flags_json ?? [],
    overall_notes: scorecard?.overall_notes ?? "",
    feedback_email_draft: scorecard?.feedback_email_draft ?? "",
  };
}

function recommendationStyle(value: ScorecardRecommendation | null) {
  switch (value) {
    case "strong_hire":
      return "bg-emerald-100 text-emerald-800";
    case "hire":
      return "bg-green-100 text-green-800";
    case "consider":
      return "bg-amber-100 text-amber-800";
    case "do_not_proceed":
      return "bg-rose-100 text-rose-800";
    default:
      return "bg-slate-100 text-slate-600";
  }
}

export function InterviewWorkspacePage() {
  const { id } = useParams<{ id: string }>();
  const jobId = Number(id);

  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [sessions, setSessions] = useState<InterviewSession[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detail, setDetail] = useState<InterviewDetail | null>(null);
  const [scorecardDraft, setScorecardDraft] = useState<ScorecardUpdatePayload | null>(null);
  const [transcript, setTranscript] = useState("");
  const [rawNotes, setRawNotes] = useState("");
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [candidateToInterview, setCandidateToInterview] = useState("");
  const [audioFile, setAudioFile] = useState<File | null>(null);
  const [recordingConsent, setRecordingConsent] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const selectedCandidate = useMemo(
    () => candidates.find((candidate) => candidate.id === detail?.candidate_id) ?? null,
    [candidates, detail?.candidate_id],
  );

  const selectedSession = useMemo(
    () => sessions.find((session) => session.id === selectedId) ?? null,
    [sessions, selectedId],
  );

  async function loadWorkspace(preferredId?: number | null) {
    if (!Number.isFinite(jobId) || jobId <= 0) return;

    setLoading(true);
    setError("");
    try {
      const [candidateRows, sessionRows] = await Promise.all([
        apiFetch<Candidate[]>(`/jobs/${jobId}/candidates`),
        apiFetch<InterviewSession[]>(`/jobs/${jobId}/interviews`),
      ]);

      setCandidates(candidateRows);
      setSessions(sessionRows);

      const nextId =
        preferredId && sessionRows.some((session) => session.id === preferredId)
          ? preferredId
          : selectedId && sessionRows.some((session) => session.id === selectedId)
            ? selectedId
            : sessionRows[0]?.id ?? null;

      setSelectedId(nextId);
      if (!nextId) {
        setDetail(null);
        setScorecardDraft(null);
        setTranscript("");
        setRawNotes("");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal memuat sesi interview.");
    } finally {
      setLoading(false);
    }
  }

  async function loadInterview(interviewId: number) {
    setError("");
    try {
      const result = await apiFetch<InterviewDetail>(`/interviews/${interviewId}`);
      setDetail(result);
      setRecordingConsent(Boolean(result.recording_consent));
      setTranscript(result.transcript_text ?? "");
      setRawNotes(result.raw_notes ?? "");
      setScorecardDraft(result.scorecard ? newScorecardDraft(result.scorecard) : null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal memuat detail interview.");
    }
  }

  useEffect(() => {
    void loadWorkspace(null);
    // Load the workspace when the job changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [jobId]);

  useEffect(() => {
    if (selectedId !== null) {
      void loadInterview(selectedId);
    } else {
      setDetail(null);
    }
  }, [selectedId]);

  async function createInterview() {
    const candidateId = Number(candidateToInterview);
    if (!candidateId) {
      setError("Pilih kandidat terlebih dahulu.");
      return;
    }

    setBusy(true);
    setError("");
    setNotice("");
    try {
      const created = await apiFetch<InterviewSession>(
        `/candidates/${candidateId}/interviews`,
        {
          method: "POST",
          body: JSON.stringify({}),
        },
      );
      setShowCreateModal(false);
      setCandidateToInterview("");
      await loadWorkspace(created.id);
      setNotice("Sesi interview berhasil dibuat.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal membuat sesi interview.");
    } finally {
      setBusy(false);
    }
  }

  function onAudioSelected(event: ChangeEvent<HTMLInputElement>) {
    setAudioFile(event.target.files?.[0] ?? null);
  }

  async function uploadAudio() {
    if (!detail || !audioFile) return;
    if (!recordingConsent) {
      setError("Persetujuan rekaman wajib diberikan sebelum mengunggah audio.");
      return;
    }

    setBusy(true);
    setError("");
    setNotice("");
    try {
      const form = new FormData();
      form.append("file", audioFile);
      form.append("recording_consent", "true");

      await apiFetch(`/interviews/${detail.id}/audio`, {
        method: "POST",
        body: form,
      });
      setAudioFile(null);
      setNotice("Audio berhasil diunggah dan transkrip telah dibuat.");
      await loadWorkspace(detail.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal mengunggah audio.");
    } finally {
      setBusy(false);
    }
  }

  async function saveTranscriptAndNotes() {
    if (!detail) return;

    setBusy(true);
    setError("");
    setNotice("");
    try {
      const payload: InterviewUpdatePayload = {
        transcript_text: transcript,
        raw_notes: rawNotes,
      };
      const updated = await apiFetch<InterviewDetail>(`/interviews/${detail.id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      setDetail(updated);
      setNotice("Transkrip dan catatan berhasil disimpan.");
      await loadWorkspace(detail.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal menyimpan transkrip dan catatan.");
    } finally {
      setBusy(false);
    }
  }

  async function generateScorecard() {
    if (!detail) return;

    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await apiFetch<Scorecard | { scorecard: Scorecard }>(
        `/interviews/${detail.id}/scorecard/generate`,
        { method: "POST", body: JSON.stringify({}) },
      );
      const scorecard = "scorecard" in result ? result.scorecard : result;
      setDetail((current) => (current ? { ...current, scorecard } : current));
      setScorecardDraft(newScorecardDraft(scorecard));
      setNotice("Draft scorecard berhasil dibuat.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal membuat scorecard.");
    } finally {
      setBusy(false);
    }
  }

  function updateCriterion(
    index: number,
    key: keyof ScorecardCriterion,
    value: string | number,
  ) {
    setScorecardDraft((current) => {
      if (!current) return current;
      const criteria = [...current.criteria_scores_json];
      criteria[index] = { ...criteria[index], [key]: value };
      return { ...current, criteria_scores_json: criteria };
    });
  }

  function updateStringList(
    field: "strengths_json" | "red_flags_json",
    value: string,
  ) {
    setScorecardDraft((current) =>
      current
        ? {
            ...current,
            [field]: value.split("\n"),
          }
        : current,
    );
  }

  async function saveScorecard() {
    if (!detail || !scorecardDraft) return;

    setBusy(true);
    setError("");
    setNotice("");
    try {
      const updated = await apiFetch<Scorecard>(
        `/interviews/${detail.id}/scorecard`,
        {
          method: "PUT",
          body: JSON.stringify(scorecardDraft),
        },
      );
      setDetail((current) => (current ? { ...current, scorecard: updated } : current));
      setScorecardDraft(newScorecardDraft(updated));
      setNotice("Draft scorecard berhasil disimpan.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal menyimpan scorecard.");
    } finally {
      setBusy(false);
    }
  }

  async function finalizeScorecard() {
    if (!detail) return;

    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await apiFetch<Scorecard | { scorecard: Scorecard }>(
        `/interviews/${detail.id}/scorecard/finalize`,
        { method: "POST", body: JSON.stringify({}) },
      );
      const scorecard = "scorecard" in result ? result.scorecard : result;
      setDetail((current) => (current ? { ...current, scorecard } : current));
      setScorecardDraft(newScorecardDraft(scorecard));
      setNotice("Scorecard berhasil difinalisasi.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal memfinalisasi scorecard.");
    } finally {
      setBusy(false);
    }
  }

  async function copyFeedbackEmail() {
    const draft = scorecardDraft?.feedback_email_draft ?? "";
    if (!draft) return;

    try {
      await navigator.clipboard.writeText(draft);
      setNotice("Draft email berhasil disalin.");
    } catch {
      setError("Draft email tidak dapat disalin dari browser ini.");
    }
  }

  async function downloadScorecard() {
    if (!detail) return;
    setError("");
    try {
      await downloadBlob(
        `/interviews/${detail.id}/scorecard.pdf`,
        `scorecard-interview-${detail.id}.pdf`,
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal mengunduh PDF.");
    }
  }

  const finalized = detail?.scorecard?.status === "finalized";

  return (
    <div className="mx-auto max-w-7xl space-y-6 p-4 md:p-8">
      <header className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <Link
            to="/"
            className="mb-3 inline-flex items-center text-sm text-slate-500 hover:text-slate-800"
          >
            ← Kembali ke daftar lowongan
          </Link>
          <h1 className="text-2xl font-bold text-slate-900">Workspace Interview</h1>
          <p className="mt-1 text-sm text-slate-500">
            Kelola sesi, transkrip, dan scorecard kandidat.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreateModal(true)}
          className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          <Plus size={17} />
          Sesi Interview Baru
        </button>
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
          Memuat sesi interview...
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-[280px_minmax(0,1fr)]">
          <aside className="rounded-xl border border-slate-200 bg-white p-4">
            <h2 className="mb-3 text-sm font-semibold text-slate-900">Sesi Interview</h2>
            {sessions.length === 0 ? (
              <p className="rounded-lg bg-slate-50 p-3 text-sm text-slate-500">
                Belum ada sesi interview untuk lowongan ini.
              </p>
            ) : (
              <div className="space-y-2">
                {sessions.map((session) => {
                  const candidate = candidates.find((item) => item.id === session.candidate_id);
                  const active = session.id === selectedId;
                  return (
                    <button
                      key={session.id}
                      type="button"
                      onClick={() => setSelectedId(session.id)}
                      className={`w-full rounded-lg border p-3 text-left transition ${
                        active
                          ? "border-indigo-300 bg-indigo-50"
                          : "border-slate-200 hover:bg-slate-50"
                      }`}
                    >
                      <span className="block truncate text-sm font-semibold text-slate-900">
                        {session.candidate_label || candidateLabel(candidate)}
                      </span>
                      <span className="mt-1 block text-xs text-slate-500">
                        Sesi #{session.id} · {formatDate(session.created_at)}
                      </span>
                    </button>
                  );
                })}
              </div>
            )}
          </aside>

          <main className="min-w-0 space-y-6">
            {!detail ? (
              <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
                <ClipboardCheck className="mx-auto mb-3 text-slate-400" size={32} />
                <h2 className="font-semibold text-slate-800">Pilih sesi interview</h2>
                <p className="mt-1 text-sm text-slate-500">
                  Pilih sesi yang sudah ada atau buat sesi baru untuk memulai.
                </p>
              </div>
            ) : (
              <>
                <section className="rounded-xl border border-slate-200 bg-white p-5">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                        Kandidat
                      </p>
                      <h2 className="mt-1 text-lg font-bold text-slate-900">
                        {detail.candidate_label || candidateLabel(selectedCandidate)}
                      </h2>
                      <p className="mt-1 text-sm text-slate-500">
                        Sesi #{detail.id} · Dibuat {formatDate(detail.created_at)}
                      </p>
                    </div>
                    {finalized && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-3 py-1 text-xs font-semibold text-emerald-800">
                        <CheckCircle2 size={14} />
                        Final
                      </span>
                    )}
                  </div>
                </section>

                <section className="rounded-xl border border-slate-200 bg-white p-5">
                  <div className="mb-4 flex items-center gap-2">
                    <FileAudio className="text-indigo-600" size={19} />
                    <h2 className="font-semibold text-slate-900">Rekaman Audio</h2>
                  </div>

                  {detail.audio_filename && (
                    <p className="mb-3 text-sm text-slate-600">
                      Audio: <span className="font-medium">{detail.audio_filename}</span>
                      {detail.audio_expires_at && (
                        <> · Retensi sampai {formatDate(detail.audio_expires_at)}</>
                      )}
                    </p>
                  )}

                  <label className="mb-4 flex cursor-pointer items-start gap-3 rounded-lg border border-slate-200 bg-slate-50 p-3">
                    <input
                      type="checkbox"
                      checked={recordingConsent}
                      onChange={(event) => setRecordingConsent(event.target.checked)}
                      className="mt-1 h-4 w-4 rounded border-slate-300 text-indigo-600"
                    />
                    <span className="text-sm text-slate-700">
                      Saya memastikan persetujuan kandidat untuk merekam dan memproses audio
                      interview telah diperoleh.
                    </span>
                  </label>

                  <div className="flex flex-col gap-3 sm:flex-row">
                    <input
                      type="file"
                      accept=".mp3,.wav,.m4a,.webm,.ogg,audio/*"
                      onChange={onAudioSelected}
                      className="block w-full text-sm text-slate-600 file:mr-3 file:rounded-md file:border-0 file:bg-slate-100 file:px-3 file:py-2 file:text-sm file:font-medium file:text-slate-700"
                    />
                    <button
                      type="button"
                      onClick={() => void uploadAudio()}
                      disabled={!audioFile || !recordingConsent || busy}
                      className="inline-flex shrink-0 items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300"
                    >
                      {busy ? <Loader2 className="animate-spin" size={16} /> : <Upload size={16} />}
                      Unggah & Transkripsikan
                    </button>
                  </div>
                </section>

                <section className="rounded-xl border border-slate-200 bg-white p-5">
                  <div className="mb-4 flex items-center gap-2">
                    <FileText className="text-indigo-600" size={19} />
                    <h2 className="font-semibold text-slate-900">Transkrip & Catatan Mentah</h2>
                  </div>
                  <div className="grid gap-4 xl:grid-cols-2">
                    <label className="block">
                      <span className="mb-1.5 block text-sm font-medium text-slate-700">Transkrip</span>
                      <textarea
                        value={transcript}
                        onChange={(event) => setTranscript(event.target.value)}
                        rows={12}
                        placeholder="Pewawancara: ...&#10;Kandidat: ..."
                        className="w-full rounded-lg border border-slate-300 p-3 text-sm leading-6 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                      />
                    </label>
                    <label className="block">
                      <span className="mb-1.5 block text-sm font-medium text-slate-700">Catatan mentah</span>
                      <textarea
                        value={rawNotes}
                        onChange={(event) => setRawNotes(event.target.value)}
                        rows={12}
                        placeholder="Tambahkan catatan selama interview..."
                        className="w-full rounded-lg border border-slate-300 p-3 text-sm leading-6 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                      />
                    </label>
                  </div>
                  <div className="mt-4 flex flex-wrap gap-3">
                    <button
                      type="button"
                      onClick={() => void saveTranscriptAndNotes()}
                      disabled={busy}
                      className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                    >
                      <Save size={16} />
                      Simpan Transkrip & Catatan
                    </button>
                    <button
                      type="button"
                      onClick={() => void generateScorecard()}
                      disabled={busy || (!transcript.trim() && !rawNotes.trim()) || finalized}
                      className="inline-flex items-center gap-2 rounded-lg bg-violet-600 px-4 py-2 text-sm font-semibold text-white hover:bg-violet-700 disabled:cursor-not-allowed disabled:bg-slate-300"
                    >
                      <Sparkles size={16} />
                      Generate Scorecard dengan AI
                    </button>
                  </div>
                </section>

                {scorecardDraft && detail.scorecard && (
                  <section className="space-y-5 rounded-xl border border-slate-200 bg-white p-5">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <h2 className="text-lg font-bold text-slate-900">Scorecard</h2>
                        <p className="mt-1 text-sm text-slate-500">
                          {finalized ? "Scorecard sudah difinalisasi dan dikunci." : "Draft dapat diedit sampai difinalisasi."}
                        </p>
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded-full bg-indigo-100 px-3 py-1 text-sm font-bold text-indigo-800">
                          Skor: {detail.scorecard.overall_score ?? "—"}
                          {detail.scorecard.overall_score !== null ? "/100" : ""}
                        </span>
                        {detail.scorecard.recommendation && (
                          <span
                            className={`rounded-full px-3 py-1 text-sm font-semibold ${recommendationStyle(
                              detail.scorecard.recommendation,
                            )}`}
                          >
                            {recommendationLabels[detail.scorecard.recommendation]}
                          </span>
                        )}
                      </div>
                    </div>

                    {scorecardDraft.criteria_scores_json.length > 0 ? (
                      <div className="space-y-4">
                        {scorecardDraft.criteria_scores_json.map((criterion, index) => (
                          <div
                            key={`${criterion.criterion_id}-${index}`}
                            className="rounded-lg border border-slate-200 p-4"
                          >
                            <div className="mb-3 flex flex-wrap items-start justify-between gap-2">
                              <div>
                                <h3 className="font-semibold text-slate-900">{criterion.label}</h3>
                                <p className="mt-0.5 text-xs text-slate-500">
                                  {criterion.category === "must_have" ? "Must-have" : "Nice-to-have"}
                                  {criterion.weight !== undefined ? ` · Bobot ${criterion.weight}` : ""}
                                </p>
                              </div>
                              <label className="flex items-center gap-2 text-sm font-medium text-slate-700">
                                Skor
                                <select
                                  value={criterion.score}
                                  disabled={finalized}
                                  onChange={(event) =>
                                    updateCriterion(index, "score", Number(event.target.value))
                                  }
                                  className="rounded-md border border-slate-300 px-2 py-1 outline-none focus:border-indigo-500 disabled:bg-slate-100"
                                >
                                  {[1, 2, 3, 4, 5].map((score) => (
                                    <option key={score} value={score}>
                                      {score}
                                    </option>
                                  ))}
                                </select>
                              </label>
                            </div>
                            <label className="block">
                              <span className="mb-1 block text-xs font-medium text-slate-600">
                                Kutipan bukti verbatim
                              </span>
                              <textarea
                                value={criterion.evidence_quote}
                                disabled={finalized}
                                onChange={(event) =>
                                  updateCriterion(index, "evidence_quote", event.target.value)
                                }
                                rows={3}
                                className="w-full rounded-md border border-slate-300 p-3 text-sm italic leading-6 outline-none focus:border-indigo-500 disabled:bg-slate-50"
                              />
                            </label>
                            {criterion.notes_id && (
                              <p className="mt-2 text-xs text-slate-400">
                                Referensi catatan: {criterion.notes_id}
                              </p>
                            )}
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="rounded-lg bg-slate-50 p-4 text-sm text-slate-500">
                        Belum ada kriteria di scorecard.
                      </p>
                    )}

                    <div className="grid gap-4 md:grid-cols-2">
                      <label className="block">
                        <span className="mb-1.5 block text-sm font-medium text-slate-700">
                          Kekuatan
                        </span>
                        <textarea
                          value={scorecardDraft.strengths_json.join("\n")}
                          disabled={finalized}
                          onChange={(event) => updateStringList("strengths_json", event.target.value)}
                          rows={5}
                          placeholder="Satu poin per baris"
                          className="w-full rounded-lg border border-slate-300 p-3 text-sm outline-none focus:border-indigo-500 disabled:bg-slate-50"
                        />
                      </label>
                      <label className="block">
                        <span className="mb-1.5 block text-sm font-medium text-slate-700">
                          Red flags
                        </span>
                        <textarea
                          value={scorecardDraft.red_flags_json.join("\n")}
                          disabled={finalized}
                          onChange={(event) => updateStringList("red_flags_json", event.target.value)}
                          rows={5}
                          placeholder="Satu poin per baris"
                          className="w-full rounded-lg border border-slate-300 p-3 text-sm outline-none focus:border-indigo-500 disabled:bg-slate-50"
                        />
                      </label>
                    </div>

                    <label className="block">
                      <span className="mb-1.5 block text-sm font-medium text-slate-700">
                        Catatan keseluruhan
                      </span>
                      <textarea
                        value={scorecardDraft.overall_notes}
                        disabled={finalized}
                        onChange={(event) =>
                          setScorecardDraft((current) =>
                            current ? { ...current, overall_notes: event.target.value } : current,
                          )
                        }
                        rows={4}
                        className="w-full rounded-lg border border-slate-300 p-3 text-sm outline-none focus:border-indigo-500 disabled:bg-slate-50"
                      />
                    </label>

                    <label className="block">
                      <span className="mb-1.5 block text-sm font-medium text-slate-700">
                        Draft Email Feedback Kandidat
                      </span>
                      <textarea
                        value={scorecardDraft.feedback_email_draft}
                        disabled={finalized}
                        onChange={(event) =>
                          setScorecardDraft((current) =>
                            current
                              ? { ...current, feedback_email_draft: event.target.value }
                              : current,
                          )
                        }
                        rows={7}
                        className="w-full rounded-lg border border-slate-300 p-3 text-sm leading-6 outline-none focus:border-indigo-500 disabled:bg-slate-50"
                      />
                      <button
                        type="button"
                        onClick={() => void copyFeedbackEmail()}
                        disabled={!scorecardDraft.feedback_email_draft}
                        className="mt-2 inline-flex items-center gap-2 rounded-md border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                      >
                        <Copy size={15} />
                        Salin Draft Email
                      </button>
                    </label>

                    <div className="flex flex-wrap gap-3 border-t border-slate-200 pt-4">
                      <button
                        type="button"
                        onClick={() => void saveScorecard()}
                        disabled={busy || finalized}
                        className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        <Save size={16} />
                        Simpan Draft
                      </button>
                      <button
                        type="button"
                        onClick={() => void finalizeScorecard()}
                        disabled={busy || finalized}
                        className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:cursor-not-allowed disabled:bg-slate-300"
                      >
                        <CheckCircle2 size={16} />
                        Finalisasi Scorecard
                      </button>
                      <button
                        type="button"
                        onClick={() => void downloadScorecard()}
                        className="inline-flex items-center gap-2 rounded-lg border border-indigo-300 px-4 py-2 text-sm font-semibold text-indigo-700 hover:bg-indigo-50"
                      >
                        <Download size={16} />
                        Unduh Scorecard (.pdf)
                      </button>
                    </div>
                  </section>
                )}
              </>
            )}
          </main>
        </div>
      )}

      {showCreateModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/40 p-4">
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="create-interview-title"
            className="w-full max-w-md rounded-xl bg-white p-5 shadow-xl"
          >
            <div className="mb-4 flex items-center justify-between">
              <h2 id="create-interview-title" className="text-lg font-bold text-slate-900">
                Sesi Interview Baru
              </h2>
              <button
                type="button"
                aria-label="Tutup"
                onClick={() => setShowCreateModal(false)}
                className="rounded-md p-1 text-slate-500 hover:bg-slate-100"
              >
                <X size={19} />
              </button>
            </div>
            <label className="block">
              <span className="mb-1.5 block text-sm font-medium text-slate-700">Pilih kandidat</span>
              <select
                value={candidateToInterview}
                onChange={(event) => setCandidateToInterview(event.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-indigo-500"
              >
                <option value="">Pilih kandidat...</option>
                {candidates.map((candidate) => (
                  <option key={candidate.id} value={candidate.id}>
                    {candidateLabel(candidate)}
                  </option>
                ))}
              </select>
            </label>
            {candidates.length === 0 && (
              <p className="mt-2 text-sm text-amber-700">
                Belum ada kandidat pada lowongan ini.
              </p>
            )}
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowCreateModal(false)}
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Batal
              </button>
              <button
                type="button"
                onClick={() => void createInterview()}
                disabled={!candidateToInterview || busy}
                className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:bg-slate-300"
              >
                {busy && <Loader2 className="animate-spin" size={15} />}
                Buat Sesi
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default InterviewWorkspacePage;
