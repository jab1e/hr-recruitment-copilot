import React, { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import {
  BarChart3,
  BookOpen,
  Briefcase,
  CalendarDays,
  FileText,
  LogOut,
  Menu,
  Moon,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Sun,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import { isDemoFallbackActive } from "../api/client";
import { useAuth } from "../hooks/useAuth";
import { useTheme } from "../hooks/useTheme";

const linkBase =
  "px-3 py-1.5 rounded-md flex items-center gap-1.5 whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500";

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const location = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  const navClass = (to: string) =>
    `${linkBase} ${
      location.pathname === to ? "bg-indigo-50 text-indigo-700 font-medium" : "text-slate-600 hover:bg-slate-100"
    }`;

  const navLinks = (
    <>
      <Link to="/" className={navClass("/")}>
        <Briefcase className="w-4 h-4" />
        Lowongan
      </Link>
      <Link to="/policies" className={navClass("/policies")}>
        <BookOpen className="w-4 h-4" />
        Policy Copilot
      </Link>
      <Link to="/analytics" className={navClass("/analytics")}>
        <BarChart3 className="w-4 h-4" />
        People Analytics
      </Link>
      <Link to="/employees" className={navClass("/employees")}>
        <Users className="w-4 h-4" />
        Karyawan
      </Link>
      <Link to="/leaves" className={navClass("/leaves")}>
        <CalendarDays className="w-4 h-4" />
        Cuti
      </Link>
      {user?.role === "hr_admin" && (
        <>
          <Link to="/letters" className={navClass("/letters")}>
            <FileText className="w-4 h-4" />
            Surat HR
          </Link>
          <Link to="/onboarding" className={navClass("/onboarding")}>
            <UserCheck className="w-4 h-4" />
            Onboarding
          </Link>
          <Link to="/compliance" className={navClass("/compliance")}>
            <ShieldAlert className="w-4 h-4" />
            Kepatuhan
          </Link>
          <Link to="/settings" className={navClass("/settings")}>
            <Settings className="w-4 h-4" />
            Pengaturan
          </Link>
        </>
      )}
    </>
  );

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <header className="bg-white border-b border-slate-200 sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-14 flex items-center justify-between">
          <div className="flex items-center gap-6 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen((open) => !open)}
              className="lg:hidden inline-flex items-center justify-center p-1.5 rounded-md text-slate-600 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
              aria-label="Buka Menu Navigasi"
              aria-expanded={mobileOpen}
            >
              {mobileOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
            <Link to="/" className="flex items-center gap-2 font-semibold text-slate-900 whitespace-nowrap">
              <ShieldCheck className="w-5 h-5 text-indigo-600" />
              <span>HR Recruitment Copilot</span>
            </Link>
            <nav className="hidden lg:flex items-center gap-1 overflow-x-auto text-sm">{navLinks}</nav>
          </div>
          <div className="flex items-center gap-3 text-sm">
            <span className="hidden sm:inline text-slate-600">
              {user?.name}{" "}
              <span className="text-xs px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 font-medium">
                {user?.role === "hr_admin" ? "HR Admin" : "Hiring Manager"}
              </span>
            </span>
            <button
              onClick={toggleTheme}
              className="inline-flex items-center justify-center p-1.5 rounded-md text-slate-600 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
              aria-label="Ganti Tema"
              title={theme === "dark" ? "Mode Terang" : "Mode Gelap"}
            >
              {theme === "dark" ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4" />}
            </button>
            <button
              onClick={logout}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md text-slate-600 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
              title="Keluar"
              aria-label="Keluar"
            >
              <LogOut className="w-4 h-4" />
              <span className="hidden sm:inline">Keluar</span>
            </button>
          </div>
        </div>
        {mobileOpen && (
          <nav
            className="lg:hidden border-t border-slate-200 bg-white px-4 py-2 flex flex-col gap-1 text-sm max-h-[calc(100vh-3.5rem)] overflow-y-auto"
            aria-label="Menu Navigasi Mobile"
          >
            {navLinks}
          </nav>
        )}
      </header>
      {isDemoFallbackActive() && (
        <div className="bg-indigo-50 dark:bg-indigo-950/60 border-b border-indigo-200 dark:border-indigo-800 px-4 py-2 text-xs text-indigo-800 dark:text-indigo-200 text-center">
          Mode Demo Portofolio aktif (data simulasi interaktif tanpa backend) - coba navigasi, filter, Blind Mode, dan Dark Mode.
        </div>
      )}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6">{children}</main>
    </div>
  );
}
