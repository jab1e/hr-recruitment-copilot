import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  BarChart3,
  Check,
  Clock,
  Copy,
  Download,
  FileSpreadsheet,
  MessageSquareQuote,
  Sparkles,
  Upload,
  Users,
} from "lucide-react";
import { apiFetch, downloadBlob } from "../api/client";
import { useAuth } from "../hooks/useAuth";
import type {
  AttendanceReportOut,
  FeedbackAssistMode,
  FeedbackReviewDraftOut,
  SurveyAnalysisOut,
  SurveyType,
} from "../types";

type AnalyticsTab = "surveys" | "feedback" | "attendance";

const SAMPLE_SURVEY_CSV = `divisi,skor,komentar
Engineering,2,Beban kerja terlalu berat dan sering lembur sampai malam sehingga mulai merasa burnout.
Engineering,4,Kolaborasi tim sangat baik dan rekan kerja saling membantu.
Sales,2,Kompensasi dan benefit kurang kompetitif dibanding perusahaan lain.
HR,5,Budaya kerja terbuka dan manajemen cukup suportif terhadap pengembangan karier.
Operations,3,Fasilitas dan sistem kerja internal perlu diperbarui agar lebih cepat.
Sales,1,Kepemimpinan kurang jelas dalam memberi arahan target kuartalan.`;

const SAMPLE_ATTENDANCE_CSV = `nama,divisi,tanggal,telat_menit,lembur_jam,status
Budi Santoso,Engineering,2026-03-01,25,12,hadir
Budi Santoso,Engineering,2026-03-02,30,11,hadir
Budi Santoso,Engineering,2026-03-03,20,10,hadir
Siti Aminah,Sales,2026-03-01,0,2,absen
Siti Aminah,Sales,2026-03-02,0,0,alpha
Siti Aminah,Sales,2026-03-03,0,0,mangkir
Andi Wijaya,HR,2026-03-01,5,2,hadir
Andi Wijaya,HR,2026-03-02,0,1,hadir`;

