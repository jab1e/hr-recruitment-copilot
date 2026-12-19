import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { CheckCircle2, Copy, Plus, UserCheck, XCircle } from "lucide-react";
import { apiFetch } from "../api/client";
import type { CandidateDetail, OnboardingCaseCreate, OnboardingCaseOut } from "../types";

const STATUS_BADGE: Record<string, { label: string; cls: string }> = {
  pending_docs: { label: "Menunggu Dokumen", cls: "bg-amber-50 text-amber-700" },
  in_review: { label: "Dalam Review", cls: "bg-blue-50 text-blue-700" },
  completed: { label: "Selesai", cls: "bg-emerald-50 text-emerald-700" },
};

const DOC_STATUS_BADGE: Record<string, { label: string; cls: string }> = {
  missing: { label: "Belum Diunggah", cls: "bg-slate-100 text-slate-600" },
  uploaded: { label: "Diunggah", cls: "bg-blue-50 text-blue-700" },
  verified: { label: "Terverifikasi", cls: "bg-emerald-50 text-emerald-700" },
  needs_reupload: { label: "Perlu Unggah Ulang", cls: "bg-red-50 text-red-700" },
};

export function OnboardingPage() {
  const [searchParams] = useSearchParams();
  const initialCandidateId = searchParams.get("candidate_id");

  const [cases, setCases] = useState<OnboardingCaseOut[]>([]);
  const [selectedCase, setSelectedCase] = useState<OnboardingCaseOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const [candidateId, setCandidateId] = useState(initialCandidateId || "");
  const [employeeName, setEmployeeName] = useState("");
  const [positionTitle, setPositionTitle] = useState("");
  const [startDate, setStartDate] = useState("");

  async function loadCases() {
    setLoading(true);
    try {
      const data = await apiFetch<OnboardingCaseOut[]>("/onboarding");
      setCases(data);
      if (data.length > 0 && !selectedCase) {
        setSelectedCase(data[0]);
      } else if (selectedCase) {
        const updated = data.find((c) => c.id === selectedCase.id) || null;
        setSelectedCase(updated);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal memuat daftar onboarding.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadCases();
  }, []);

  useEffect(() => {
    if (!initialCandidateId) return;
    let active = true;
    (async () => {
      try {
        const cand = await apiFetch<CandidateDetail>(`/candidates/${initialCandidateId}`);
        if (!active) return;
        if (cand.pii?.name) setEmployeeName(cand.pii.name);
      } catch {
        // Biarkan form diisi manual jika prefill gagal
      }
    })();
    return () => {
      active = false;
    };
  }, [initialCandidateId]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccessMsg(null);
    setSubmitting(true);
    try {
      const payload: OnboardingCaseCreate = {
        candidate_id: candidateId.trim() ? Number(candidateId.trim()) : null,
        employee_name: employeeName.trim() || null,
        position_title: positionTitle.trim() || null,
        start_date: startDate.trim() || null,
      };
      const created = await apiFetch<OnboardingCaseOut>("/onboarding", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setCases((prev) => [created, ...prev]);
      setSelectedCase(created);
      setSuccessMsg(`Kasus onboarding untuk ${created.employee_name} berhasil dibuat.`);
      setEmployeeName("");
      setPositionTitle("");
      setStartDate("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal membuat kasus onboarding.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleVerifyDoc(caseId: number, docId: number, status: "verified" | "needs_reupload") {
    setError(null);
    try {
      const updated = await apiFetch<OnboardingCaseOut>(`/onboarding/${caseId}/documents/${docId}`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      });
      setCases((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
      setSelectedCase(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal memperbarui status dokumen.");
    }
  }

  async function handleToggleMilestone(caseItem: OnboardingCaseOut, idx: number) {
    setError(null);
    const nextMilestones = caseItem.milestones_json.map((m, i) =>
      i === idx ? { ...m, completed: !m.completed } : m
    );
    try {
      const updated = await apiFetch<OnboardingCaseOut>(`/onboarding/${caseItem.id}/milestones`, {
        method: "PATCH",
        body: JSON.stringify({ milestones: nextMilestones }),
      });
      setCases((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
      setSelectedCase(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal memperbarui milestone.");
    }
  }

  function copyPortalLink(token: string) {
    const url = `${window.location.origin}/onboarding-portal/${token}`;
    void navigator.clipboard.writeText(url);
    setSuccessMsg("Tautan portal onboarding disalin ke clipboard.");
  }

  async function handleConvertToEmployee(caseItem: OnboardingCaseOut) {
    setError(null);
    setSuccessMsg(null);
    try {
      const emp = await apiFetch<{ employee_code: string; full_name: string }>(
        `/employees/from-onboarding/${caseItem.id}`,
        {
          method: "POST",
          body: JSON.stringify({ employment_type: "pkwt" }),
        }
      );
      setSuccessMsg(`${emp.full_name} berhasil dikonversi menjadi Karyawan Aktif (${emp.employee_code}).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal mengonversi ke karyawan aktif.");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <UserCheck className="w-6 h-6 text-indigo-600" />
          Onboarding Karyawan Baru
        </h1>
        <p className="text-sm text-slate-600 mt-1">
          Kelola daftar periksa dokumen wajib (KTP, NPWP, Ijazah, Rekening, BPJS) dan milestone Hari 1 / 7 / 30.
        </p>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-sm text-red-700">{error}</div>
      )}
      {successMsg && (
        <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-sm text-emerald-700">
          {successMsg}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="space-y-4 lg:col-span-1">
          <form onSubmit={handleCreate} className="bg-white rounded-xl border border-slate-200 p-4 space-y-3">
            <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-1.5">
              <Plus className="w-4 h-4 text-indigo-600" />
              Mulai Onboarding Baru
            </h2>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">ID Kandidat (Opsional)</label>
              <input
                type="number"
                value={candidateId}
                onChange={(e) => setCandidateId(e.target.value)}
                placeholder="Contoh: 12"
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Nama Karyawan</label>
              <input
                type="text"
                value={employeeName}
                onChange={(e) => setEmployeeName(e.target.value)}
                required={!candidateId.trim()}
                placeholder="Nama lengkap"
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Jabatan</label>
              <input
                type="text"
                value={positionTitle}
                onChange={(e) => setPositionTitle(e.target.value)}
                required={!candidateId.trim()}
                placeholder="Contoh: Product Designer"
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Tanggal Mulai</label>
              <input
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2 px-3 rounded-lg bg-indigo-600 text-white text-xs font-medium hover:bg-indigo-700 disabled:opacity-50"
            >
              {submitting ? "Membuat..." : "Buat Kasus Onboarding"}
            </button>
          </form>

          <div className="bg-white rounded-xl border border-slate-200 p-4 space-y-2">
            <h2 className="text-sm font-semibold text-slate-900">Daftar Kasus ({cases.length})</h2>
            {loading ? (
              <p className="text-xs text-slate-500 py-4 text-center">Memuat...</p>
            ) : cases.length === 0 ? (
              <p className="text-xs text-slate-500 py-4 text-center">Belum ada kasus onboarding.</p>
            ) : (
              <div className="space-y-2">
                {cases.map((c) => {
                  const badge = STATUS_BADGE[c.status] || { label: c.status, cls: "bg-slate-100 text-slate-700" };
                  return (
                    <button
                      key={c.id}
                      type="button"
                      onClick={() => setSelectedCase(c)}
                      className={`w-full text-left p-3 rounded-lg border transition ${
                        selectedCase?.id === c.id
                          ? "border-indigo-500 bg-indigo-50/50"
                          : "border-slate-200 hover:bg-slate-50"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-slate-900 truncate">{c.employee_name}</span>
                        <span className={`text-[10px] px-2 py-0.5 rounded-full font-medium ${badge.cls}`}>
                          {badge.label}
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-500 mt-0.5 truncate">{c.position_title}</p>
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 lg:col-span-2">
          {!selectedCase ? (
            <p className="text-sm text-slate-500 py-12 text-center">
              Pilih kasus onboarding di sebelah kiri untuk melihat detail dokumen dan milestone.
            </p>
          ) : (
            <div className="space-y-6">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-200">
                <div>
                  <h2 className="text-lg font-bold text-slate-900">{selectedCase.employee_name}</h2>
                  <p className="text-xs text-slate-600">
                    {selectedCase.position_title}
                    {selectedCase.start_date ? ` • Mulai: ${selectedCase.start_date}` : ""}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => handleConvertToEmployee(selectedCase)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-medium hover:bg-emerald-700"
                  >
                    <UserCheck className="w-3.5 h-3.5" />
                    Konversi ke Karyawan Aktif
                  </button>
                  <button
                    type="button"
                    onClick={() => copyPortalLink(selectedCase.portal_token)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-indigo-200 bg-indigo-50 text-indigo-700 text-xs font-medium hover:bg-indigo-100"
                  >
                    <Copy className="w-3.5 h-3.5" />
                    Salin Link Portal Kandidat
                  </button>
                </div>
              </div>

              <div>
                <h3 className="text-sm font-semibold text-slate-900 mb-3">Verifikasi Dokumen Wajib</h3>
                <div className="divide-y divide-slate-200 border border-slate-200 rounded-lg">
                  {selectedCase.documents.map((doc) => {
                    const docBadge = DOC_STATUS_BADGE[doc.status] || {
                      label: doc.status,
                      cls: "bg-slate-100 text-slate-600",
                    };
                    return (
                      <div key={doc.id} className="p-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="text-sm font-medium text-slate-900">{doc.label}</span>
                            <span className={`text-[11px] px-2 py-0.5 rounded-full font-medium ${docBadge.cls}`}>
                              {docBadge.label}
                            </span>
                          </div>
                          {doc.original_filename && (
                            <p className="text-xs text-slate-500 mt-0.5">File: {doc.original_filename}</p>
                          )}
                          {doc.auto_check_notes && (
                            <p className="text-xs text-slate-600 mt-0.5">{doc.auto_check_notes}</p>
                          )}
                        </div>
                        <div className="flex items-center gap-2 shrink-0">
                          <button
                            type="button"
                            onClick={() => handleVerifyDoc(selectedCase.id, doc.id, "verified")}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-emerald-600 text-white text-xs font-medium hover:bg-emerald-700"
                          >
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            Verifikasi
                          </button>
                          <button
                            type="button"
                            onClick={() => handleVerifyDoc(selectedCase.id, doc.id, "needs_reupload")}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-red-200 text-red-700 text-xs font-medium hover:bg-red-50"
                          >
                            <XCircle className="w-3.5 h-3.5" />
                            Minta Ulang
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              <div>
                <h3 className="text-sm font-semibold text-slate-900 mb-3">Milestone Onboarding</h3>
                <div className="space-y-2">
                  {selectedCase.milestones_json.map((m, idx) => (
                    <label
                      key={idx}
                      className="flex items-center gap-3 p-3 rounded-lg border border-slate-200 hover:bg-slate-50 cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={m.completed}
                        onChange={() => handleToggleMilestone(selectedCase, idx)}
                        className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                      />
                      <span className={`text-sm ${m.completed ? "line-through text-slate-400" : "text-slate-800"}`}>
                        {m.label}
                      </span>
                    </label>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
