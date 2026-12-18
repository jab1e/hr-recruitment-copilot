import React, { useRef, useState, useEffect } from "react";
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
  const [sseUrl, setSseUrl] = useState<string | null>(null);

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
          // ignore
        }
        throw new Error(msg);
      }
      const createdData = await created.json();
      setBatch(createdData);

      // SSE streaming for progress
      if (createdData.status !== "completed" && createdData.status !== "completed_with_errors") {
        setSseUrl(`/api/batches/${createdData.id}/events`);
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
    let decoder = new TextDecoder();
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
        // Fallback: single status fetch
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
        // Stream ended or error - fallback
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
    <div className="bg-white border border-slate-200 rounded-xl p-4">
      <div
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
        className={`border-2 border-dashed rounded-lg p-6 text-center cursor-pointer transition ${
          dragging ? "border-indigo-500 bg-indigo-50" : "border-slate-300 hover:border-indigo-400"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".pdf,.docx,.jpg,.jpeg,.png,.txt,.zip"
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
        />
        <UploadCloud className="w-8 h-8 mx-auto text-indigo-600 mb-2" />
        <p className="text-sm font-medium text-slate-800">
          Drag & drop banyak CV (PDF, DOCX, JPG/PNG) atau file ZIP di sini
        </p>
        <p className="text-xs text-slate-500 mt-1">
          Maks. 10 MB/file atau 100 MB/ZIP. Duplikat otomatis dilewati berdasarkan SHA-256.
        </p>
      </div>

      {error && <p className="mt-3 text-sm text-red-600">{error}</p>}

      {batch && (
        <div className="mt-4 space-y-1.5">
          <div className="flex justify-between text-xs text-slate-600">
            <span>
              Batch #{batch.id} — {batch.status} ({batch.processed_files}/{batch.total_files} file)
            </span>
            <span>
              Gagal: {batch.failed_files} | Duplikat dilewati: {batch.skipped_duplicates}
            </span>
          </div>
          <div className="w-full h-2 bg-slate-100 rounded-full overflow-hidden">
            <div className="h-full bg-indigo-600 transition-all" style={{ width: `${pct}%` }} />
          </div>
          {uploading && <p className="text-xs text-indigo-600">Sedang memproses CV di background...</p>}
        </div>
      )}
    </div>
  );
}
