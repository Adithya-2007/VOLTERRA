import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Cpu } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle, StatusBadge } from "@/components/ui/primitives";

const HEALTH_COLORS = ["#10B981", "#14B8A6", "#F59E0B", "#EF4444"];

export function AnalyticsPage() {
  const health = useQuery({
    queryKey: ["analytics", "battery-health"],
    queryFn: () =>
      apiFetch<{
        soh_distribution: Array<{ band: string; count: number }>;
        temperature_distribution: Array<{ band: string; count: number }>;
        format_health: Array<{
          format: string;
          count: number;
          avg_soh_pct: number;
          avg_soc_pct: number;
          avg_cycles: number;
        }>;
      }>("/analytics/battery-health"),
  });

  const util = useQuery({
    queryKey: ["analytics", "utilization"],
    queryFn: () =>
      apiFetch<{
        stations: Array<{
          code: string;
          name: string;
          available: number;
          charging: number;
          active: number;
          slot_utilization_pct: number;
        }>;
      }>("/analytics/utilization"),
  });

  const perf = useQuery({
    queryKey: ["analytics", "allocation-performance"],
    queryFn: () =>
      apiFetch<{
        total_allocations: number;
        strategy_breakdown: Array<{ strategy: string; count: number; avg_score: number }>;
      }>("/analytics/allocation-performance"),
  });

  const models = useQuery({
    queryKey: ["analytics", "models"],
    queryFn: () =>
      apiFetch<
        Array<{
          id: string;
          name: string;
          version: string;
          model_type: string;
          status: string;
          notes: string;
        }>
      >("/analytics/models"),
  });

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card>
          <CardHeader>
            <CardTitle>SOH Health Distribution</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-[260px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={health.data?.soh_distribution ?? []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.08)" vertical={false} />
                  <XAxis dataKey="band" stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
                  <YAxis stroke="#64748B" fontSize={11} tickLine={false} axisLine={false} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#151D2B",
                      border: "1px solid rgba(148,163,184,0.22)",
                      borderRadius: "6px",
                      fontSize: "12px",
                    }}
                  />
                  <Bar dataKey="count" name="Batteries" radius={[4, 4, 0, 0]}>
                    {(health.data?.soh_distribution ?? []).map((_, i) => (
                      <Cell key={i} fill={HEALTH_COLORS[i % HEALTH_COLORS.length]} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Station Inventory Utilization</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-[260px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={util.data?.stations ?? []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.08)" vertical={false} />
                  <XAxis dataKey="code" stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
                  <YAxis stroke="#64748B" fontSize={11} tickLine={false} axisLine={false} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#151D2B",
                      border: "1px solid rgba(148,163,184,0.22)",
                      borderRadius: "6px",
                      fontSize: "12px",
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  <Bar dataKey="available" name="Available" stackId="a" fill="#10B981" />
                  <Bar dataKey="charging" name="Charging" stackId="a" fill="#38BDF8" />
                  <Bar dataKey="active" name="Active/Reserved" stackId="a" fill="#22D3EE" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Thermal Band Distribution</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-[240px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={health.data?.temperature_distribution ?? []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.08)" vertical={false} />
                  <XAxis dataKey="band" stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
                  <YAxis stroke="#64748B" fontSize={11} tickLine={false} axisLine={false} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#151D2B",
                      border: "1px solid rgba(148,163,184,0.22)",
                      borderRadius: "6px",
                      fontSize: "12px",
                    }}
                  />
                  <Bar dataKey="count" name="Batteries" fill="#14B8A6" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Average Score by Strategy</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-[240px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={perf.data?.strategy_breakdown ?? []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.08)" vertical={false} />
                  <XAxis dataKey="strategy" stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
                  <YAxis stroke="#64748B" fontSize={11} tickLine={false} axisLine={false} domain={[0, 1000]} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#151D2B",
                      border: "1px solid rgba(148,163,184,0.22)",
                      borderRadius: "6px",
                      fontSize: "12px",
                    }}
                  />
                  <Bar dataKey="avg_score" name="Avg Score" fill="#22D3EE" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Model Registry */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Cpu className="h-4 w-4 text-cyan-400" />
            <CardTitle>Active Intelligence Models (Honest Registry)</CardTitle>
          </div>
        </CardHeader>
        <div className="divide-y divide-slate-400/[0.08]">
          {(models.data ?? []).map((m) => (
            <div key={m.id} className="px-5 py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-[#E6EDF5]">{m.name}</span>
                  <span className="font-mono text-[11px] text-cyan-300">v{m.version}</span>
                  <StatusBadge status={m.status} />
                </div>
                <p className="text-[12.5px] text-[#94A3B8] mt-1">{m.notes}</p>
              </div>
              <span className="font-mono text-[11px] px-2.5 py-1 rounded bg-[#0B1018] border border-slate-400/15 text-[#CBD5E1] shrink-0">
                {m.model_type}
              </span>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