function triggerCsvDownload(filename: string, content: string) {
  const blob = new Blob([content], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function PeopleAnalyticsPage() {
  const { user } = useAuth();
  const isHrAdmin = user?.role === "hr_admin";

  const [activeTab, setActiveTab] = useState<AnalyticsTab>(isHrAdmin ? "surveys" : "feedback");
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // ---- Tab 1: Surveys (HR Admin only) ----
  const [surveys, setSurveys] = useState<SurveyAnalysisOut[]>([]);
  const [selectedSurvey, setSelectedSurvey] = useState<SurveyAnalysisOut | null>(null);
  const [surveyTitle, setSurveyTitle] = useState("");
  const [surveyType, setSurveyType] = useState<SurveyType>("engagement");
  const [surveyFile, setSurveyFile] = useState<File | null>(null);
  const [analyzingSurvey, setAnalyzingSurvey] = useState(false);

  // ---- Tab 2: Feedback & OKR (HR Admin & HM) ----
  const [feedbackDrafts, setFeedbackDrafts] = useState<FeedbackReviewDraftOut[]>([]);
  const [activeDraft, setActiveDraft] = useState<FeedbackReviewDraftOut | null>(null);
  const [employeeName, setEmployeeName] = useState("");
  const [department, setDepartment] = useState("");
  const [reviewPeriod, setReviewPeriod] = useState("Q1 2026");
  const [feedbackMode, setFeedbackMode] = useState<FeedbackAssistMode>("feedback_polish");
  const [rawNotes, setRawNotes] = useState("");
  const [generatingFeedback, setGeneratingFeedback] = useState(false);
  const [copiedId, setCopiedId] = useState<number | null>(null);

  // ---- Tab 3: Attendance (HR Admin only) ----
  const [attendanceReports, setAttendanceReports] = useState<AttendanceReportOut[]>([]);
  const [selectedAttendance, setSelectedAttendance] = useState<AttendanceReportOut | null>(null);
  const [attendanceTitle, setAttendanceTitle] = useState("");
  const [periodLabel, setPeriodLabel] = useState("Maret 2026");
  const [attendanceFile, setAttendanceFile] = useState<File | null>(null);
  const [analyzingAttendance, setAnalyzingAttendance] = useState(false);

  useEffect(() => {
    if (!isHrAdmin && activeTab !== "feedback") {
      setActiveTab("feedback");
    }
  }, [isHrAdmin, activeTab]);

  useEffect(() => {
    void loadFeedbackDrafts();
    if (isHrAdmin) {
      void loadSurveys();
      void loadAttendanceReports();
    }
  }, [isHrAdmin]);

  async function loadSurveys() {
    try {
      const data = await apiFetch<SurveyAnalysisOut[]>("/analytics/surveys");
      setSurveys(data);
      if (data.length > 0 && !selectedSurvey) {
        setSelectedSurvey(data[0]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal memuat laporan survei");
    }
  }

  async function loadFeedbackDrafts() {
    try {
      const data = await apiFetch<FeedbackReviewDraftOut[]>("/analytics/feedback");
      setFeedbackDrafts(data);
      if (data.length > 0 && !activeDraft) {
        setActiveDraft(data[0]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal memuat riwayat feedback");
    }
  }

  async function loadAttendanceReports() {
    try {
      const data = await apiFetch<AttendanceReportOut[]>("/analytics/attendance");
      setAttendanceReports(data);
      if (data.length > 0 && !selectedAttendance) {
        setSelectedAttendance(data[0]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal memuat laporan absensi");
    }
  }

  async function handleAnalyzeSurvey(e: React.FormEvent) {
    e.preventDefault();
    if (!surveyFile || !surveyTitle.trim()) {
      setError("Judul survei dan file CSV/XLSX wajib diisi.");
      return;
    }
    setError(null);
    setSuccessMsg(null);
    setAnalyzingSurvey(true);
    try {
      const form = new FormData();
      form.append("title", surveyTitle.trim());
      form.append("survey_type", surveyType);
      form.append("file", surveyFile);
      const created = await apiFetch<SurveyAnalysisOut>("/analytics/surveys/analyze", {
        method: "POST",
        body: form,
      });
      setSurveys((prev) => [created, ...prev]);
      setSelectedSurvey(created);
      setSurveyTitle("");
      setSurveyFile(null);
      setSuccessMsg("Analisis survei berhasil dibuat.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal menganalisis survei");
    } finally {
      setAnalyzingSurvey(false);
    }
  }

  async function handleExportSurveyXlsx(report: SurveyAnalysisOut) {
    setError(null);
    try {
      await downloadBlob(
        `/analytics/surveys/${report.id}/export/xlsx`,
        `laporan-survei-${report.id}.xlsx`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal mengunduh file XLSX");
    }
  }

  async function handleGenerateFeedback(e: React.FormEvent) {
    e.preventDefault();
    if (!employeeName.trim() || !reviewPeriod.trim() || !rawNotes.trim()) {
      setError("Nama karyawan, periode evaluasi, dan catatan mentah wajib diisi.");
      return;
    }
    setError(null);
    setSuccessMsg(null);
    setGeneratingFeedback(true);
    try {
      const created = await apiFetch<FeedbackReviewDraftOut>("/analytics/feedback/assist", {
        method: "POST",
        body: JSON.stringify({
          employee_name: employeeName.trim(),
          department: department.trim() || null,
          review_period: reviewPeriod.trim(),
          mode: feedbackMode,
          raw_notes: rawNotes.trim(),
        }),
      });
      setFeedbackDrafts((prev) => [created, ...prev]);
      setActiveDraft(created);
      setSuccessMsg("Draf feedback & OKR berhasil dibuat.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal membuat draf feedback");
    } finally {
      setGeneratingFeedback(false);
    }
  }

  async function handleCopyFeedback(draft: FeedbackReviewDraftOut) {
    try {
      await navigator.clipboard.writeText(draft.polished_feedback_id);
      setCopiedId(draft.id);
      setTimeout(() => setCopiedId((curr) => (curr === draft.id ? null : curr)), 2000);
    } catch {
      setError("Gagal menyalin feedback ke clipboard.");
    }
  }

  async function handleAnalyzeAttendance(e: React.FormEvent) {
    e.preventDefault();
    if (!attendanceFile || !attendanceTitle.trim() || !periodLabel.trim()) {
      setError("Judul laporan, periode, dan file CSV/XLSX absensi wajib diisi.");
      return;
    }
    setError(null);
    setSuccessMsg(null);
    setAnalyzingAttendance(true);
    try {
      const form = new FormData();
      form.append("title", attendanceTitle.trim());
      form.append("period_label", periodLabel.trim());
      form.append("file", attendanceFile);
      const created = await apiFetch<AttendanceReportOut>("/analytics/attendance/analyze", {
        method: "POST",
        body: form,
      });
      setAttendanceReports((prev) => [created, ...prev]);
      setSelectedAttendance(created);
      setAttendanceTitle("");
      setAttendanceFile(null);
      setSuccessMsg("Analisis anomali absensi berhasil dibuat.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal menganalisis file absensi");
    } finally {
      setAnalyzingAttendance(false);
    }
  }

  const surveySentimentTotal = selectedSurvey
    ? Math.max(
        1,
        selectedSurvey.sentiment_breakdown_json.positive +
          selectedSurvey.sentiment_breakdown_json.neutral +
          selectedSurvey.sentiment_breakdown_json.negative
      )
    : 1;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
            <BarChart3 className="w-6 h-6 text-indigo-600" />
            People Analytics &amp; Performa
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Analisis sentimen survei karyawan, asisten feedback SBI &amp; OKR bebas bias, serta deteksi anomali absensi dan burnout.
          </p>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      {successMsg && (
        <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-700 text-sm flex items-center gap-2">
          <Check className="w-4 h-4 shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}

      {/* Tabs */}
      <div className="border-b border-slate-200 flex gap-2 overflow-x-auto">
        {isHrAdmin && (
          <button
            type="button"
            onClick={() => setActiveTab("surveys")}
            className={`px-4 py-2.5 text-sm font-medium border-b-2 whitespace-nowrap flex items-center gap-2 ${
              activeTab === "surveys"
                ? "border-indigo-600 text-indigo-700"
                : "border-transparent text-slate-600 hover:text-slate-900"
            }`}
          >
            <MessageSquareQuote className="w-4 h-4" />
            Survei &amp; Exit Interview
          </button>
        )}
        <button
          type="button"
          onClick={() => setActiveTab("feedback")}
          className={`px-4 py-2.5 text-sm font-medium border-b-2 whitespace-nowrap flex items-center gap-2 ${
            activeTab === "feedback"
              ? "border-indigo-600 text-indigo-700"
              : "border-transparent text-slate-600 hover:text-slate-900"
          }`}
        >
          <Sparkles className="w-4 h-4" />
          Asisten Feedback &amp; OKR
        </button>
        {isHrAdmin && (
          <button
            type="button"
            onClick={() => setActiveTab("attendance")}
            className={`px-4 py-2.5 text-sm font-medium border-b-2 whitespace-nowrap flex items-center gap-2 ${
              activeTab === "attendance"
                ? "border-indigo-600 text-indigo-700"
                : "border-transparent text-slate-600 hover:text-slate-900"
            }`}
          >
            <Clock className="w-4 h-4" />
            Anomali Absensi &amp; Burnout
          </button>
        )}
      </div>

      {/* TAB 1: Survei & Exit Interview */}
      {activeTab === "surveys" && isHrAdmin && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="space-y-4">
            <form
              onSubmit={handleAnalyzeSurvey}
              className="bg-white border border-slate-200 rounded-xl p-4 space-y-4 shadow-sm"
            >
              <div className="flex items-center justify-between gap-2">
                <h2 className="font-semibold text-slate-900">Unggah Survei</h2>
                <button
                  type="button"
                  onClick={() => triggerCsvDownload("contoh-survei-karyawan.csv", SAMPLE_SURVEY_CSV)}
                  className="text-xs inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-slate-200 text-slate-700 hover:bg-slate-50"
                >
                  <Download className="w-3.5 h-3.5" />
                  Unduh Contoh CSV
                </button>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Judul Analisis</label>
                <input
                  type="text"
                  value={surveyTitle}
                  onChange={(e) => setSurveyTitle(e.target.value)}
                  placeholder="Contoh: Survei Engagement Q1 2026"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Jenis Survei</label>
                <select
                  value={surveyType}
                  onChange={(e) => setSurveyType(e.target.value as SurveyType)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="engagement">Engagement</option>
                  <option value="exit_interview">Exit Interview</option>
                  <option value="pulse">Pulse Survey</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">File CSV / XLSX</label>
                <input
                  type="file"
                  accept=".csv,.xlsx"
                  onChange={(e) => setSurveyFile(e.target.files?.[0] ?? null)}
                  className="w-full text-xs text-slate-600 file:mr-3 file:py-1.5 file:px-3 file:rounded-md file:border-0 file:bg-indigo-50 file:text-indigo-700 file:font-medium hover:file:bg-indigo-100"
                />
              </div>
              <button
                type="submit"
                disabled={analyzingSurvey}
                className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
              >
                <Upload className="w-4 h-4" />
                {analyzingSurvey ? "Menganalisis..." : "Analisis Survei"}
              </button>
            </form>

            <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
              <h3 className="font-semibold text-slate-900 text-sm mb-3">Riwayat Laporan Survei</h3>
              {surveys.length === 0 ? (
                <p className="text-xs text-slate-500">Belum ada laporan survei.</p>
              ) : (
                <div className="space-y-2 max-h-80 overflow-y-auto">
                  {surveys.map((s) => (
                    <button
                      key={s.id}
                      type="button"
                      onClick={() => setSelectedSurvey(s)}
                      className={`w-full text-left p-3 rounded-lg border text-sm transition ${
                        selectedSurvey?.id === s.id
                          ? "border-indigo-500 bg-indigo-50"
                          : "border-slate-200 hover:bg-slate-50"
                      }`}
                    >
                      <div className="font-medium text-slate-900">{s.title}</div>
                      <div className="text-xs text-slate-500 mt-0.5 flex items-center justify-between">
                        <span>{s.survey_type}</span>
                        <span>{s.total_responses} respons</span>
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="lg:col-span-2 space-y-4">
            {!selectedSurvey ? (
              <div className="bg-white border border-slate-200 rounded-xl p-8 text-center text-sm text-slate-500">
                Unggah file survei CSV/XLSX atau pilih laporan dari riwayat untuk melihat ringkasan sentimen dan tema.
              </div>
            ) : (
              <>
                <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-4">
                  <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
                    <div>
                      <h2 className="text-lg font-semibold text-slate-900">{selectedSurvey.title}</h2>
                      <p className="text-xs text-slate-500 mt-0.5">
                        File: {selectedSurvey.original_filename} &bull; {selectedSurvey.total_responses} respons &bull; Provider: {selectedSurvey.provider_used}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleExportSurveyXlsx(selectedSurvey)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-medium hover:bg-emerald-700"
                    >
                      <FileSpreadsheet className="w-4 h-4" />
                      Ekspor .xlsx
                    </button>
                  </div>

                  <p className="text-sm text-slate-700 bg-slate-50 p-3 rounded-lg border border-slate-100">
                    {selectedSurvey.summary_id}
                  </p>

                  {/* Sentiment Bars */}
                  <div className="space-y-2.5">
                    <h3 className="text-sm font-semibold text-slate-900">Distribusi Sentimen</h3>
                    {(
                      [
                        {
                          label: "Positif",
                          value: selectedSurvey.sentiment_breakdown_json.positive,
                          color: "bg-emerald-500",
                        },
                        {
                          label: "Netral",
                          value: selectedSurvey.sentiment_breakdown_json.neutral,
                          color: "bg-slate-400",
                        },
                        {
                          label: "Negatif",
                          value: selectedSurvey.sentiment_breakdown_json.negative,
                          color: "bg-rose-500",
                        },
                      ] as const
                    ).map((item) => {
                      const pct = Math.round((item.value / surveySentimentTotal) * 100);
                      return (
                        <div key={item.label} className="space-y-1">
                          <div className="flex justify-between text-xs text-slate-700">
                            <span>{item.label}</span>
                            <span>
                              {item.value} ({pct}%)
                            </span>
                          </div>
                          <div className="h-2.5 rounded-full bg-slate-100 overflow-hidden">
                            <div className={`h-full ${item.color}`} style={{ width: `${pct}%` }} />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>

                {/* Theme Cards */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {selectedSurvey.themes_json.map((theme) => (
                    <div key={theme.theme} className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <h4 className="font-semibold text-sm text-slate-900">{theme.theme}</h4>
                        <span className="text-xs px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700 font-medium">
                          {theme.count} sebutan
                        </span>
                      </div>
                      <div className="text-xs text-slate-500 capitalize">Sentimen dominan: {theme.sentiment}</div>
                      {theme.sample_quotes.length > 0 && (
                        <ul className="space-y-1 text-xs text-slate-600 list-disc list-inside">
                          {theme.sample_quotes.slice(0, 3).map((q, idx) => (
                            <li key={idx}>&ldquo;{q}&rdquo;</li>
                          ))}
                        </ul>
                      )}
                    </div>
                  ))}
                </div>

                {/* Actionable Insights */}
                {selectedSurvey.actionable_insights_json.length > 0 && (
                  <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-2">
                    <h3 className="text-sm font-semibold text-slate-900">Rekomendasi Tindak Lanjut</h3>
                    <ul className="list-disc list-inside text-sm text-slate-700 space-y-1">
                      {selectedSurvey.actionable_insights_json.map((insight, idx) => (
                        <li key={idx}>{insight}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Division Table */}
                <div className="bg-white border border-slate-200 rounded-xl overflow-hidden shadow-sm">
                  <div className="px-4 py-3 border-b border-slate-200">
                    <h3 className="text-sm font-semibold text-slate-900">Ringkasan per Divisi</h3>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                      <thead className="bg-slate-50 text-slate-600 text-xs">
                        <tr>
                          <th className="text-left px-4 py-2 font-medium">Divisi</th>
                          <th className="text-right px-4 py-2 font-medium">Jumlah Respons</th>
                          <th className="text-right px-4 py-2 font-medium">Rata-rata Skor</th>
                          <th className="text-right px-4 py-2 font-medium">Respons Negatif</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {selectedSurvey.division_breakdown_json.map((div) => (
                          <tr key={div.division}>
                            <td className="px-4 py-2.5 font-medium text-slate-900">{div.division}</td>
                            <td className="px-4 py-2.5 text-right text-slate-700">{div.count}</td>
                            <td className="px-4 py-2.5 text-right text-slate-700">
                              {div.avg_score !== null ? div.avg_score.toFixed(2) : "-"}
                            </td>
                            <td className="px-4 py-2.5 text-right text-rose-600 font-medium">{div.negative_count}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {/* TAB 2: Asisten Feedback & OKR */}
      {activeTab === "feedback" && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="space-y-4">
            <form
              onSubmit={handleGenerateFeedback}
              className="bg-white border border-slate-200 rounded-xl p-4 space-y-3 shadow-sm"
            >
              <h2 className="font-semibold text-slate-900">Buat Feedback / OKR</h2>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Nama Karyawan</label>
                <input
                  type="text"
                  value={employeeName}
                  onChange={(e) => setEmployeeName(e.target.value)}
                  placeholder="Contoh: Budi Santoso"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Departemen</label>
                  <input
                    type="text"
                    value={department}
                    onChange={(e) => setDepartment(e.target.value)}
                    placeholder="Engineering"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Periode</label>
                  <input
                    type="text"
                    value={reviewPeriod}
                    onChange={(e) => setReviewPeriod(e.target.value)}
                    placeholder="Q1 2026"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Mode</label>
                <select
                  value={feedbackMode}
                  onChange={(e) => setFeedbackMode(e.target.value as FeedbackAssistMode)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="feedback_polish">Perhalus Feedback (SBI)</option>
                  <option value="okr_builder">Susun OKR SMART</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Catatan Mentah</label>
                <textarea
                  rows={5}
                  value={rawNotes}
                  onChange={(e) => setRawNotes(e.target.value)}
                  placeholder="Tuliskan observasi kinerja atau target yang ingin dirapikan..."
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
              <button
                type="submit"
                disabled={generatingFeedback}
                className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
              >
                <Sparkles className="w-4 h-4" />
                {generatingFeedback ? "Memproses..." : "Proses dengan AI"}
              </button>
            </form>

            <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
              <h3 className="font-semibold text-slate-900 text-sm mb-3">Riwayat Draf</h3>
              {feedbackDrafts.length === 0 ? (
                <p className="text-xs text-slate-500">Belum ada draf feedback atau OKR.</p>
              ) : (
                <div className="space-y-2 max-h-80 overflow-y-auto">
                  {feedbackDrafts.map((d) => (
                    <button
                      key={d.id}
                      type="button"
                      onClick={() => setActiveDraft(d)}
                      className={`w-full text-left p-3 rounded-lg border text-sm transition ${
                        activeDraft?.id === d.id
                          ? "border-indigo-500 bg-indigo-50"
                          : "border-slate-200 hover:bg-slate-50"
                      }`}
                    >
                      <div className="font-medium text-slate-900">{d.employee_name}</div>
                      <div className="text-xs text-slate-500 mt-0.5 flex items-center justify-between">
                        <span>{d.review_period}</span>
                        <span>{d.mode === "okr_builder" ? "OKR" : "SBI"}</span>
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="lg:col-span-2 space-y-4">
            {!activeDraft ? (
              <div className="bg-white border border-slate-200 rounded-xl p-8 text-center text-sm text-slate-500">
                Isi formulir di sebelah kiri untuk menghasilkan feedback SBI bebas bias dan rekomendasi OKR SMART.
              </div>
            ) : (
              <div className="space-y-4">
                <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-4">
                  <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                    <div>
                      <h2 className="text-lg font-semibold text-slate-900">
                        {activeDraft.employee_name}
                        {activeDraft.department ? ` — ${activeDraft.department}` : ""}
                      </h2>
                      <p className="text-xs text-slate-500">
                        Periode: {activeDraft.review_period} &bull; Mode: {activeDraft.mode === "okr_builder" ? "OKR Builder" : "Feedback Polish (SBI)"} &bull; Provider: {activeDraft.provider_used}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleCopyFeedback(activeDraft)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      {copiedId === activeDraft.id ? (
                        <>
                          <Check className="w-3.5 h-3.5 text-emerald-600" />
                          Tersalin
                        </>
                      ) : (
                        <>
                          <Copy className="w-3.5 h-3.5" />
                          Salin Feedback
                        </>
                      )}
                    </button>
                  </div>

                  {/* Bias Warning Badges */}
                  <div className="space-y-1.5">
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Deteksi Bias</h3>
                    {activeDraft.bias_flags_json.length === 0 ? (
                      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 text-xs font-medium">
                        <Check className="w-3.5 h-3.5" />
                        Tidak ada kata bias terdeteksi
                      </span>
                    ) : (
                      <div className="flex flex-wrap gap-2">
                        {activeDraft.bias_flags_json.map((flag, idx) => (
                          <span
                            key={idx}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-amber-50 border border-amber-200 text-amber-800 text-xs font-medium"
                          >
                            <AlertTriangle className="w-3.5 h-3.5" />
                            {flag}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Polished SBI Feedback */}
                  <div className="space-y-1.5">
                    <h3 className="text-sm font-semibold text-slate-900">Feedback Konstruktif (SBI)</h3>
                    <div className="p-4 rounded-lg bg-slate-50 border border-slate-200 text-sm text-slate-800 whitespace-pre-wrap">
                      {activeDraft.polished_feedback_id}
                    </div>
                  </div>
                </div>

                {/* Suggested OKRs */}
                {activeDraft.suggested_okrs_json.length > 0 && (
                  <div className="space-y-3">
                    <h3 className="text-sm font-semibold text-slate-900">Rekomendasi OKR SMART</h3>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      {activeDraft.suggested_okrs_json.map((okr, idx) => (
                        <div key={idx} className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-2">
                          <div className="text-xs font-semibold text-indigo-600 uppercase tracking-wide">
                            Objective {idx + 1}
                          </div>
                          <p className="text-sm font-medium text-slate-900">{okr.objective}</p>
                          <ul className="list-disc list-inside text-xs text-slate-700 space-y-1 pt-1">
                            {okr.key_results.map((kr, kIdx) => (
                              <li key={kIdx}>{kr}</li>
                            ))}
                          </ul>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: Anomali Absensi & Burnout */}
      {activeTab === "attendance" && isHrAdmin && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="space-y-4">
            <form
              onSubmit={handleAnalyzeAttendance}
              className="bg-white border border-slate-200 rounded-xl p-4 space-y-4 shadow-sm"
            >
              <div className="flex items-center justify-between gap-2">
                <h2 className="font-semibold text-slate-900">Unggah Absensi</h2>
                <button
                  type="button"
                  onClick={() => triggerCsvDownload("contoh-absensi-karyawan.csv", SAMPLE_ATTENDANCE_CSV)}
                  className="text-xs inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-slate-200 text-slate-700 hover:bg-slate-50"
                >
                  <Download className="w-3.5 h-3.5" />
                  Unduh Contoh CSV
                </button>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Judul Laporan</label>
                <input
                  type="text"
                  value={attendanceTitle}
                  onChange={(e) => setAttendanceTitle(e.target.value)}
                  placeholder="Contoh: Laporan Absensi Maret 2026"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Periode</label>
                <input
                  type="text"
                  value={periodLabel}
                  onChange={(e) => setPeriodLabel(e.target.value)}
                  placeholder="Maret 2026"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">File CSV / XLSX</label>
                <input
                  type="file"
                  accept=".csv,.xlsx"
                  onChange={(e) => setAttendanceFile(e.target.files?.[0] ?? null)}
                  className="w-full text-xs text-slate-600 file:mr-3 file:py-1.5 file:px-3 file:rounded-md file:border-0 file:bg-indigo-50 file:text-indigo-700 file:font-medium hover:file:bg-indigo-100"
                />
              </div>
              <button
                type="submit"
                disabled={analyzingAttendance}
                className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
              >
                <Upload className="w-4 h-4" />
                {analyzingAttendance ? "Menganalisis..." : "Analisis Absensi"}
              </button>
            </form>

            <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
              <h3 className="font-semibold text-slate-900 text-sm mb-3">Riwayat Laporan Absensi</h3>
              {attendanceReports.length === 0 ? (
                <p className="text-xs text-slate-500">Belum ada laporan absensi.</p>
              ) : (
                <div className="space-y-2 max-h-80 overflow-y-auto">
                  {attendanceReports.map((r) => (
                    <button
                      key={r.id}
                      type="button"
                      onClick={() => setSelectedAttendance(r)}
                      className={`w-full text-left p-3 rounded-lg border text-sm transition ${
                        selectedAttendance?.id === r.id
                          ? "border-indigo-500 bg-indigo-50"
                          : "border-slate-200 hover:bg-slate-50"
                      }`}
                    >
                      <div className="font-medium text-slate-900">{r.title}</div>
                      <div className="text-xs text-slate-500 mt-0.5 flex items-center justify-between">
                        <span>{r.period_label}</span>
                        <span>{r.anomalies_count} anomali</span>
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="lg:col-span-2 space-y-4">
            {!selectedAttendance ? (
              <div className="bg-white border border-slate-200 rounded-xl p-8 text-center text-sm text-slate-500">
                Unggah file absensi CSV/XLSX atau pilih laporan dari riwayat untuk memantau risiko burnout dan keterlambatan.
              </div>
            ) : (
              <>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
                    <div className="text-xs text-slate-500 flex items-center gap-1.5">
                      <Users className="w-4 h-4 text-indigo-600" />
                      Total Karyawan
                    </div>
                    <div className="text-2xl font-bold text-slate-900 mt-1">{selectedAttendance.total_employees}</div>
                  </div>
                  <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
                    <div className="text-xs text-slate-500 flex items-center gap-1.5">
                      <AlertTriangle className="w-4 h-4 text-amber-500" />
                      Anomali
                    </div>
                    <div className="text-2xl font-bold text-amber-600 mt-1">{selectedAttendance.anomalies_count}</div>
                  </div>
                  <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
                    <div className="text-xs text-slate-500 flex items-center gap-1.5">
                      <AlertTriangle className="w-4 h-4 text-rose-600" />
                      Risiko Tinggi
                    </div>
                    <div className="text-2xl font-bold text-rose-600 mt-1">{selectedAttendance.high_risk_count}</div>
                  </div>
                </div>

                <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
                  <h2 className="text-sm font-semibold text-slate-900">{selectedAttendance.title}</h2>
                  <p className="text-xs text-slate-500 mt-0.5 mb-2">
                    Periode: {selectedAttendance.period_label} &bull; {selectedAttendance.total_records} catatan
                  </p>
                  <p className="text-sm text-slate-700 bg-slate-50 p-3 rounded-lg border border-slate-100">
                    {selectedAttendance.summary_id}
                  </p>
                </div>

                <div className="bg-white border border-slate-200 rounded-xl overflow-hidden shadow-sm">
                  <div className="px-4 py-3 border-b border-slate-200">
                    <h3 className="text-sm font-semibold text-slate-900">Daftar Risiko Burnout &amp; Keterlambatan</h3>
                  </div>
                  {selectedAttendance.anomalies_json.length === 0 ? (
                    <div className="p-6 text-center text-sm text-slate-500">Tidak ada anomali terdeteksi.</div>
                  ) : (
                    <div className="overflow-x-auto">
                      <table className="w-full text-sm">
                        <thead className="bg-slate-50 text-slate-600 text-xs">
                          <tr>
                            <th className="text-left px-4 py-2 font-medium">Karyawan</th>
                            <th className="text-left px-4 py-2 font-medium">Divisi</th>
                            <th className="text-right px-4 py-2 font-medium">Telat</th>
                            <th className="text-right px-4 py-2 font-medium">Lembur (jam)</th>
                            <th className="text-right px-4 py-2 font-medium">Absen</th>
                            <th className="text-left px-4 py-2 font-medium">Risiko</th>
                            <th className="text-left px-4 py-2 font-medium">Catatan</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {selectedAttendance.anomalies_json.map((row, idx) => (
                            <tr key={`${row.employee_name}-${idx}`}>
                              <td className="px-4 py-2.5 font-medium text-slate-900">{row.employee_name}</td>
                              <td className="px-4 py-2.5 text-slate-700">{row.division}</td>
                              <td className="px-4 py-2.5 text-right text-slate-700">{row.late_count}</td>
                              <td className="px-4 py-2.5 text-right text-slate-700">{row.total_overtime_hours}</td>
                              <td className="px-4 py-2.5 text-right text-slate-700">{row.absence_days}</td>
                              <td className="px-4 py-2.5">
                                <span
                                  className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${
                                    row.risk_level === "high"
                                      ? "bg-rose-100 text-rose-700"
                                      : "bg-amber-100 text-amber-800"
                                  }`}
                                >
                                  {row.risk_level === "high" ? "Tinggi" : "Sedang"}
                                </span>
                              </td>
                              <td className="px-4 py-2.5 text-xs text-slate-600">{row.flags.join(", ")}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
