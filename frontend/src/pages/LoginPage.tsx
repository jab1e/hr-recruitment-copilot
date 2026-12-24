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
    <div className="min-h-screen flex items-center justify-center bg-[#F6F5F1] dark:bg-[#0D1014] px-4 py-10">
      <div className="page-enter surface-card w-full max-w-md p-8 space-y-6">
        <div className="flex items-center gap-3">
          <span className="w-10 h-10 rounded-lg bg-brand-50 dark:bg-brand-950/70 border border-brand-200/80 dark:border-brand-800/60 flex items-center justify-center shrink-0">
            <ShieldCheck className="w-5 h-5 text-brand-600 dark:text-brand-400" />
          </span>
          <div>
            <h1 className="text-lg font-bold tracking-tight text-[#171715] dark:text-[#F2F4F7]">
              HR Recruitment Copilot
            </h1>
            <p className="text-xs text-[#6E6D66] dark:text-[#7C8594]">
              Dashboard Internal Tim HR & Hiring Manager
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label
              htmlFor="login-email"
              className="block text-sm font-medium text-[#171715] dark:text-[#F2F4F7] mb-1.5"
            >
              Email
            </label>
            <input
              id="login-email"
              type="email"
              required
              autoComplete="email"
              placeholder="nama@kantor.co.id"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-lg border border-[#D6D4CC] dark:border-[#343D4F] bg-white dark:bg-[#0D1014] text-[#171715] dark:text-[#F2F4F7] placeholder:text-[#6E6D66] dark:placeholder:text-[#7C8594] px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
            />
          </div>
          <div>
            <label
              htmlFor="login-password"
              className="block text-sm font-medium text-[#171715] dark:text-[#F2F4F7] mb-1.5"
            >
              Kata Sandi
            </label>
            <input
              id="login-password"
              type="password"
              required
              autoComplete="current-password"
              placeholder="Masukkan kata sandi"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-lg border border-[#D6D4CC] dark:border-[#343D4F] bg-white dark:bg-[#0D1014] text-[#171715] dark:text-[#F2F4F7] placeholder:text-[#6E6D66] dark:placeholder:text-[#7C8594] px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
            />
          </div>
          {error && <p className="text-sm text-red-700 dark:text-red-400">{error}</p>}
          <button type="submit" disabled={loading} className="btn-primary w-full py-2.5">
            {loading ? "Memproses..." : "Masuk"}
          </button>
        </form>

        {showDemo && (
          <div className="border-t border-[#E5E4DE] dark:border-[#252C3A] pt-5 text-xs text-[#57564F] dark:text-[#9AA3B2] space-y-2.5">
            <p className="font-semibold text-[#171715] dark:text-[#F2F4F7]">Akun Demo</p>
            <div className="space-y-1">
              <p>
                HR Admin: <code className="font-mono text-[#171715] dark:text-[#F2F4F7]">hr@kantor.local</code> /{" "}
                <code className="font-mono text-[#171715] dark:text-[#F2F4F7]">hradmin123</code>
              </p>
              <p>
                Hiring Manager: <code className="font-mono text-[#171715] dark:text-[#F2F4F7]">hm@kantor.local</code> /{" "}
                <code className="font-mono text-[#171715] dark:text-[#F2F4F7]">hm123456</code>
              </p>
            </div>
            <div className="flex gap-2 pt-1">
              <button
                type="button"
                onClick={() => {
                  setEmail("hr@kantor.local");
                  setPassword("hradmin123");
                }}
                className="btn-secondary flex-1 py-1.5 px-2.5 text-xs"
              >
                Isi HR Admin
              </button>
              <button
                type="button"
                onClick={() => {
                  setEmail("hm@kantor.local");
                  setPassword("hm123456");
                }}
                className="btn-secondary flex-1 py-1.5 px-2.5 text-xs"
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
