import { handleDemoApi, handleDemoDownload } from "./demoMock";

const TOKEN_KEY = "hr_copilot_token";
const IS_DEMO_MODE = import.meta.env.VITE_DEMO_MODE === "true";
let demoFallbackActive = false;

export function isDemoFallbackActive(): boolean {
  return demoFallbackActive;
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(init.headers);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(init.body instanceof FormData) && !(init.body instanceof URLSearchParams) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let resp: Response;
  try {
    resp = await fetch(`/api${path}`, { ...init, headers });
  } catch (err) {
    if (IS_DEMO_MODE) {
      demoFallbackActive = true;
      return handleDemoApi<T>(path, init, token);
    }
    throw err;
  }

  const contentType = resp.headers.get("content-type") || "";
  if (IS_DEMO_MODE && (contentType.includes("text/html") || (!resp.ok && [404, 405, 502, 503].includes(resp.status) && !contentType.includes("application/json")))) {
    demoFallbackActive = true;
    return handleDemoApi<T>(path, init, token);
  }

  if (!resp.ok) {
    let msg = `HTTP ${resp.status}`;
    try {
      const err = await resp.json();
      if (typeof err.detail === "string") {
        msg = err.detail;
      } else if (Array.isArray(err.detail)) {
        msg = err.detail.map((d: { msg?: string }) => d.msg || JSON.stringify(d)).join("; ");
      } else if (err.detail) {
        msg = JSON.stringify(err.detail);
      }
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  if (resp.status === 204) {
    return undefined as T;
  }
  return resp.json() as Promise<T>;
}

export async function loginRequest(email: string, password: string): Promise<{ access_token: string }> {
  const body = new URLSearchParams();
  body.set("username", email);
  body.set("password", password);
  return apiFetch<{ access_token: string }>("/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body,
  });
}

export async function downloadBlob(path: string, filename: string): Promise<void> {
  const token = getToken();
  const headers = new Headers();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  let resp: Response;
  try {
    resp = await fetch(`/api${path}`, { headers });
  } catch (err) {
    if (IS_DEMO_MODE) {
      demoFallbackActive = true;
      handleDemoDownload(path, filename);
      return;
    }
    throw err;
  }
  const contentType = resp.headers.get("content-type") || "";
  if (IS_DEMO_MODE && (contentType.includes("text/html") || !resp.ok)) {
    demoFallbackActive = true;
    handleDemoDownload(path, filename);
    return;
  }
  if (!resp.ok) {
    throw new Error(`Gagal mengunduh file (HTTP ${resp.status})`);
  }
  const blob = await resp.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
