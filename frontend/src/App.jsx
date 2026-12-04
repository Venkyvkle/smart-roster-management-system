import React, { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import Layout from "./components/Layout";
import LoadingSpinner from "./components/LoadingSpinner";

const LoginPage = lazy(() => import("./pages/LoginPage"));
const DashboardPage = lazy(() => import("./pages/DashboardPage"));
const RosterWorkspacePage = lazy(() => import("./pages/RosterWorkspacePage"));
const EmployeesPage = lazy(() => import("./pages/EmployeesPage"));
const BrandsPage = lazy(() => import("./pages/BrandsPage"));
const PodsProcessesPage = lazy(() => import("./pages/PodsProcessesPage"));
const WorkingRulesPage = lazy(() => import("./pages/WorkingRulesPage"));
const LeavesHolidaysPage = lazy(() => import("./pages/LeavesHolidaysPage"));
const ConflictsChangesPage = lazy(() => import("./pages/ConflictsChangesPage"));
const AnalyticsReportsPage = lazy(() => import("./pages/AnalyticsReportsPage"));

function ProtectedRoute({ children }) {
  const { user, loading } = useAuth();
  if (loading) return <LoadingSpinner label="Verifying session..." />;
  if (!user) return <Navigate to="/login" replace />;
  return children;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Suspense fallback={<LoadingSpinner label="Loading workspace..." />}>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <Layout />
                </ProtectedRoute>
              }
            >
              <Route index element={<DashboardPage />} />
              <Route path="roster" element={<RosterWorkspacePage />} />
              <Route path="conflicts" element={<ConflictsChangesPage />} />
              <Route path="employees" element={<EmployeesPage />} />
              <Route path="brands" element={<BrandsPage />} />
              <Route path="pods-processes" element={<PodsProcessesPage />} />
              <Route path="working-rules" element={<WorkingRulesPage />} />
              <Route path="leaves-holidays" element={<LeavesHolidaysPage />} />
              <Route path="analytics" element={<AnalyticsReportsPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </BrowserRouter>
    </AuthProvider>
  );
}
