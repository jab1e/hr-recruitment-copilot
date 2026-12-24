import React, { useEffect, useRef, useState } from "react";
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

interface NavItem {
  to: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  adminOnly?: boolean;
  matchPrefix?: string;
}

interface NavGroup {
  label: string;
  items: NavItem[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    label: "Rekrutmen",
    items: [
      { to: "/", label: "Lowongan", icon: Briefcase, matchPrefix: "/jobs/" },
      { to: "/policies", label: "Policy Copilot", icon: BookOpen },
      { to: "/analytics", label: "People Analytics", icon: BarChart3 },
    ],
  },
  {
    label: "Operasional SDM",
    items: [
      { to: "/employees", label: "Karyawan", icon: Users },
      { to: "/leaves", label: "Cuti", icon: CalendarDays },
      { to: "/letters", label: "Surat HR", icon: FileText, adminOnly: true },
      { to: "/onboarding", label: "Onboarding", icon: UserCheck, adminOnly: true },
    ],
  },
  {
    label: "Tata Kelola",
    items: [
      { to: "/compliance", label: "Kepatuhan", icon: ShieldAlert, adminOnly: true },
      { to: "/settings", label: "Pengaturan", icon: Settings, adminOnly: true },
    ],
  },
];

function resolvePageHeading(pathname: string): { group: string; title: string } {
  if (pathname.startsWith("/jobs/")) {
    return { group: "Rekrutmen", title: "Workspace Lowongan" };
  }
  for (const group of NAV_GROUPS) {
    for (const item of group.items) {
      if (item.to === pathname) {
        return { group: group.label, title: item.label };
      }
    }
  }
  return { group: "Workspace", title: "HR Recruitment Copilot" };
}

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const location = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const mobileMenuButtonRef = useRef<HTMLButtonElement | null>(null);

  const isHrAdmin = user?.role === "hr_admin";
  const roleLabel = isHrAdmin ? "HR Admin" : "Hiring Manager";
  const pageHeading = resolvePageHeading(location.pathname);

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!mobileOpen) return;
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setMobileOpen(false);
        mobileMenuButtonRef.current?.focus();
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [mobileOpen]);

  const visibleGroups = NAV_GROUPS.map((group) => ({
    ...group,
    items: group.items.filter((item) => !item.adminOnly || isHrAdmin),
  })).filter((group) => group.items.length > 0);

  const isActive = (item: NavItem) => {
    if (item.to === "/") {
      return location.pathname === "/" || Boolean(item.matchPrefix && location.pathname.startsWith(item.matchPrefix));
    }
    return location.pathname === item.to;
  };

  const renderGroupedNav = () => (
    <div className="space-y-5">
      {visibleGroups.map((group) => (
        <div key={group.label}>
          <p className="px-3 mb-1.5 text-[11px] font-semibold uppercase tracking-[0.06em] text-[#6E6D66] dark:text-[#7C8594]">
            {group.label}
          </p>
          <div className="space-y-0.5">
            {group.items.map((item) => {
              const Icon = item.icon;
              const active = isActive(item);
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  aria-current={active ? "page" : undefined}
                  className={`relative flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 ${
                    active
                      ? "bg-brand-50 text-brand-700 font-semibold dark:bg-brand-950/60 dark:text-brand-400 before:content-[''] before:absolute before:left-0 before:top-1.5 before:bottom-1.5 before:w-[3px] before:rounded-r before:bg-brand-600 dark:before:bg-brand-400"
                      : "text-[#57564F] hover:bg-[#F1F0EB] hover:text-[#171715] dark:text-[#9AA3B2] dark:hover:bg-[#1B202B] dark:hover:text-[#F2F4F7]"
                  }`}
                >
                  <Icon
                    className={`w-4 h-4 shrink-0 ${
                      active ? "text-brand-600 dark:text-brand-400" : "text-[#6E6D66] dark:text-[#7C8594]"
                    }`}
                  />
                  <span className="truncate">{item.label}</span>
                </Link>
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[#F6F5F1] text-[#171715] dark:bg-[#0D1014] dark:text-[#F2F4F7]">
      <aside className="w-60 hidden lg:flex lg:flex-col shrink-0 h-screen sticky top-0 bg-white dark:bg-[#151921] border-r border-[#E5E4DE] dark:border-[#252C3A]">
        <div className="h-14 px-4 flex items-center border-b border-[#E5E4DE] dark:border-[#252C3A]">
          <Link
            to="/"
            className="flex items-center gap-2.5 min-w-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 rounded-md"
          >
            <span className="w-7 h-7 rounded-lg bg-brand-50 dark:bg-brand-950/70 border border-brand-200/80 dark:border-brand-800/60 flex items-center justify-center shrink-0">
              <ShieldCheck className="w-4 h-4 text-brand-600 dark:text-brand-400" />
            </span>
            <span className="font-semibold text-sm tracking-tight text-[#171715] dark:text-[#F2F4F7] truncate">
              HR Recruitment Copilot
            </span>
          </Link>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4" aria-label="Menu Navigasi Utama">
          {renderGroupedNav()}
        </nav>

        <div className="px-4 py-3 border-t border-[#E5E4DE] dark:border-[#252C3A] text-xs">
          <p className="font-medium text-[#171715] dark:text-[#F2F4F7] truncate">{user?.name}</p>
          <p className="text-[#6E6D66] dark:text-[#7C8594] mt-0.5">{roleLabel}</p>
        </div>
      </aside>

      <div className="flex-1 min-w-0 flex flex-col">
        <header className="h-14 sticky top-0 z-30 bg-white dark:bg-[#151921] border-b border-[#E5E4DE] dark:border-[#252C3A]">
          <div className="h-full max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex items-center justify-between gap-4">
            <div className="flex items-center gap-3 min-w-0">
              <button
                ref={mobileMenuButtonRef}
                type="button"
                onClick={() => setMobileOpen((open) => !open)}
                className="lg:hidden inline-flex items-center justify-center p-1.5 rounded-lg text-[#57564F] dark:text-[#9AA3B2] hover:bg-[#F1F0EB] dark:hover:bg-[#1B202B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
                aria-label="Buka Menu Navigasi"
                aria-expanded={mobileOpen}
              >
                {mobileOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
              </button>

              <Link
                to="/"
                className="lg:hidden flex items-center gap-2 font-semibold text-sm text-[#171715] dark:text-[#F2F4F7] whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 rounded-md"
              >
                <ShieldCheck className="w-4 h-4 text-brand-600 dark:text-brand-400" />
                <span>HR Recruitment Copilot</span>
              </Link>

              <div className="hidden lg:flex items-center gap-2 text-xs text-[#6E6D66] dark:text-[#7C8594] min-w-0">
                <span>{pageHeading.group}</span>
                <span>/</span>
                <span className="font-medium text-[#171715] dark:text-[#F2F4F7] truncate">
                  {pageHeading.title}
                </span>
              </div>
            </div>

            <div className="flex items-center gap-2.5 text-sm">
              <span className="hidden sm:inline-flex items-center gap-2 text-[#57564F] dark:text-[#9AA3B2]">
                <span className="truncate max-w-[180px]">{user?.name}</span>
                <span className="text-xs px-2 py-0.5 rounded-full bg-[#F1F0EB] dark:bg-[#1B202B] text-[#57564F] dark:text-[#9AA3B2] border border-[#E5E4DE] dark:border-[#252C3A] font-medium whitespace-nowrap">
                  {roleLabel}
                </span>
              </span>
              <button
                type="button"
                onClick={toggleTheme}
                className="inline-flex items-center justify-center p-2 rounded-lg text-[#57564F] dark:text-[#9AA3B2] hover:bg-[#F1F0EB] dark:hover:bg-[#1B202B] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
                aria-label="Ganti Tema"
                title={theme === "dark" ? "Mode Terang" : "Mode Gelap"}
              >
                {theme === "dark" ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4" />}
              </button>
              <button
                type="button"
                onClick={logout}
                className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[#57564F] dark:text-[#9AA3B2] hover:bg-[#F1F0EB] dark:hover:bg-[#1B202B] hover:text-[#171715] dark:hover:text-[#F2F4F7] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
                title="Keluar"
                aria-label="Keluar"
              >
                <LogOut className="w-4 h-4" />
                <span className="hidden sm:inline text-xs font-medium">Keluar</span>
              </button>
            </div>
          </div>

          {mobileOpen && (
            <div
              className="lg:hidden fixed inset-0 top-14 z-40 bg-stone-950/40"
              onClick={(event) => {
                if (event.target === event.currentTarget) {
                  setMobileOpen(false);
                }
              }}
            >
              <nav
                className="border-b border-[#E5E4DE] dark:border-[#252C3A] bg-white dark:bg-[#151921] px-4 py-4 max-h-[calc(100vh-3.5rem)] overflow-y-auto shadow-card-hover"
                aria-label="Menu Navigasi Mobile"
              >
                {renderGroupedNav()}
              </nav>
            </div>
          )}
        </header>

        {isDemoFallbackActive() && (
          <div className="bg-brand-50 dark:bg-brand-950/50 border-b border-brand-200 dark:border-brand-800/60 px-4 py-2 text-xs text-brand-800 dark:text-brand-300 text-center">
            Mode Demo Portofolio aktif (data simulasi interaktif tanpa backend): coba navigasi, filter, Blind Mode, dan Dark Mode.
          </div>
        )}

        <main
          key={location.pathname}
          className="page-enter flex-1 w-full max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6"
        >
          {children}
        </main>
      </div>
    </div>
  );
}
