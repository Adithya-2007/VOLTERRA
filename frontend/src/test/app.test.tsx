import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "@/App";
import { ProgressRing, BatteryBar } from "@/components/ui/BatteryVisuals";
import { StatusBadge } from "@/components/ui/primitives";

describe("VOLTERRA Frontend Components & Navigation", () => {
  it("renders LoginPage when unauthenticated", async () => {
    localStorage.clear();
    render(<App />);
    expect(await screen.findByText(/Sign in to VOLTERRA/i)).toBeInTheDocument();
    expect(screen.getByText(/Every battery\./i)).toBeInTheDocument();
    expect(screen.getByText(/Seeded Demo Accounts/i)).toBeInTheDocument();
  });

  it("renders ProgressRing with accurate rounded percentage and label", () => {
    render(<ProgressRing value={87.6} label="SOC" />);
    expect(screen.getByText("88%")).toBeInTheDocument();
    expect(screen.getByText("SOC")).toBeInTheDocument();
  });

  it("renders BatteryBar clamped safely to 0..100", () => {
    const { rerender } = render(<BatteryBar value={125} />);
    expect(screen.getByText("100%")).toBeInTheDocument();
    rerender(<BatteryBar value={-5} />);
    expect(screen.getByText("0%")).toBeInTheDocument();
  });

  it("renders StatusBadge with text label for accessibility", () => {
    render(<StatusBadge status="in_use" />);
    expect(screen.getByText(/in use/i)).toBeInTheDocument();
  });

  it("fetches and displays Overview Dashboard command centre when authenticated", async () => {
    window.history.pushState({}, "", "/");
    localStorage.setItem("volterra_access_token", "fake-token");
    localStorage.setItem(
      "volterra_user",
      JSON.stringify({
        id: "u-1",
        email: "admin@volterra.ai",
        full_name: "Aarav Mehta",
        role: "admin",
        is_active: true,
        created_at: new Date().toISOString(),
      })
    );

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/auth/me")) {
          return new Response(
            JSON.stringify({
              id: "u-1",
              email: "admin@volterra.ai",
              full_name: "Aarav Mehta",
              role: "admin",
              is_active: true,
              created_at: new Date().toISOString(),
            }),
            { status: 200 }
          );
        }
        if (url.includes("/analytics/overview")) {
          return new Response(
            JSON.stringify({
              total_batteries: 60,
              available_batteries: 48,
              charging_batteries: 4,
              reserved_batteries: 0,
              in_use_batteries: 3,
              faulty_batteries: 2,
              avg_soc_pct: 78.4,
              avg_soh_pct: 89.1,
              avg_temp_c: 29.2,
              active_allocations: 0,
              completed_allocations: 32,
              unassigned_requests: 0,
              pending_requests: 12,
              total_stations: 5,
              allocation_success_rate_pct: 100,
              data_source: "synthetic_demo_db",
              recent_activity: [],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/stations")) return new Response("[]", { status: 200 });
        if (url.includes("/battery-health")) return new Response(JSON.stringify({ soh_distribution: [] }), { status: 200 });
        if (url.includes("/allocation-performance")) return new Response(JSON.stringify({ daily_trend: [] }), { status: 200 });
        return new Response("{}", { status: 200 });
      })
    );

    render(<App />);
    expect(await screen.findByText(/12 pending driver requests ready for CP-SAT dispatch/i)).toBeInTheDocument();
    expect(screen.getByText("60")).toBeInTheDocument();
    expect(screen.getByText("Smart Allocation")).toBeInTheDocument();
    vi.unstubAllGlobals();
  });
});
