import React from "react";
import { Link, useLocation } from "react-router-dom";
import { BarChart3, BookOpen, Briefcase, CalendarDays, FileText, LogOut, Moon, Settings, ShieldAlert, ShieldCheck, Sun, UserCheck, Users } from "lucide-react";
import { useAuth } from "../hooks/useAuth";
import { useTheme } from "../hooks/useTheme";

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const location = useLocation();

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <header className="bg-white border-b border-slate-200 sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-14 flex items-center justify-between">
          <div className="flex items-center gap-6">
            <Link to="/" className="flex items-center gap-2 font-semibold text-slate-900">
              <ShieldCheck className="w-5 h-5 text-indigo-600" />
              <span>HR Recruitment Copilot</span>
            </Link>
            <nav className="flex items-center gap-2 text-sm">
              <Link
                to="/"
                className={`px-3 py-1.5 rounded-md flex items-center gap-1.5 ${
                  location.pathname === "/" ? "bg-indigo-50 text-indigo-700 font-medium" : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                <Briefcase className="w-4 h-4" />
                Lowongan
              </Link>
              <Link
                to="/policies"
                className={`px-3 py-1.5 rounded-md flex items-center gap-1.5 ${
                  location.pathname === "/policies"
                    ? "bg-indigo-50 text-indigo-700 font-medium"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                <BookOpen className="w-4 h-4" />
                Policy Copilot
              </Link>
              <Link
                to="/analytics"
                className={`px-3 py-1.5 rounded-md flex items-center gap-1.5 ${
                  location.pathname === "/analytics"
                    ? "bg-indigo-50 text-indigo-700 font-medium"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                <BarChart3 className="w-4 h-4" />
                People Analytics
              </Link>
              <Link
                to="/employees"
                className={`px-3 py-1.5 rounded-md flex items-center gap-1.5 ${
                  location.pathname === "/employees"
                    ? "bg-indigo-50 text-indigo-700 font-medium"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                <Users className="w-4 h-4" />
                Karyawan
              </Link>
              <Link
                to="/leaves"
                className={`px-3 py-1.5 rounded-md flex items-center gap-1.5 ${
                  location.pathname === "/leaves"
                    ? "bg-indigo-50 text-indigo-700 font-medium"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                <CalendarDays className="w-4 h-4" />
                Cuti
              </Link>
              {user?.role === "hr_admin" && (
                <>
                  <Link
                    to="/letters"
                    className={`px-3 py-1.5 rounded-md flex items-center gap-1.5 ${
                      location.pathname === "/letters"
                        ? "bg-indigo-50 text-indigo-700 font-medium"
                        : "text-slate-600 hover:bg-slate-100"
                    }`}
                  >
                    <FileText className="w-4 h-4" />
                    Surat HR
                  </Link>
                  <Link
                    to="/onboarding"
                    className={`px-3 py-1.5 rounded-md flex items-center gap-1.5 ${
                      location.pathname === "/onboarding"
                        ? "bg-indigo-50 text-indigo-700 font-medium"
                        : "text-slate-600 hover:bg-slate-100"
                    }`}
                  >
                    <UserCheck className="w-4 h-4" />
                    Onboarding
                  </Link>
                  <Link
                    to="/compliance"
                    className={`px-3 py-1.5 rounded-md flex items-center gap-1.5 ${
                      location.pathname === "/compliance"
                        ? "bg-indigo-50 text-indigo-700 font-medium"
                        : "text-slate-600 hover:bg-slate-100"
                    }`}
                  >
                    <ShieldAlert className="w-4 h-4" />
                    Kepatuhan
                  </Link>
                  <Link
                    to="/settings"
                    className={`px-3 py-1.5 rounded-md flex items-center gap-1.5 ${
                      location.pathname === "/settings"
                        ? "bg-indigo-50 text-indigo-700 font-medium"
                        : "text-slate-600 hover:bg-slate-100"
                    }`}
                  >
                    <Settings className="w-4 h-4" />
                    Pengaturan
                  </Link>
                </>
              )}
            </nav>
          </div>
          <div className="flex items-center gap-3 text-sm">
            <span className="text-slate-600">
              {user?.name}{" "}
              <span className="text-xs px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 font-medium">
                {user?.role === "hr_admin" ? "HR Admin" : "Hiring Manager"}
              </span>
            </span>
            <button
              onClick={toggleTheme}
              className="inline-flex items-center justify-center p-1.5 rounded-md text-slate-600 hover:bg-slate-100"
              aria-label="Ganti Tema"
              title={theme === "dark" ? "Mode Terang" : "Mode Gelap"}
            >
              {theme === "dark" ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4" />}
            </button>
            <button
              onClick={logout}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md text-slate-600 hover:bg-slate-100"
              title="Keluar"
            >
              <LogOut className="w-4 h-4" />
              Keluar
            </button>
          </div>
        </div>
      </header>
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6">{children}</main>
    </div>
  );
}
