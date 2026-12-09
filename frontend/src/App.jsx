import React, { Suspense, lazy } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { ToastProvider } from './context/ToastContext';
import { useAuth } from './hooks/useAuth';
import AppLayout from './layouts/AppLayout';
import LoginPage from './pages/LoginPage';
import { LoadingState } from './components/common/UI';

const DashboardPage = lazy(() => import('./pages/DashboardPage'));
const InventoryPage = lazy(() => import('./pages/InventoryPage'));
const FacilitiesPage = lazy(() => import('./pages/FacilitiesPage'));
const MedicinesPage = lazy(() => import('./pages/MedicinesPage'));
const PredictionsPage = lazy(() => import('./pages/PredictionsPage'));
const ExpiryPage = lazy(() => import('./pages/ExpiryPage'));
const RedistributionPage = lazy(() => import('./pages/RedistributionPage'));
const ProcurementPage = lazy(() => import('./pages/ProcurementPage'));
const AICentrePage = lazy(() => import('./pages/AICentrePage'));
const NotificationsPage = lazy(() => import('./pages/NotificationsPage'));
const ReportsPage = lazy(() => import('./pages/ReportsPage'));
const SettingsPage = lazy(() => import('./pages/SettingsPage'));
const UsersPage = lazy(() => import('./pages/UsersPage'));

function ProtectedRoute({ children, roles }) {
  const { user, loading, authStatus } = useAuth();
  if (loading || authStatus === 'loading') return <LoadingState label="Verifying session..." />;
  if (authStatus !== 'authenticated' || !user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) return <Navigate to="/dashboard" replace />;
  return children;
}

export default function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <BrowserRouter>
          <Suspense fallback={<LoadingState label="Loading module..." />}>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route
                path="/"
                element={
                  <ProtectedRoute>
                    <AppLayout />
                  </ProtectedRoute>
                }
              >
                <Route index element={<Navigate to="/dashboard" replace />} />
                <Route path="dashboard" element={<DashboardPage />} />
                <Route path="inventory" element={<InventoryPage />} />
                <Route path="facilities" element={<FacilitiesPage />} />
                <Route path="medicines" element={<MedicinesPage />} />
                <Route path="predictions" element={<PredictionsPage />} />
                <Route path="expiry" element={<ExpiryPage />} />
                <Route path="redistribution" element={<RedistributionPage />} />
                <Route path="procurement" element={<ProcurementPage />} />
                <Route path="ai-centre" element={<AICentrePage />} />
                <Route path="notifications" element={<NotificationsPage />} />
                <Route path="reports" element={<ReportsPage />} />
                <Route path="settings" element={<SettingsPage />} />
                <Route
                  path="users"
                  element={
                    <ProtectedRoute roles={['ADMIN']}>
                      <UsersPage />
                    </ProtectedRoute>
                  }
                />
              </Route>
              <Route path="*" element={<Navigate to="/dashboard" replace />} />
            </Routes>
          </Suspense>
        </BrowserRouter>
      </AuthProvider>
    </ToastProvider>
  );
}
