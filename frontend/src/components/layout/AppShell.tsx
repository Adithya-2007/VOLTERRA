import React, { useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import {
  Activity,
  BarChart3,
  BatteryCharging,
  Building2,
  Cpu,
  FlaskConical,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  Users,
  X,
  Zap,
} from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/allocation", label: "Smart Allocation", icon: Cpu },
  { to: "/batteries", label: "Battery Intelligence", icon: BatteryCharging },
  { to: "/drivers", label: "Drivers & Requests", icon: Users },
  { to: "/stations", label: "Station Inventory", icon: Building2 },
  { to: "/analytics", label: "Analytics & Insights", icon: BarChart3 },
  { to: "/simulations", label: "Simulation Lab", icon: FlaskConical },
  { to: "/history", label: "Allocation History", icon: History },
];

const PAGE_META: Record<string, { title: string; subtitle: string }> = {
  "/": { title: "Command Centre", subtitle: "Real-time network telemetry & dispatch readiness" },
  "/allocation": { title: "Smart Allocation", subtitle: "Global OR-Tools CP-SAT dispatch with safety gates & explainability" },
  "/batteries": { title: "Battery Intelligence", subtitle: "Pack profiles, SOC/SOH diagnostics & append-only telemetry" },
  "/drivers": { title: "Driver Management", subtitle: "Fleet profiles, vehicle compatibility & journey energy requests" },
  "/stations": { title: "Station Inventory", subtitle: "Multi-hub slot capacity, availability & battery health" },
  "/analytics": { title: "Analytics & Insights", subtitle: "Verified fleet utilization, health bands & solver benchmarks" },
  "/simulations": { title: "What-If Simulation Lab", subtitle: "Stress-test demand spikes, outages & degradation scenarios" },
  "/history": { title: "Allocation History", subtitle: "Auditable allocation records, explanations & lifecycle actions" },
};

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  const { user, logout } = useAuth();
  const location = useLocation();

  return (
    <div className="flex flex-col h-full bg-[#0B1018] border-r border-slate-400/[0.12]">
      {/* Brand Header */}
      <div className="px-5 h-16 flex items-center gap-3 border-b border-slate-400/[0.10] shrink-0">
        <div className="h-8 w-8 rounded-md bg-cyan-400/15 border border-cyan-400/35 flex items-center justify-center text-cyan-300 shrink-0">
          <Zap className="h-4 w-4" />
        </div>
        <div className="min-w-0">
          <div className="text-[14px] font-bold tracking-[0.14em] text-[#E6EDF5] leading-none">
            VOLTERRA
          </div>
          <div className="text-[10px] text-[#64748B] tracking-[0.04em] mt-1 truncate">
            Energy Allocation OS
          </div>
        </div>
      </div>

      {/* Nav Links */}
      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto" aria-label="Main navigation">
        {NAV_ITEMS.map((item) => {
          const isActive = item.end
            ? location.pathname === item.to
            : location.pathname.startsWith(item.to);
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={onNavigate}
              className={cn(
                "relative flex items-center gap-3 px-3 py-2 rounded-md text-[13px] font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400/70",
                isActive
                  ? "text-cyan-300 bg-cyan-400/[0.08]"
                  : "text-[#94A3B8] hover:text-[#E6EDF5] hover:bg-[#141C28]"
              )}
            >
              {isActive && (
                <motion.span
                  layoutId="sidebar-active-indicator"
                  className="absolute left-0 top-1.5 bottom-1.5 w-[2.5px] rounded-r bg-cyan-400"
                  transition={{ type: "spring", stiffness: 380, damping: 32 }}
                />
              )}
              <Icon className="h-4 w-4 shrink-0" />
              <span className="truncate">{item.label}</span>
            </NavLink>
          );
        })}
      </nav>

      {/* Footer / User Card */}
      <div className="p-3 border-t border-slate-400/[0.10] space-y-2.5 shrink-0">
        <div className="px-3 py-2 rounded-md bg-[#101620] border border-slate-400/[0.10] flex items-center gap-2 text-[11px] text-[#94A3B8]">
          <Activity className="h-3.5 w-3.5 text-emerald-400 shrink-0" />
          <span className="truncate">Synthetic Demo Telemetry</span>
        </div>
        {user && (
          <div className="flex items-center justify-between gap-2 px-2 py-1.5">
            <div className="min-w-0">
              <p className="text-[12.5px] font-medium text-[#E6EDF5] truncate">{user.full_name}</p>
              <p className="text-[10.5px] uppercase tracking-[0.06em] text-cyan-400/90">
                {user.role}
              </p>
            </div>
            <button
              onClick={logout}
              title="Sign out"
              aria-label="Sign out"
              className="h-8 w-8 rounded-md flex items-center justify-center text-[#94A3B8] hover:text-red-300 hover:bg-red-500/10 transition-colors cursor-pointer shrink-0"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

export function AppShell() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const meta = PAGE_META[location.pathname] || {
    title: "VOLTERRA",
    subtitle: "Intelligent Energy Allocation Platform",
  };

  return (
    <div className="min-h-screen flex bg-[#080C12] text-[#E6EDF5]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:px-3 focus:py-2 focus:bg-cyan-400 focus:text-[#041219] focus:rounded-md"
      >
        Skip to content
      </a>

      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-[248px] shrink-0 sticky top-0 h-screen">
        <SidebarContent />
      </aside>

      {/* Mobile Drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setMobileOpen(false)}
              className="fixed inset-0 z-40 bg-black/65 lg:hidden"
            />
            <motion.aside
              initial={{ x: "-100%" }}
              animate={{ x: 0 }}
              exit={{ x: "-100%" }}
              transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
              className="fixed inset-y-0 left-0 z-50 w-[260px] lg:hidden"
            >
              <SidebarContent onNavigate={() => setMobileOpen(false)} />
              <button
                onClick={() => setMobileOpen(false)}
                aria-label="Close navigation menu"
                className="absolute top-4 right-3 h-8 w-8 rounded-md flex items-center justify-center text-slate-400 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </motion.aside>
          </>
        )}
      </AnimatePresence>

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 px-4 sm:px-6 lg:px-8 border-b border-slate-400/[0.10] bg-[#080C12]/95 backdrop-blur-sm sticky top-0 z-30 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
              className="lg:hidden h-9 w-9 rounded-md border border-slate-400/20 flex items-center justify-center text-slate-300 hover:bg-[#151D2B]"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="min-w-0">
              <h1 className="text-[17px] sm:text-[18px] font-semibold tracking-[-0.02em] text-[#E6EDF5] truncate leading-tight">
                {meta.title}
              </h1>
              <p className="text-[12px] text-[#64748B] truncate hidden sm:block">
                {meta.subtitle}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            <span className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-emerald-500/10 border border-emerald-500/20 text-[11px] font-medium text-emerald-300 font-mono">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
              CP-SAT ENGINE READY
            </span>
          </div>
        </header>

        <main id="main-content" className="flex-1 px-4 sm:px-6 lg:px-8 py-6 max-w-[1600px] w-full mx-auto">
          <motion.div
            key={location.pathname}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
          >
            <Outlet />
          </motion.div>
        </main>
      </div>
    </div>
  );
}
