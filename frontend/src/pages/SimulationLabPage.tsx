import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { FlaskConical, Play } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import type { SimulationRun } from "@/types/api";
import { useAuth } from "@/contexts/AuthContext";
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  Select,
  StatusBadge,
} from "@/components/ui/primitives";
import { formatDateTime } from "@/lib/utils";

export function SimulationLabPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const canRun = user?.role === "admin" || user?.role === "operator";

  const [name, setName] = useState("Peak Rush + Outage Stress Test");
  const [demandMult, setDemandMult] = useState(1.5);
  const [unavailablePct, setUnavailablePct] = useState(25);
  const [sohDrop, setSohDrop] = useState(5);
  const [energyMult, setEnergyMult] = useState(1.15);
  const [strategy, setStrategy] = useState<"balanced" | "coverage_first" | "health_first" | "energy_fit">("balanced");
  const [activeRun, setActiveRun] = useState<SimulationRun | null>(null);

  const history = useQuery({
    queryKey: ["simulations"],
    queryFn: () => apiFetch<SimulationRun[]>("/simulations"),
  });

  const runScenarioMut = useMutation({
    mutationFn: async () => {
      const created = await apiFetch<SimulationRun>("/simulations", {
        method: "POST",
        body: JSON.stringify({
          name,
          demand_multiplier: demandMult,
          unavailable_battery_pct: unavailablePct,
          soh_degradation_pct: sohDrop,
          energy_requirement_multiplier: energyMult,
          strategy,
          min_soh_pct: 70,
          allow_cross_station: true,
        }),
      });
      return apiFetch<SimulationRun>(`/simulations/${created.id}/run`, { method: "POST" });
    },
    onSuccess: (ran) => {
      setActiveRun(ran);
      toast.success(`Simulation '${ran.name}' completed`);
      qc.invalidateQueries({ queryKey: ["simulations"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Simulation failed"),
  });

  const rerunMut = useMutation({
    mutationFn: (id: string) => apiFetch<SimulationRun>(`/simulations/${id}/run`, { method: "POST" }),
    onSuccess: (ran) => {
      setActiveRun(ran);
      toast.success(`Executed '${ran.name}'`);
      qc.invalidateQueries({ queryKey: ["simulations"] });
    },
  });

  const chartData = activeRun?.results
    ? [
        {
          label: "Baseline",
          "CP-SAT Assigned": activeRun.results.baseline.cp_sat.assigned_count,
          "Greedy Assigned": activeRun.results.baseline.greedy.assigned_count,
          "Unassigned (CP-SAT)": activeRun.results.baseline.cp_sat.unassigned_count,
        },
        {
          label: "Scenario",
          "CP-SAT Assigned": activeRun.results.scenario.cp_sat.assigned_count,
          "Greedy Assigned": activeRun.results.scenario.greedy.assigned_count,
          "Unassigned (CP-SAT)": activeRun.results.scenario.cp_sat.unassigned_count,
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5 items-start">
        {/* Controls */}
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <FlaskConical className="h-4 w-4 text-cyan-400" />
              <CardTitle>Scenario Parameters</CardTitle>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-1.5">
              <label className="text-[11px] uppercase tracking-[0.06em] text-[#94A3B8]">Scenario Name</label>
              <Input value={name} onChange={(e) => setName(e.target.value)} />
            </div>

            <div className="space-y-1.5">
              <div className="flex justify-between text-[12px]">
                <span className="text-[#CBD5E1]">Demand Multiplier</span>
                <span className="font-mono text-cyan-300 tabular-nums">{demandMult.toFixed(2)}×</span>
              </div>
              <input
                type="range"
                min={0.5}
                max={3}
                step={0.1}
                value={demandMult}
                onChange={(e) => setDemandMult(Number(e.target.value))}
                className="w-full accent-cyan-400"
              />
            </div>

            <div className="space-y-1.5">
              <div className="flex justify-between text-[12px]">
                <span className="text-[#CBD5E1]">Unavailable Batteries</span>
                <span className="font-mono text-amber-300 tabular-nums">{unavailablePct}%</span>
              </div>
              <input
                type="range"
                min={0}
                max={75}
                step={5}
                value={unavailablePct}
                onChange={(e) => setUnavailablePct(Number(e.target.value))}
                className="w-full accent-cyan-400"
              />
            </div>

            <div className="space-y-1.5">
              <div className="flex justify-between text-[12px]">
                <span className="text-[#CBD5E1]">Fleet SOH Degradation</span>
                <span className="font-mono text-red-300 tabular-nums">−{sohDrop}%</span>
              </div>
              <input
                type="range"
                min={0}
                max={25}
                step={1}
                value={sohDrop}
                onChange={(e) => setSohDrop(Number(e.target.value))}
                className="w-full accent-cyan-400"
              />
            </div>

            <div className="space-y-1.5">
              <div className="flex justify-between text-[12px]">
                <span className="text-[#CBD5E1]">Energy Requirement Shift</span>
                <span className="font-mono text-teal-300 tabular-nums">{energyMult.toFixed(2)}×</span>
              </div>
              <input
                type="range"
                min={0.7}
                max={1.8}
                step={0.05}
                value={energyMult}
                onChange={(e) => setEnergyMult(Number(e.target.value))}
                className="w-full accent-cyan-400"
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-[11px] uppercase tracking-[0.06em] text-[#94A3B8]">Allocation Strategy</label>
              <Select value={strategy} onChange={(e) => setStrategy(e.target.value as typeof strategy)}>
                <option value="balanced">Balanced</option>
                <option value="coverage_first">Coverage First</option>
                <option value="health_first">Health First</option>
                <option value="energy_fit">Energy Fit</option>
              </Select>
            </div>

            <Button
              className="w-full"
              disabled={!canRun || runScenarioMut.isPending}
              onClick={() => runScenarioMut.mutate()}
            >
              <Play className="h-4 w-4" />
              {runScenarioMut.isPending ? "Running CP-SAT Simulation..." : "Create & Run Simulation"}
            </Button>
            {!canRun && (
              <p className="text-[11.5px] text-amber-300">Operator or Admin role required to execute simulations.</p>
            )}
          </CardContent>
        </Card>

        {/* Results Panel */}
        <div className="xl:col-span-2 space-y-5">
          {activeRun?.results ? (
            <>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <Card className="p-4">
                  <p className="text-[11px] uppercase text-[#94A3B8]">Coverage Shift</p>
                  <p className="font-mono text-2xl font-semibold text-[#E6EDF5] mt-1 tabular-nums">
                    {activeRun.results.impact_summary.coverage_change_pct >= 0 ? "+" : ""}
                    {activeRun.results.impact_summary.coverage_change_pct}%
                  </p>
                </Card>
                <Card className="p-4">
                  <p className="text-[11px] uppercase text-[#94A3B8]">Unassigned Δ</p>
                  <p className="font-mono text-2xl font-semibold text-amber-300 mt-1 tabular-nums">
                    {activeRun.results.impact_summary.unassigned_delta >= 0 ? "+" : ""}
                    {activeRun.results.impact_summary.unassigned_delta}
                  </p>
                </Card>
                <Card className="p-4">
                  <p className="text-[11px] uppercase text-[#94A3B8]">Packs Offline</p>
                  <p className="font-mono text-2xl font-semibold text-red-300 mt-1 tabular-nums">
                    {activeRun.results.scenario.batteries_taken_offline}
                  </p>
                </Card>
                <Card className="p-4">
                  <p className="text-[11px] uppercase text-[#94A3B8]">CP-SAT vs Greedy</p>
                  <p className="font-mono text-2xl font-semibold text-cyan-300 mt-1 tabular-nums">
                    {activeRun.results.impact_summary.cp_sat_advantage_over_greedy_assigned >= 0 ? "+" : ""}
                    {activeRun.results.impact_summary.cp_sat_advantage_over_greedy_assigned}
                  </p>
                </Card>
              </div>

              <Card>
                <CardHeader>
                  <CardTitle>{activeRun.name} — Outcome Comparison</CardTitle>
                  <StatusBadge status={activeRun.status} />
                </CardHeader>
                <CardContent>
                  <div className="h-[260px]">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={chartData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.08)" vertical={false} />
                        <XAxis dataKey="label" stroke="#94A3B8" fontSize={12} tickLine={false} axisLine={false} />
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
                        <Bar dataKey="CP-SAT Assigned" fill="#22D3EE" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="Greedy Assigned" fill="#14B8A6" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="Unassigned (CP-SAT)" fill="#EF4444" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </CardContent>
              </Card>
            </>
          ) : (
            <Card className="p-10 text-center">
              <FlaskConical className="h-8 w-8 text-cyan-400 mx-auto mb-3" />
              <p className="text-sm font-semibold text-[#E6EDF5]">Configure and launch a stress test</p>
              <p className="text-[13px] text-[#94A3B8] mt-1">
                Simulations clone the current fleet snapshot and run both OR-Tools CP-SAT and the Greedy baseline without modifying live inventory.
              </p>
            </Card>
          )}

          <Card>
            <CardHeader>
              <CardTitle>Saved Simulation Runs ({history.data?.length ?? 0})</CardTitle>
            </CardHeader>
            <div className="divide-y divide-slate-400/[0.08]">
              {(history.data ?? []).map((run) => (
                <div
                  key={run.id}
                  onClick={() => run.results && setActiveRun(run)}
                  className="px-5 py-3 flex items-center justify-between gap-3 hover:bg-[#151D2B]/60 cursor-pointer"
                >
                  <div>
                    <p className="font-medium text-[#E6EDF5]">{run.name}</p>
                    <p className="text-[11px] font-mono text-[#64748B]">
                      {formatDateTime(run.created_at)}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={run.status} />
                    {canRun && run.status !== "completed" && (
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={(e) => {
                          e.stopPropagation();
                          rerunMut.mutate(run.id);
                        }}
                      >
                        Run
                      </Button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
