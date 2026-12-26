
import { useEffect } from "react";

import {
  BrowserRouter,
  Navigate,
  Route,
  Routes,
  useNavigate,
} from "react-router-dom";

import OrganizationLayout from "./components/organizations/OrganizationLayout";

import OrganizationOverviewPage from "./pages/organizations/OrganizationOverviewPage";
import OrganizationChatPage from "./pages/organizations/OrganizationChatPage";
import OrganizationDocumentsPage from "./pages/organizations/OrganizationDocumentsPage";
import OrganizationMembersPage from "./pages/organizations/OrganizationMembersPage";
import OrganizationPermissionsPage from "./pages/organizations/OrganizationPermissionsPage";
import OrganizationActivityPage from "./pages/organizations/OrganizationActivityPage";
import OrganizationSettingsPage from "./pages/organizations/OrganizationSettingsPage";

import { useAuth } from "./context/AuthContext";
import { useToast } from "./context/ToastContext";

import LoginPage from "./pages/auth/LoginPage";
import RegisterPage from "./pages/auth/RegisterPage";
import VerifyEmailPage from "./pages/auth/VerifyEmailPage";
import ForgotPasswordPage from "./pages/auth/ForgotPasswordPage";
import ResetPasswordPage from "./pages/auth/ResetPasswordPage";

import DashboardPage from "./pages/dashboard/DashboardPage";
import DocumentsPage from "./pages/documents/DocumentsPage";
import OrganizationsPage from "./pages/organizations/OrganizationsPage";
import PersonalChatPage from "./pages/chat/PersonalChatPage";

import ProtectedRoute from "./components/common/ProtectedRoute";
import AppLayout from "./components/layout/AppLayout";

// Temporary page for sections still under development.
function ComingSoonPage({ title }: { title: string }) {
  return (
    <section className="flex min-h-[60vh] flex-col items-center justify-center text-center">
      <div className="mb-5 flex h-16 w-16 items-center justify-center rounded-2xl border border-blue-400/20 bg-blue-500/10 text-3xl text-blue-300">
        ✧
      </div>

      <h1 className="text-2xl font-bold text-white">{title}</h1>

      <p className="mt-3 max-w-md text-sm leading-relaxed text-slate-400">
        This section is being prepared. It will be available as we continue
        building your Northstar workspace.
      </p>
    </section>
  );
}

// Handles expired or invalid authenticated sessions.
function SessionExpiryHandler() {
  const { isAuthenticated, expireSession } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  useEffect(() => {
    const handleSessionExpired = () => {
      if (!isAuthenticated) return;

      expireSession();

      showToast(
        "warning",
        "Session expired",
        "Your session is no longer valid. Please log in again."
      );

      navigate("/login", { replace: true });
    };

    window.addEventListener(
      "northstar:session-expired",
      handleSessionExpired
    );

    return () => {
      window.removeEventListener(
        "northstar:session-expired",
        handleSessionExpired
      );
    };
  }, [isAuthenticated, expireSession, showToast, navigate]);

  return null;
}

function App() {
  return (
    <BrowserRouter>
      <SessionExpiryHandler />

      <Routes>
        {/* Public authentication routes */}
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/verify-email" element={<VerifyEmailPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />

        {/* Protected application routes */}
        <Route element={<ProtectedRoute />}>
          <Route element={<AppLayout />}>
            <Route path="/dashboard" element={<DashboardPage />} />

            <Route path="/documents" element={<DocumentsPage />} />

            <Route
              path="/organizations"
              element={<OrganizationsPage />}
            />

            {/* Personal AI Chat */}
            <Route
              path="/chat"
              element={<PersonalChatPage />}
            />

            {/* Organization workspace */}
            <Route
              path="/organizations/:organizationId"
              element={<OrganizationLayout />}
            >
              <Route index element={<Navigate to="overview" replace />} />

              <Route
                path="overview"
                element={<OrganizationOverviewPage />}
              />

              <Route
                path="chat"
                element={<OrganizationChatPage />}
              />

              <Route
                path="documents"
                element={<OrganizationDocumentsPage />}
              />

              <Route
                path="members"
                element={<OrganizationMembersPage />}
              />

              <Route
                path="permissions"
                element={<OrganizationPermissionsPage />}
              />

              <Route
                path="activity"
                element={<OrganizationActivityPage />}
              />

              <Route
                path="settings"
                element={<OrganizationSettingsPage />}
              />
            </Route>

            {/* Settings */}
            <Route
              path="/settings"
              element={<ComingSoonPage title="Settings" />}
            />
          </Route>
        </Route>

        {/* Default route */}
        <Route
          path="/"
          element={<Navigate to="/dashboard" replace />}
        />

        {/* Unknown routes */}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
