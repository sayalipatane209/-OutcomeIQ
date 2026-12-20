import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider, useAuth } from "@/contexts/AuthContext";
import { ThemeProvider } from "@/contexts/ThemeContext";
import { ToastProvider } from "@/contexts/ToastContext";
import { AppLayout } from "@/layouts/AppLayout";
import { ForgotPasswordPage, LoginPage, ResetPasswordPage } from "@/pages/AuthPages";
import { DashboardPage } from "@/pages/DashboardPage";
import { StudentsPage } from "@/pages/StudentsPage";
import { CoursesPage } from "@/pages/CoursesPage";
import { OutcomesPage } from "@/pages/OutcomesPage";
import { AssessmentsPage } from "@/pages/AssessmentsPage";
import { OcrPage } from "@/pages/OcrPage";
import { MappingPage } from "@/pages/MappingPage";
import { AttainmentPage } from "@/pages/AttainmentPage";
import { MlPage } from "@/pages/MlPage";
import { ImprovementsPage, InsightsPage } from "@/pages/InsightsPage";
import { ReportsPage } from "@/pages/ReportsPage";
import { StoragePage } from "@/pages/StoragePage";
import { WorkflowPage } from "@/pages/WorkflowPage";
import { AuditLogsPage, SettingsPage } from "@/pages/SettingsPage";
import { SkeletonBlock } from "@/components/ui/Primitives";
import { UserRole } from "@/types";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 20_000,
      retry: 1,
    },
  },
});

const ProtectedRoute: React.FC<{ children: React.ReactNode; allowedRoles?: UserRole[] }> = ({
  children,
  allowedRoles,
}) => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center p-8">
        <div className="w-full max-w-md space-y-3">
          <SkeletonBlock className="h-8 w-40" />
          <SkeletonBlock className="h-32 w-full" />
        </div>
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return <Navigate to="/dashboard" replace />;
  }
  return <AppLayout>{children}</AppLayout>;
};

export const AppRoutes: React.FC = () => (
  <Routes>
    <Route path="/login" element={<LoginPage />} />
    <Route path="/forgot-password" element={<ForgotPasswordPage />} />
    <Route path="/reset-password" element={<ResetPasswordPage />} />

    <Route path="/dashboard" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
    <Route path="/workflow" element={<ProtectedRoute><WorkflowPage /></ProtectedRoute>} />
    <Route path="/insights" element={<ProtectedRoute><InsightsPage /></ProtectedRoute>} />
    <Route path="/students" element={<ProtectedRoute><StudentsPage /></ProtectedRoute>} />
    <Route path="/courses" element={<ProtectedRoute><CoursesPage /></ProtectedRoute>} />
    <Route path="/outcomes" element={<ProtectedRoute><OutcomesPage /></ProtectedRoute>} />
    <Route path="/assessments" element={<ProtectedRoute><AssessmentsPage /></ProtectedRoute>} />
    <Route path="/ocr" element={<ProtectedRoute><OcrPage /></ProtectedRoute>} />
    <Route path="/mapping" element={<ProtectedRoute><MappingPage /></ProtectedRoute>} />
    <Route path="/attainment" element={<ProtectedRoute><AttainmentPage /></ProtectedRoute>} />
    <Route path="/ml" element={<ProtectedRoute><MlPage /></ProtectedRoute>} />
    <Route path="/improvements" element={<ProtectedRoute><ImprovementsPage /></ProtectedRoute>} />
    <Route path="/reports" element={<ProtectedRoute><ReportsPage /></ProtectedRoute>} />
    <Route path="/storage" element={<ProtectedRoute><StoragePage /></ProtectedRoute>} />
    <Route path="/audit-logs" element={<ProtectedRoute allowedRoles={["admin", "hod"]}><AuditLogsPage /></ProtectedRoute>} />
    <Route path="/settings" element={<ProtectedRoute><SettingsPage /></ProtectedRoute>} />

    <Route path="/" element={<Navigate to="/dashboard" replace />} />
    <Route path="*" element={<Navigate to="/dashboard" replace />} />
  </Routes>
);

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <ToastProvider>
          <AuthProvider>
            <BrowserRouter>
              <AppRoutes />
            </BrowserRouter>
          </AuthProvider>
        </ToastProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}
