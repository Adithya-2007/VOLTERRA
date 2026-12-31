import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Toaster } from "sonner";
import { AuthProvider, useAuth } from "@/contexts/AuthContext";
import { AppShell } from "@/components/layout/AppShell";
import { LoginPage } from "@/pages/LoginPage";
import { OverviewPage } from "@/pages/OverviewPage";
import { SmartAllocationPage } from "@/pages/SmartAllocationPage";
import { BatteryIntelligencePage } from "@/pages/BatteryIntelligencePage";
import { DriverManagementPage } from "@/pages/DriverManagementPage";
import { StationInventoryPage } from "@/pages/StationInventoryPage";
import { AnalyticsPage } from "@/pages/AnalyticsPage";
import { SimulationLabPage } from "@/pages/SimulationLabPage";
import { AllocationHistoryPage } from "@/pages/AllocationHistoryPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function ProtectedRoutes() {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen bg-[#080C12] flex items-center justify-center text-[#94A3B8] text-sm font-mono">
        Initializing VOLTERRA telemetry session...
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return <AppShell />;
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route element={<ProtectedRoutes />}>
              <Route path="/" element={<OverviewPage />} />
              <Route path="/allocation" element={<SmartAllocationPage />} />
              <Route path="/batteries" element={<BatteryIntelligencePage />} />
              <Route path="/drivers" element={<DriverManagementPage />} />
              <Route path="/stations" element={<StationInventoryPage />} />
              <Route path="/analytics" element={<AnalyticsPage />} />
              <Route path="/simulations" element={<SimulationLabPage />} />
              <Route path="/history" element={<AllocationHistoryPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
        <Toaster
          theme="dark"
          position="bottom-right"
          toastOptions={{
            style: {
              background: "#151D2B",
              border: "1px solid rgba(148,163,184,0.22)",
              color: "#E6EDF5",
            },
          }}
        />
      </AuthProvider>
    </QueryClientProvider>
  );
}

export default App;
