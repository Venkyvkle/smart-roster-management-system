import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import Layout from "./components/Layout";
import LoadingSpinner from "./components/LoadingSpinner";
import LoginPage from "./pages/LoginPage";
import DashboardPage from "./pages/DashboardPage";
import RosterWorkspacePage from "./pages/RosterWorkspacePage";
import EmployeesPage from "./pages/EmployeesPage";
import BrandsPage from "./pages/BrandsPage";
import PodsProcessesPage from "./pages/PodsProcessesPage";
import WorkingRulesPage from "./pages/WorkingRulesPage";
import LeavesHolidaysPage from "./pages/LeavesHolidaysPage";
import ConflictsChangesPage from "./pages/ConflictsChangesPage";
import AnalyticsReportsPage from "./pages/AnalyticsReportsPage";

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
      </BrowserRouter>
    </AuthProvider>
  );
}
