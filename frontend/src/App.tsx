import React from "react";
import { BrowserRouter, Navigate, Outlet, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { CompliancePage } from "./pages/CompliancePage";
import { EmployeesPage } from "./pages/EmployeesPage";
import { LeavesPage } from "./pages/LeavesPage";
import { AuthProvider, useAuth } from "./hooks/useAuth";
import { ThemeProvider } from "./hooks/useTheme";
import { InterviewWorkspacePage } from "./pages/InterviewWorkspacePage";
import { JobsDashboardPage } from "./pages/JobsDashboardPage";
import { LettersPage } from "./pages/LettersPage";
import { LoginPage } from "./pages/LoginPage";
import { OnboardingPage } from "./pages/OnboardingPage";
import { PeopleAnalyticsPage } from "./pages/PeopleAnalyticsPage";
import { PolicyCopilotPage } from "./pages/PolicyCopilotPage";
import { PublicBookingPage } from "./pages/PublicBookingPage";
import { PublicOnboardingPage } from "./pages/PublicOnboardingPage";
import { RubricBuilderPage } from "./pages/RubricBuilderPage";
import { SchedulingWorkspacePage } from "./pages/SchedulingWorkspacePage";
import { ScreeningWorkspacePage } from "./pages/ScreeningWorkspacePage";
import { SettingsPage } from "./pages/SettingsPage";

function ProtectedLayout() {
  const { user, loading } = useAuth();
  if (loading) {
    return <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">Memuat...</div>;
  }
  if (!user) {
    return <LoginPage />;
  }
  return (
    <Layout>
      <Outlet />
    </Layout>
  );
}

function SettingsRoute() {
  const { user } = useAuth();
  if (user?.role !== "hr_admin") {
    return <Navigate to="/" replace />;
  }
  return <SettingsPage />;
}

function ComplianceRoute() {
  const { user } = useAuth();
  if (user?.role !== "hr_admin") {
    return <Navigate to="/" replace />;
  }
  return <CompliancePage />;
}

function LettersRoute() {
  const { user } = useAuth();
  if (user?.role !== "hr_admin") {
    return <Navigate to="/" replace />;
  }
  return <LettersPage />;
}

function OnboardingRoute() {
  const { user } = useAuth();
  if (user?.role !== "hr_admin") {
    return <Navigate to="/" replace />;
  }
  return <OnboardingPage />;
}

export function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            {/* Rute publik: kandidat dapat membuka tautan booking tanpa login. */}
            <Route path="/booking/:token" element={<PublicBookingPage />} />
            <Route path="/onboarding-portal/:token" element={<PublicOnboardingPage />} />
            <Route element={<ProtectedLayout />}>
              <Route path="/" element={<JobsDashboardPage />} />
              <Route path="/jobs/:id/rubric" element={<RubricBuilderPage />} />
              <Route path="/jobs/:id/screening" element={<ScreeningWorkspacePage />} />
              <Route path="/jobs/:id/scheduling" element={<SchedulingWorkspacePage />} />
              <Route path="/jobs/:id/interviews" element={<InterviewWorkspacePage />} />
              <Route path="/policies" element={<PolicyCopilotPage />} />
              <Route path="/analytics" element={<PeopleAnalyticsPage />} />
              <Route path="/employees" element={<EmployeesPage />} />
              <Route path="/leaves" element={<LeavesPage />} />
              <Route path="/letters" element={<LettersRoute />} />
              <Route path="/onboarding" element={<OnboardingRoute />} />
              <Route path="/settings" element={<SettingsRoute />} />
              <Route path="/compliance" element={<ComplianceRoute />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}

export default App;
