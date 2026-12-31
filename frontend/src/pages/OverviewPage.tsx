import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Activity,
  ArrowRight,
  BatteryCharging,
  CheckCircle2,
  Clock,
  Cpu,
  HeartPulse,
  Zap,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { AnalyticsOverview, StationSummary } from "@/types/api";
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  KpiCard,
  Skeleton,
  StatusBadge,
} from "@/components/ui/primitives";
import { ProgressRing } from "@/components/ui/BatteryVisuals";
import { formatDateTime } from "@/lib/utils";

const SOH_COLORS = ["#10B981", "#14B8A6", "#F59E0B", "#EF4444"];

export function OverviewPage() {
  const overview = useQuery({
    queryKey: ["analytics", "overview"],
    queryFn: () => apiFetch<AnalyticsOverview>("/analytics/overview"),
  });

  const stations = useQuery({
    queryKey: ["stations"],
    queryFn: () => apiFetch<StationSummary[]>("/stations"),
  });

  const health = useQuery({
    queryKey: ["analytics", "battery-health"],
    queryFn: () =>
      apiFetch<{
        soh_distribution: Array<{ band: string; count: number }>;
      }>("/analytics/battery-health"),
  });

  const perf = useQuery({
    queryKey: ["analytics", "allocation-performance"],
    queryFn: () =>
      apiFetch<{
        daily_trend: Array<{ date: string; assigned: number; unassigned: number; avg_score: number }>;
      }>("/analytics/allocation-performance"),
  });

  if (overview.isLoading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-28" />
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <Skeleton className="h-80 lg:col-span-2" />
          <Skeleton className="h-80" />
        </div>
      </div>
    );
  }

  const ov = overview.data;

  return (
    <div className="space-y-6">
      {/* Command Band */}
      <div className="rounded-lg bg-[#0E1520] border border-slate-400/[0.12] tech-grid px-6 py-5 flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-[11px] font-mono uppercase tracking-[0.08em] text-cyan-300">
            <Zap className="h-3.5 w-3.5" />
            Live Operational Snapshot · Synthetic Network Data
          </div>
          <h2 className="mt-1.5 text-xl font-semibold tracking-[-0.02em] text-[#E6EDF5]">
            {ov?.pending_requests ?? 0} pending driver requests ready for CP-SAT dispatch
          </h2>
          <p className="text-[13px] text-[#94A3B8] mt-1">
            {ov?.available_batteries ?? 0} of {ov?.total_batteries ?? 0} batteries currently available across{" "}
            {ov?.total_stations ?? 0} Delhi NCR swap hubs.
          </p>
        </div>
        <div className="flex items-center gap-2.5 shrink-0">
          <Link to="/simulations">
            <Button variant="secondary">Simulation Lab</Button>
          </Link>
          <Link to="/allocation">
            <Button>
              Open Smart Allocation
              <ArrowRight className="h-4 w-4" />
            </Button>
          </Link>
        </div>
      </div>

      {/* KPI Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          label="Total Batteries"
          value={ov?.total_batteries ?? 0}
          sublabel={`${ov?.charging_batteries ?? 0} charging · ${ov?.faulty_batteries ?? 0} faulty`}
          icon={BatteryCharging}
          accent="default"
        />
        <KpiCard
          label="Available Packs"
          value={ov?.available_batteries ?? 0}
          sublabel={`Avg SOC ${(ov?.avg_soc_pct ?? 0).toFixed(1)}% · ${ov?.avg_temp_c ?? 0}°C`}
          icon={CheckCircle2}
          accent="emerald"
        />
        <KpiCard
          label="Active Allocations"
          value={ov?.active_allocations ?? 0}
          sublabel={`${ov?.completed_allocations ?? 0} completed · ${ov?.allocation_success_rate_pct ?? 0}% rate`}
          icon={Cpu}
          accent="cyan"
        />
        <KpiCard
          label="Pending Requests"
          value={ov?.pending_requests ?? 0}
          sublabel={`${ov?.unassigned_requests ?? 0} unassigned recorded`}
          icon={Clock}
          accent={(ov?.pending_requests ?? 0) > 0 ? "amber" : "default"}
        />
      </div>

      {/* Primary Charts Row */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <Card className="xl:col-span-2">
          <CardHeader>
            <div>
              <CardTitle>Allocation Trends (Database Records)</CardTitle>
              <p className="text-[12px] text-[#64748B] mt-0.5">
                Daily assigned vs unassigned swap allocations
              </p>
            </div>
            <Link to="/analytics" className="text-[12px] text-cyan-400 hover:text-cyan-300 font-medium">
              Full Analytics →
            </Link>
          </CardHeader>
          <CardContent>
            <div className="h-[260px]">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={perf.data?.daily_trend ?? []}>
                  <defs>
                    <linearGradient id="cyanFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#22D3EE" stopOpacity={0.28} />
                      <stop offset="95%" stopColor="#22D3EE" stopOpacity={0.0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.08)" vertical={false} />
                  <XAxis dataKey="date" stroke="#64748B" fontSize={11} tickLine={false} axisLine={false} />
                  <YAxis stroke="#64748B" fontSize={11} tickLine={false} axisLine={false} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#151D2B",
                      border: "1px solid rgba(148,163,184,0.22)",
                      borderRadius: "6px",
                      fontSize: "12px",
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="assigned"
                    name="Assigned"
                    stroke="#22D3EE"
                    strokeWidth={2}
                    fill="url(#cyanFill)"
                    animationDuration={450}
                  />
                  <Area
                    type="monotone"
                    dataKey="unassigned"
                    name="Unassigned"
                    stroke="#EF4444"
                    strokeWidth={1.5}
                    fill="transparent"
                    animationDuration={450}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <CardTitle>Battery Health Overview</CardTitle>
              <p className="text-[12px] text-[#64748B] mt-0.5">Fleet SOH integrity distribution</p>
            </div>
            <HeartPulse className="h-4 w-4 text-teal-400" />
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-around py-1">
              <ProgressRing value={ov?.avg_soh_pct ?? 0} label="Avg SOH" size={82} stroke={6} color="#14B8A6" />
              <ProgressRing value={ov?.avg_soc_pct ?? 0} label="Avg SOC" size={82} stroke={6} color="#22D3EE" />
            </div>
            <div className="h-[150px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={health.data?.soh_distribution ?? []} layout="vertical" margin={{ left: 6, right: 12 }}>
                  <XAxis type="number" hide />
                  <YAxis
                    type="category"
                    dataKey="band"
                    width={118}
                    stroke="#94A3B8"
                    fontSize={11}
                    tickLine={false}
                    axisLine={false}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#151D2B",
                      border: "1px solid rgba(148,163,184,0.22)",
                      borderRadius: "6px",
                      fontSize: "12px",
                    }}
                  />
                  <Bar dataKey="count" radius={[0, 4, 4, 0]} animationDuration={450}>
                    {(health.data?.soh_distribution ?? []).map((_, i) => (
                      <Cell key={i} fill={SOH_COLORS[i % SOH_COLORS.length]} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Bottom Row: Station Performance & Recent Activity */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <Card className="xl:col-span-2">
          <CardHeader>
            <CardTitle>Station Performance</CardTitle>
            <Link to="/stations" className="text-[12px] text-cyan-400 hover:text-cyan-300 font-medium">
              Manage Hubs →
            </Link>
          </CardHeader>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <thead>
                <tr className="border-b border-slate-400/[0.10] text-[11px] uppercase tracking-[0.06em] text-[#94A3B8]">
                  <th className="px-5 py-3 font-medium">Station</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium text-right">Available</th>
                  <th className="px-4 py-3 font-medium text-right">Pending</th>
                  <th className="px-4 py-3 font-medium text-right">Avg SOC</th>
                  <th className="px-5 py-3 font-medium text-right">Avg SOH</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-400/[0.08]">
                {(stations.data ?? []).map((st) => (
                  <tr key={st.id} className="hover:bg-[#151D2B]/70 transition-colors">
                    <td className="px-5 py-3">
                      <p className="font-medium text-[#E6EDF5]">{st.name}</p>
                      <p className="text-[11px] font-mono text-[#64748B]">
                        {st.code} · {st.city}
                      </p>
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={st.status} />
                    </td>
                    <td className="px-4 py-3 text-right font-mono tabular-nums text-[#E6EDF5]">
                      {st.available_batteries} / {st.total_batteries}
                    </td>
                    <td className="px-4 py-3 text-right font-mono tabular-nums text-amber-300">
                      {st.pending_requests}
                    </td>
                    <td className="px-4 py-3 text-right font-mono tabular-nums text-cyan-300">
                      {st.avg_soc_pct.toFixed(1)}%
                    </td>
                    <td className="px-5 py-3 text-right font-mono tabular-nums text-teal-300">
                      {st.avg_soh_pct.toFixed(1)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Recent Activity</CardTitle>
            <Activity className="h-4 w-4 text-slate-400" />
          </CardHeader>
          <CardContent className="p-0">
            <div className="divide-y divide-slate-400/[0.08] max-h-[300px] overflow-y-auto">
              {(ov?.recent_activity ?? []).map((log) => (
                <div key={log.id} className="px-5 py-3 hover:bg-[#151D2B]/50 transition-colors">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[11.5px] font-medium text-cyan-300 truncate">
                      {log.action}
                    </span>
                    <span className="text-[10.5px] text-[#64748B] whitespace-nowrap font-mono">
                      {formatDateTime(log.created_at)}
                    </span>
                  </div>
                  <p className="text-[11.5px] text-[#94A3B8] mt-0.5 capitalize">
                    {log.entity_type.replace("_", " ")}
                  </p>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
