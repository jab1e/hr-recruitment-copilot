import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { ShieldCheck, Upload } from "lucide-react";
import { apiFetch } from "../api/client";
import type { PublicOnboardingOut } from "../types";

const DOC_STATUS_BADGE: Record<string, { label: string; cls: string }> = {
  missing: { label: "Belum Diunggah", cls: "bg-slate-100 text-slate-600" },
  uploaded: { label: "Diunggah (Menunggu Verifikasi)", cls: "bg-blue-50 text-blue-700" },
  verified: { label: "Terverifikasi", cls: "bg-emerald-50 text-emerald-700" },
  needs_reupload: { label: "Perlu Unggah Ulang", cls: "bg-red-50 text-red-700" },
};

export function PublicOnboardingPage() {
  const { token } = useParams<{ token: string }>();
  const [data, setData] = useState<PublicOnboardingOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [uploadingType, setUploadingType] = useState<string | null>(null);

  async function loadPortal() {
    if (!token) return;
    setLoading(true);
    try {
      const res = await apiFetch<PublicOnboardingOut>(`/public/onboarding/${token}`);
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Tautan onboarding tidak ditemukan atau sudah kedaluwarsa.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadPortal();
  }, [token]);

  async function handleFileUpload(docType: string, file: File) {
    if (!token) return;
    setError(null);
    setUploadingType(docType);
    try {
      const formData = new FormData();
      formData.append("file", file);
      const updated = await apiFetch<PublicOnboardingOut>(`/public/onboarding/${token}/upload/${docType}`, {
        method: "POST",
        body: formData,
      });
      setData(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal mengunggah dokumen.");
    } finally {
      setUploadingType(null);
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center text-sm text-slate-500">
        Memuat portal onboarding...
      </div>
    );
  }

  if (!data) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
        <div className="bg-white rounded-xl border border-slate-200 p-6 max-w-md w-full text-center">
          <p className="text-sm text-red-600 font-medium">{error || "Portal tidak ditemukan."}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 py-10 px-4">
      <div className="max-w-2xl mx-auto space-y-6">
        <div className="bg-white rounded-xl border border-slate-200 p-6">
          <div className="flex items-center gap-2 text-indigo-600 font-semibold text-sm mb-2">
            <ShieldCheck className="w-5 h-5" />
            Portal Onboarding Karyawan
          </div>
          <h1 className="text-2xl font-bold text-slate-900">Selamat datang, {data.employee_name}</h1>
          <p className="text-sm text-slate-600 mt-1">
            Posisi: <span className="font-medium text-slate-800">{data.position_title}</span>
            {data.start_date ? ` • Tanggal Mulai: ${data.start_date}` : ""}
          </p>
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-sm text-red-700">{error}</div>
        )}

        <div className="bg-white rounded-xl border border-slate-200 p-6 space-y-4">
          <h2 className="text-base font-semibold text-slate-900">Unggah 5 Dokumen Wajib</h2>
          <div className="divide-y divide-slate-200">
            {data.documents.map((doc) => {
              const badge = DOC_STATUS_BADGE[doc.status] || {
                label: doc.status,
                cls: "bg-slate-100 text-slate-600",
              };
              return (
                <div key={doc.id} className="py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-semibold text-slate-900">{doc.label}</span>
                      <span className={`text-[11px] px-2 py-0.5 rounded-full font-medium ${badge.cls}`}>
                        {badge.label}
                      </span>
                    </div>
                    {doc.original_filename && (
                      <p className="text-xs text-slate-500 mt-0.5">File: {doc.original_filename}</p>
                    )}
                    {doc.auto_check_notes && (
                      <p className="text-xs text-slate-600 mt-0.5">{doc.auto_check_notes}</p>
                    )}
                  </div>

                  <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-medium hover:bg-indigo-700 cursor-pointer shrink-0">
                    <Upload className="w-3.5 h-3.5" />
                    {uploadingType === doc.doc_type ? "Mengunggah..." : "Unggah File"}
                    <input
                      type="file"
                      className="hidden"
                      disabled={uploadingType === doc.doc_type}
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        if (f) void handleFileUpload(doc.doc_type, f);
                      }}
                    />
                  </label>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
