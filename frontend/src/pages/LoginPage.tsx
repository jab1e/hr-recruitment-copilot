import React, { useState } from "react";
import { ShieldCheck } from "lucide-react";
import { useAuth } from "../hooks/useAuth";

export function LoginPage() {
  const { login } = useAuth();
  const isDev = import.meta.env.DEV;
  const showDemo = isDev || import.meta.env.VITE_DEMO_MODE === "true";
  const [email, setEmail] = useState(isDev ? "hr@kantor.local" : "");
  const [password, setPassword] = useState(isDev ? "hradmin123" : "");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await login(email, password);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal masuk");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-100 dark:bg-slate-950 px-4">
      <div className="w-full max-w-md bg-white dark:bg-slate-900 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-800 p-8 space-y-6">
        <div className="flex items-center gap-2.5">
          <ShieldCheck className="w-7 h-7 text-indigo-600 dark:text-indigo-400" />
          <div>
            <h1 className="text-xl font-bold text-slate-900 dark:text-slate-100">HR Recruitment Copilot</h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">Dashboard Internal Tim HR & Hiring Manager</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">Email</label>
            <input
              type="email"
              required
              autoComplete="email"
              placeholder="nama@kantor.co.id"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 placeholder:text-slate-400 dark:placeholder:text-slate-500 px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">Kata Sandi</label>
            <input
              type="password"
              required
              autoComplete="current-password"
              placeholder="Masukkan kata sandi"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 placeholder:text-slate-400 dark:placeholder:text-slate-500 px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
            />
          </div>
          {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}
          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 dark:focus-visible:ring-offset-slate-900 disabled:opacity-60"
          >
            {loading ? "Memproses..." : "Masuk"}
          </button>
        </form>

        {showDemo && (
          <div className="bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-lg p-3 text-xs text-slate-600 dark:text-slate-300 space-y-2">
            <p className="font-semibold text-slate-700 dark:text-slate-200">Akun Demo:</p>
            <p>HR Admin: <code>hr@kantor.local</code> / <code>hradmin123</code></p>
            <p>Hiring Manager: <code>hm@kantor.local</code> / <code>hm123456</code></p>
            <div className="flex gap-2 pt-1">
              <button
                type="button"
                onClick={() => {
                  setEmail("hr@kantor.local");
                  setPassword("hradmin123");
                }}
                className="flex-1 py-1 px-2 rounded border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900 hover:bg-slate-100 dark:hover:bg-slate-700 font-medium"
              >
                Isi HR Admin
              </button>
              <button
                type="button"
                onClick={() => {
                  setEmail("hm@kantor.local");
                  setPassword("hm123456");
                }}
                className="flex-1 py-1 px-2 rounded border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900 hover:bg-slate-100 dark:hover:bg-slate-700 font-medium"
              >
                Isi Hiring Manager
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
