import React, { useRef, useState } from "react";
import { UploadCloud } from "lucide-react";
import { getToken } from "../api/client";
import type { BatchJob } from "../types";

interface Props {
  jobId: number;
  onBatchComplete: () => void;
}

export function UploadZone({ jobId, onBatchComplete }: Props) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [batch, setBatch] = useState<BatchJob | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleFiles(fileList: FileList | null) {
    if (!fileList || fileList.length === 0) return;
    setError(null);
    setUploading(true);
    const form = new FormData();
    Array.from(fileList).forEach((f) => form.append("files", f));

    try {
      const created = await fetch(`/api/jobs/${jobId}/upload`, {
        method: "POST",
        body: form,
        headers: {
          Authorization: `Bearer ${getToken()}`,
        },
      });
      if (!created.ok) {
        let msg = `HTTP ${created.status}`;
        try {
          const err = await created.json();
          msg = err.detail || msg;
        } catch {
          // ignore parse errors
        }
        throw new Error(msg);
      }
      const createdData = await created.json();
      setBatch(createdData);

      if (createdData.status !== "completed" && createdData.status !== "completed_with_errors") {
        openSseStream(createdData.id);
      } else {
        setUploading(false);
        onBatchComplete();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal mengunggah CV");
      setUploading(false);
    }
  }

  function openSseStream(batchId: number) {
    const token = getToken();
    let reader: ReadableStreamDefaultReader<Uint8Array> | null = null;
    const decoder = new TextDecoder();
    let buffer = "";

    fetch(`/api/batches/${batchId}/events`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    })
      .then((resp) => {
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        reader = resp.body?.getReader() ?? null;
        if (!reader) throw new Error("No response body");
        return readStream();
      })
      .catch((err) => {
        console.error("SSE error:", err);
        return fallbackFetch(batchId);
      });

    async function readStream() {
      if (!reader) return;
      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n\n");
          buffer = lines.pop() ?? "";
          for (const line of lines) {
            if (line.startsWith("data: ")) {
              try {
                const data = JSON.parse(line.slice(6));
                setBatch(data);
                if (data.status === "completed" || data.status === "completed_with_errors") {
                  reader.cancel();
                  setUploading(false);
                  onBatchComplete();
                  return;
                }
              } catch {
                // ignore malformed messages
              }
            }
          }
        }
      } catch {
        await fallbackFetch(batchId);
      }
    }

    async function fallbackFetch(id: number) {
      try {
        const resp = await fetch(`/api/batches/${id}`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        const data = await resp.json();
        setBatch(data);
        if (data.status === "completed" || data.status === "completed_with_errors") {
          setUploading(false);
          onBatchComplete();
        }
      } catch {
        setUploading(false);
      }
    }
  }

  const pct = batch && batch.total_files > 0 ? Math.round((batch.processed_files / batch.total_files) * 100) : 0;

  return (
    <div
      className={`rounded-xl border-2 border-dashed transition-colors duration-150 overflow-hidden ${
        dragging
          ? "border-brand-600 bg-brand-50/75 dark:border-brand-400 dark:bg-brand-950/40"
          : "border-[#D6D4CC] dark:border-[#343D4F] bg-white dark:bg-[#151921] hover:border-brand-500/80 dark:hover:border-brand-400/70"
      }`}
    >
      <div
        role="button"
        tabIndex={0}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          handleFiles(e.dataTransfer.files);
        }}
        onClick={() => inputRef.current?.click()}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            inputRef.current?.click();
          }
        }}
        className="px-6 py-7 text-center cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-brand-500"
      >
        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".pdf,.docx,.jpg,.jpeg,.png,.txt,.zip"
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
        />
        <span
          className={`w-10 h-10 mx-auto mb-3 rounded-lg flex items-center justify-center transition-colors ${
            dragging
              ? "bg-brand-100 text-brand-700 dark:bg-brand-900/60 dark:text-brand-300"
              : "bg-brand-50 text-brand-600 dark:bg-brand-950/60 dark:text-brand-400"
          }`}
        >
          <UploadCloud className="w-5 h-5" />
        </span>
        <p className="text-sm font-medium text-[#171715] dark:text-[#F2F4F7]">
          Drag & drop banyak CV (PDF, DOCX, JPG/PNG) atau file ZIP di sini
        </p>
        <p className="text-xs text-[#6E6D66] dark:text-[#7C8594] mt-1">
          Maks. 10 MB/file atau 100 MB/ZIP. Duplikat otomatis dilewati berdasarkan SHA-256.
        </p>
      </div>

      {(error || batch) && (
        <div className="border-t border-[#E5E4DE] dark:border-[#252C3A] bg-[#F6F5F1]/70 dark:bg-[#1B202B]/70 px-5 py-3.5 space-y-2">
          {error && <p className="text-xs font-medium text-red-700 dark:text-red-400">{error}</p>}

          {batch && (
            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#57564F] dark:text-[#9AA3B2]">
                <span className="tabular-nums">
                  <span className="font-mono font-medium text-[#171715] dark:text-[#F2F4F7]">
                    Batch #{batch.id}
                  </span>
                  : {batch.status} ({batch.processed_files}/{batch.total_files} file)
                </span>
                <span className="font-mono tabular-nums text-[#6E6D66] dark:text-[#7C8594]">
                  {pct}% | Gagal: {batch.failed_files} | Duplikat: {batch.skipped_duplicates}
                </span>
              </div>
              <div className="w-full h-1.5 bg-[#E5E4DE] dark:bg-[#252C3A] rounded-full overflow-hidden">
                <div
                  className="h-full bg-brand-600 dark:bg-brand-400 transition-all duration-300"
                  style={{ width: `${pct}%` }}
                />
              </div>
              {uploading && (
                <p className="text-xs text-brand-700 dark:text-brand-400">
                  Sedang memproses CV di background...
                </p>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
