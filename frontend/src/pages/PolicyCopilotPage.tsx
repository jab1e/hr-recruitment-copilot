import React, { useEffect, useState } from "react";
import { BookOpen, FileText, Send, Trash2, Upload } from "lucide-react";
import { apiFetch } from "../api/client";
import { useAuth } from "../hooks/useAuth";
import type { PolicyAskResponse, PolicyCitationOut, PolicyDocumentOut } from "../types";

interface ChatMessage {
  id: number;
  role: "user" | "assistant";
  text: string;
  citations?: PolicyCitationOut[];
  providerUsed?: string;
}

export function PolicyCopilotPage() {
  const { user } = useAuth();
  const isHrAdmin = user?.role === "hr_admin";

  const [documents, setDocuments] = useState<PolicyDocumentOut[]>([]);
  const [loadingDocs, setLoadingDocs] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Upload form state (HR Admin only)
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("Peraturan Perusahaan");
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);

  // Chat state
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);

  async function loadDocuments() {
    setLoadingDocs(true);
    try {
      const data = await apiFetch<PolicyDocumentOut[]>("/policies");
      setDocuments(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal memuat daftar dokumen kebijakan.");
    } finally {
      setLoadingDocs(false);
    }
  }

  useEffect(() => {
    void loadDocuments();
  }, []);

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!file) {
      setError("Pilih file dokumen (.pdf, .docx, atau .txt) terlebih dahulu.");
      return;
    }
    setError(null);
    setSuccessMsg(null);
    setUploading(true);

    try {
      const formData = new FormData();
      formData.append("title", title.trim() || file.name);
      formData.append("category", category.trim() || "SOP");
      formData.append("file", file);

      const created = await apiFetch<PolicyDocumentOut>("/policies/upload", {
        method: "POST",
        body: formData,
      });
      setDocuments((prev) => [created, ...prev]);
      setSuccessMsg(`Dokumen "${created.title}" berhasil diunggah (${created.chunk_count} bagian).`);
      setTitle("");
      setFile(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal mengunggah dokumen.");
    } finally {
      setUploading(false);
    }
  }

  async function handleDelete(docId: number, docTitle: string) {
    setError(null);
    setSuccessMsg(null);
    try {
      await apiFetch(`/policies/${docId}`, { method: "DELETE" });
      setDocuments((prev) => prev.filter((d) => d.id !== docId));
      setSuccessMsg(`Dokumen "${docTitle}" berhasil dihapus.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal menghapus dokumen.");
    }
  }

  async function handleAsk(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = question.trim();
    if (!trimmed || asking) return;

    setError(null);
    const userMsg: ChatMessage = {
      id: Date.now(),
      role: "user",
      text: trimmed,
    };
    setMessages((prev) => [...prev, userMsg]);
    setQuestion("");
    setAsking(true);

    try {
      const res = await apiFetch<PolicyAskResponse>("/policies/ask", {
        method: "POST",
        body: JSON.stringify({ question: trimmed }),
      });
      const assistantMsg: ChatMessage = {
        id: Date.now() + 1,
        role: "assistant",
        text: res.answer,
        citations: res.citations,
        providerUsed: res.provider_used,
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal memproses pertanyaan.");
    } finally {
      setAsking(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <BookOpen className="w-6 h-6 text-indigo-600" />
          HR Policy Copilot
        </h1>
        <p className="text-sm text-slate-600 mt-1">
          Tanyakan aturan perusahaan, SOP, cuti, lembur, atau tunjangan berdasarkan dokumen resmi dengan sitasi pasal.
        </p>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-sm text-red-700">
          {error}
        </div>
      )}
      {successMsg && (
        <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-sm text-emerald-700">
          {successMsg}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Sidebar: Dokumen & Upload */}
        <div className="space-y-4 lg:col-span-1">
          {isHrAdmin && (
            <form
              onSubmit={handleUpload}
              className="bg-white rounded-xl border border-slate-200 p-4 space-y-3"
            >
              <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-1.5">
                <Upload className="w-4 h-4 text-indigo-600" />
                Unggah Dokumen SOP / PP
              </h2>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Judul Dokumen</label>
                <input
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Contoh: Peraturan Perusahaan 2026"
                  required
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Kategori</label>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="Peraturan Perusahaan">Peraturan Perusahaan</option>
                  <option value="SOP">SOP</option>
                  <option value="Kebijakan Cuti & Lembur">Kebijakan Cuti & Lembur</option>
                  <option value="Benefit & Tunjangan">Benefit & Tunjangan</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">File (.pdf, .docx, .txt)</label>
                <input
                  type="file"
                  accept=".pdf,.docx,.txt,.md"
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                  className="w-full text-xs text-slate-600 file:mr-2 file:py-1.5 file:px-3 file:rounded-md file:border-0 file:text-xs file:font-medium file:bg-indigo-50 file:text-indigo-700 hover:file:bg-indigo-100"
                />
              </div>
              <button
                type="submit"
                disabled={uploading}
                className="w-full py-2 px-3 rounded-lg bg-indigo-600 text-white text-xs font-medium hover:bg-indigo-700 disabled:opacity-50"
              >
                {uploading ? "Mengunggah..." : "Unggah Dokumen"}
              </button>
            </form>
          )}

          <div className="bg-white rounded-xl border border-slate-200 p-4 space-y-3">
            <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-1.5">
              <FileText className="w-4 h-4 text-indigo-600" />
              Dokumen Tersedia ({documents.length})
            </h2>
            {loadingDocs ? (
              <p className="text-xs text-slate-500 py-4 text-center">Memuat dokumen...</p>
            ) : documents.length === 0 ? (
              <p className="text-xs text-slate-500 py-4 text-center">Belum ada dokumen kebijakan yang diunggah.</p>
            ) : (
              <div className="divide-y divide-slate-100">
                {documents.map((doc) => (
                  <div key={doc.id} className="py-2.5 flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="text-xs font-semibold text-slate-900 truncate">{doc.title}</p>
                      <p className="text-[11px] text-slate-500">
                        {doc.category} • {doc.chunk_count} bagian
                      </p>
                    </div>
                    {isHrAdmin && (
                      <button
                        type="button"
                        onClick={() => handleDelete(doc.id, doc.title)}
                        className="p-1 rounded text-slate-400 hover:text-red-600 hover:bg-red-50 shrink-0"
                        title="Hapus dokumen"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Main Chat Area */}
        <div className="bg-white rounded-xl border border-slate-200 flex flex-col h-[600px] lg:col-span-2">
          <div className="px-4 py-3 border-b border-slate-200">
            <h2 className="text-sm font-semibold text-slate-900">Tanya Jawab Kebijakan HR</h2>
            <p className="text-xs text-slate-500">
              Jawaban didasarkan pada dokumen SOP/Peraturan Perusahaan yang tersedia.
            </p>
          </div>

          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {messages.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center text-center text-slate-400 px-6">
                <BookOpen className="w-10 h-10 mb-2 text-slate-300" />
                <p className="text-sm font-medium text-slate-600">Belum ada percakapan</p>
                <p className="text-xs mt-1">
                  Contoh pertanyaan: "Berapa hari jatah cuti tahunan karyawan?" atau "Bagaimana aturan lembur hari libur?"
                </p>
              </div>
            ) : (
              messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex flex-col ${msg.role === "user" ? "items-end" : "items-start"}`}
                >
                  <div
                    className={`max-w-[85%] rounded-xl px-4 py-2.5 text-sm whitespace-pre-wrap ${
                      msg.role === "user"
                        ? "bg-indigo-600 text-white"
                        : "bg-slate-100 text-slate-800"
                    }`}
                  >
                    {msg.text}
                  </div>

                  {msg.role === "assistant" && msg.citations && msg.citations.length > 0 && (
                    <div className="mt-2 max-w-[85%] space-y-2">
                      <p className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                        Sitasi Pasal Resmi
                      </p>
                      {msg.citations.map((cit, idx) => (
                        <div
                          key={`${msg.id}-cit-${idx}`}
                          className="rounded-lg border border-indigo-100 bg-indigo-50/60 p-2.5 text-xs"
                        >
                          <div className="flex items-center justify-between gap-2 mb-1">
                            <span className="font-semibold text-indigo-900">
                              {cit.document_title} — {cit.section_label}
                            </span>
                            <span className="text-[10px] px-1.5 py-0.5 rounded bg-white text-indigo-700 border border-indigo-200">
                              Relevansi: {cit.score.toFixed(2)}
                            </span>
                          </div>
                          <p className="text-slate-700 leading-relaxed">{cit.excerpt}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))
            )}
          </div>

          <form onSubmit={handleAsk} className="p-3 border-t border-slate-200 flex items-center gap-2">
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Tulis pertanyaan tentang SOP atau Peraturan Perusahaan..."
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
            <button
              type="submit"
              disabled={asking || !question.trim()}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
            >
              <Send className="w-4 h-4" />
              {asking ? "Mengirim..." : "Tanya"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
