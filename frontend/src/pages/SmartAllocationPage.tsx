import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  CheckCircle2,
  Cpu,
  Eye,
  Play,
  ShieldCheck,
  Sparkles,
  XCircle,
  Zap,
} from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import type { Allocation, OptimizeResponse, StationSummary, SwapRequest } from "@/types/api";
import { useAuth } from "@/contexts/AuthContext";
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  EmptyState,
  Input,
  Select,
  StatusBadge,
} from "@/components/ui/primitives";
import { BatteryBar } from "@/components/ui/BatteryVisuals";
import { ExplanationDrawer } from "@/components/ExplanationDrawer";

export function SmartAllocationPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const canOptimize = user?.role === "admin" || user?.role === "operator";

  const [stationId, setStationId] = useState<string>("");
  const [strategy, setStrategy] = useState<"balanced" | "coverage_first" | "health_first" | "energy_fit">("balanced");
  const [minSoh, setMinSoh] = useState(70);
  const [maxTemp, setMaxTemp] = useState(45);
  const [allowCrossStation, setAllowCrossStation] = useState(true);
  const [selectedReqIds, setSelectedReqIds] = useState<string[]>([]);
  const [result, setResult] = useState<OptimizeResponse | null>(null);
  const [activeAlloc, setActiveAlloc] = useState<Allocation | null>(null);

  const stations = useQuery({
    queryKey: ["stations"],
    queryFn: () => apiFetch<StationSummary[]>("/stations"),
  });

  const pendingReqs = useQuery({
    queryKey: ["requests", "pending", stationId],
    queryFn: () =>
      apiFetch<SwapRequest[]>(
        `/requests?status=pending${stationId ? `&station_id=${stationId}` : ""}`
      ),
  });

  const optimizeMut = useMutation({
    mutationFn: (persist: boolean) =>
      apiFetch<OptimizeResponse>("/allocations/optimize", {
        method: "POST",
        body: JSON.stringify({
          request_ids: selectedReqIds.length > 0 ? selectedReqIds : null,
          station_id: stationId || null,
          strategy,
          min_soh_pct: Number(minSoh),
          max_temp_c: Number(maxTemp),
          allow_cross_station: allowCrossStation,
          persist,
        }),
      }),
    onSuccess: (data) => {
      setResult(data);
      if (data.persisted) {
        toast.success(
          `Committed ${data.cp_sat_metrics.assigned_count} optimal allocation(s) (${data.cp_sat_metrics.solver_status})`
        );
        qc.invalidateQueries({ queryKey: ["requests"] });
        qc.invalidateQueries({ queryKey: ["allocations"] });
        qc.invalidateQueries({ queryKey: ["batteries"] });
        qc.invalidateQueries({ queryKey: ["analytics"] });
        setSelectedReqIds([]);
      } else {
        toast.info(
          `Preview ready: ${data.cp_sat_metrics.assigned_count}/${data.cp_sat_metrics.total_requests} matched in ${data.cp_sat_metrics.runtime_ms}ms`
        );
      }
    },
    onError: (err) => {
      toast.error(err instanceof ApiError ? err.message : "Optimization failed");
    },
  });

  const actionMut = useMutation({
    mutationFn: ({ id, action }: { id: string; action: "confirm" | "complete" | "cancel" }) =>
      apiFetch<Allocation>(`/allocations/${id}/${action}`, { method: "POST" }),
    onSuccess: (updated, vars) => {
      toast.success(`Allocation ${updated.allocation_code} ${vars.action}ed`);
      setResult((prev) =>
        prev
          ? {
              ...prev,
              allocations: prev.allocations.map((a) => (a.id === updated.id ? updated : a)),
            }
          : prev
      );
      qc.invalidateQueries({ queryKey: ["analytics"] });
      qc.invalidateQueries({ queryKey: ["requests"] });
      qc.invalidateQueries({ queryKey: ["batteries"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Action failed"),
  });

  const toggleReq = (id: string) => {
    setSelectedReqIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const reqs = pendingReqs.data ?? [];

  return (
    <div className="space-y-6">
      {/* Optimizer Controls Panel */}
      <Card>
        <CardHeader className="flex-col sm:flex-row sm:items-center items-stretch">
          <div className="flex items-start sm:items-center gap-2.5 min-w-0">
            <div className="h-8 w-8 rounded-md bg-cyan-500/15 border border-cyan-500/30 flex items-center justify-center text-cyan-300 shrink-0">
              <Cpu className="h-4 w-4" />
            </div>
            <div className="min-w-0">
              <CardTitle>Google OR-Tools CP-SAT Dispatcher</CardTitle>
              <p className="text-[12px] text-[#64748B]">
                Hard safety gates run strictly before solving; optimizer cannot bypass constraints.
              </p>
            </div>
          </div>
          {canOptimize && (
            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <Button
                variant="secondary"
                disabled={optimizeMut.isPending || reqs.length === 0}
                onClick={() => optimizeMut.mutate(false)}
              >
                <Eye className="h-4 w-4" />
                Dry-Run Preview
              </Button>
              <Button
                disabled={optimizeMut.isPending || reqs.length === 0}
                onClick={() => optimizeMut.mutate(true)}
              >
                <Play className="h-4 w-4" />
                {optimizeMut.isPending ? "Solving..." : "Optimize & Commit"}
              </Button>
            </div>
          )}
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            <div className="space-y-1.5">
              <label className="text-[11px] uppercase tracking-[0.06em] text-[#94A3B8]">Station Scope</label>
              <Select value={stationId} onChange={(e) => setStationId(e.target.value)}>
                <option value="">All Stations (Network)</option>
                {(stations.data ?? []).map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.code} — {s.name}
                  </option>
                ))}
              </Select>
            </div>
            <div className="space-y-1.5">
              <label className="text-[11px] uppercase tracking-[0.06em] text-[#94A3B8]">Objective Strategy</label>
              <Select value={strategy} onChange={(e) => setStrategy(e.target.value as typeof strategy)}>
                <option value="balanced">Balanced (Fit + Health)</option>
                <option value="coverage_first">Coverage First</option>
                <option value="health_first">Health Preservation</option>
                <option value="energy_fit">Tight Energy Fit</option>
              </Select>
            </div>
            <div className="space-y-1.5">
              <label className="text-[11px] uppercase tracking-[0.06em] text-[#94A3B8]">Min SOH Floor (%)</label>
              <Input
                type="number"
                min={50}
                max={95}
                value={minSoh}
                onChange={(e) => setMinSoh(Number(e.target.value))}
              />
            </div>
            <div className="space-y-1.5">
              <label className="text-[11px] uppercase tracking-[0.06em] text-[#94A3B8]">Max Temp (°C)</label>
              <Input
                type="number"
                min={25}
                max={60}
                value={maxTemp}
                onChange={(e) => setMaxTemp(Number(e.target.value))}
              />
            </div>
            <div className="flex items-end pb-1">
              <label className="inline-flex items-center gap-2.5 text-[13px] text-[#CBD5E1] cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={allowCrossStation}
                  onChange={(e) => setAllowCrossStation(e.target.checked)}
                  className="h-4 w-4 rounded accent-cyan-400"
                />
                Allow cross-station transfer
              </label>
            </div>
          </div>
          {!canOptimize && (
            <p className="mt-3 text-[12px] text-amber-300">
              Driver accounts have read-only access. Sign in as Admin or Operator to execute the optimizer.
            </p>
          )}
        </CardContent>
      </Card>

      {/* Honest CP-SAT vs Greedy Benchmark Comparison */}
      {result && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <Card className="p-4 border-cyan-500/30 bg-[#0F1926]">
            <div className="flex items-center justify-between">
              <span className="text-[11px] uppercase tracking-[0.06em] font-semibold text-cyan-300">
                OR-Tools CP-SAT
              </span>
              <span className="font-mono text-[11px] text-emerald-300">
                {result.cp_sat_metrics.solver_status} · {result.cp_sat_metrics.runtime_ms}ms
              </span>
            </div>
            <div className="mt-3 grid grid-cols-3 gap-2 text-center">
              <div>
                <p className="font-mono text-2xl font-semibold text-[#E6EDF5] tabular-nums">
                  {result.cp_sat_metrics.assigned_count}/{result.cp_sat_metrics.total_requests}
                </p>
                <p className="text-[10.5px] text-[#64748B]">Matched</p>
              </div>
              <div>
                <p className="font-mono text-2xl font-semibold text-cyan-300 tabular-nums">
                  {result.cp_sat_metrics.avg_score.toFixed(0)}
                </p>
                <p className="text-[10.5px] text-[#64748B]">Avg Score</p>
              </div>
              <div>
                <p className="font-mono text-2xl font-semibold text-teal-300 tabular-nums">
                  {result.cp_sat_metrics.avg_soh_pct.toFixed(1)}%
                </p>
                <p className="text-[10.5px] text-[#64748B]">Avg SOH</p>
              </div>
            </div>
          </Card>

          <Card className="p-4">
            <div className="flex items-center justify-between">
              <span className="text-[11px] uppercase tracking-[0.06em] font-semibold text-[#94A3B8]">
                Greedy Baseline
              </span>
              <span className="font-mono text-[11px] text-[#64748B]">
                FIFO · {result.greedy_metrics.runtime_ms}ms
              </span>
            </div>
            <div className="mt-3 grid grid-cols-3 gap-2 text-center">
              <div>
                <p className="font-mono text-2xl font-semibold text-[#CBD5E1] tabular-nums">
                  {result.greedy_metrics.assigned_count}/{result.greedy_metrics.total_requests}
                </p>
                <p className="text-[10.5px] text-[#64748B]">Matched</p>
              </div>
              <div>
                <p className="font-mono text-2xl font-semibold text-[#94A3B8] tabular-nums">
                  {result.greedy_metrics.avg_score.toFixed(0)}
                </p>
                <p className="text-[10.5px] text-[#64748B]">Avg Score</p>
              </div>
              <div>
                <p className="font-mono text-2xl font-semibold text-[#94A3B8] tabular-nums">
                  {result.greedy_metrics.avg_soh_pct.toFixed(1)}%
                </p>
                <p className="text-[10.5px] text-[#64748B]">Avg SOH</p>
              </div>
            </div>
          </Card>

          <Card className="p-4">
            <div className="flex items-center gap-1.5 text-[11px] uppercase tracking-[0.06em] font-semibold text-emerald-300">
              <Sparkles className="h-3.5 w-3.5" />
              Measured Delta (CP-SAT − Greedy)
            </div>
            <div className="mt-3 space-y-1.5 text-[12.5px]">
              <div className="flex justify-between">
                <span className="text-[#94A3B8]">Requests Assigned</span>
                <span className="font-mono tabular-nums text-[#E6EDF5]">
                  {result.comparison_delta.assigned_diff >= 0 ? "+" : ""}
                  {result.comparison_delta.assigned_diff}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#94A3B8]">Avg Score Gain</span>
                <span className="font-mono tabular-nums text-cyan-300">
                  {result.comparison_delta.avg_score_diff >= 0 ? "+" : ""}
                  {result.comparison_delta.avg_score_diff}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#94A3B8]">Excess Energy Saved</span>
                <span className="font-mono tabular-nums text-teal-300">
                  {result.comparison_delta.excess_kwh_saved >= 0 ? "+" : ""}
                  {result.comparison_delta.excess_kwh_saved.toFixed(2)} kWh
                </span>
              </div>
            </div>
          </Card>
        </div>
      )}

      {/* Results Table */}
      {result && result.allocations.length > 0 && (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>
                {result.persisted ? "Committed Allocation Results" : "Preview Recommendations (Unsaved)"}
              </CardTitle>
              <p className="text-[12px] text-[#64748B]">
                Click any row or &ldquo;Explain&rdquo; to inspect safety gates, alternatives &amp; rejected packs.
              </p>
            </div>
            <StatusBadge status={result.persisted ? "confirmed" : "proposed"} />
          </CardHeader>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <thead>
                <tr className="border-b border-slate-400/[0.10] text-[11px] uppercase tracking-[0.06em] text-[#94A3B8]">
                  <th className="px-5 py-3 font-medium">Request / Driver</th>
                  <th className="px-4 py-3 font-medium">Required</th>
                  <th className="px-4 py-3 font-medium">Assigned Battery</th>
                  <th className="px-4 py-3 font-medium">SOC</th>
                  <th className="px-4 py-3 font-medium">Surplus</th>
                  <th className="px-4 py-3 font-medium text-right">Score</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-5 py-3 font-medium text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-400/[0.08]">
                {result.allocations.map((alloc) => (
                  <tr key={alloc.id} className="hover:bg-[#151D2B]/70 transition-colors">
                    <td className="px-5 py-3">
                      <p className="font-medium text-[#E6EDF5]">{alloc.driver_name}</p>
                      <p className="text-[11px] font-mono text-[#64748B]">
                        {alloc.request_code} · {alloc.battery_format} · {alloc.distance_km} km
                      </p>
                    </td>
                    <td className="px-4 py-3 font-mono tabular-nums text-[#E6EDF5]">
                      {alloc.required_energy_kwh.toFixed(2)} kWh
                    </td>
                    <td className="px-4 py-3">
                      {alloc.battery_code ? (
                        <div>
                          <span className="font-mono font-semibold text-cyan-300">
                            {alloc.battery_code}
                          </span>
                          <p className="text-[11px] text-[#64748B]">
                            {alloc.station_code} · SOH {alloc.battery_soh_pct?.toFixed(0)}%
                          </p>
                        </div>
                      ) : (
                        <span className="text-[12px] text-red-300">Unassigned</span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      {alloc.battery_soc_pct != null ? (
                        <BatteryBar value={alloc.battery_soc_pct} />
                      ) : (
                        <span className="text-[#64748B]">—</span>
                      )}
                    </td>
                    <td className="px-4 py-3 font-mono tabular-nums text-emerald-300">
                      {alloc.energy_surplus_kwh != null
                        ? `+${alloc.energy_surplus_kwh.toFixed(2)} kWh`
                        : "—"}
                    </td>
                    <td className="px-4 py-3 text-right font-mono font-semibold tabular-nums text-[#E6EDF5]">
                      {alloc.score != null ? alloc.score.toFixed(0) : "—"}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={alloc.status} />
                    </td>
                    <td className="px-5 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => setActiveAlloc(alloc)}
                        >
                          <ShieldCheck className="h-3.5 w-3.5 text-cyan-400" />
                          Explain
                        </Button>
                        {result.persisted && alloc.status === "proposed" && (
                          <>
                            <Button
                              variant="success"
                              size="sm"
                              onClick={() => actionMut.mutate({ id: alloc.id, action: "confirm" })}
                            >
                              <CheckCircle2 className="h-3.5 w-3.5" />
                            </Button>
                            <Button
                              variant="danger"
                              size="sm"
                              onClick={() => actionMut.mutate({ id: alloc.id, action: "cancel" })}
                            >
                              <XCircle className="h-3.5 w-3.5" />
                            </Button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Eligibility Matrix Preview */}
      {result && result.candidate_matrix_preview && result.candidate_matrix_preview.length > 0 && (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Hard Safety Gate Filtering Matrix</CardTitle>
              <p className="text-[12px] text-[#64748B]">
                Number of batteries passing all 7 safety gates per request before OR-Tools CP-SAT executes.
              </p>
            </div>
          </CardHeader>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[12.5px]">
              <thead>
                <tr className="border-b border-slate-400/[0.10] text-[11px] uppercase tracking-[0.06em] text-[#94A3B8]">
                  <th className="px-5 py-2.5 font-medium">Request</th>
                  <th className="px-4 py-2.5 font-medium">Format</th>
                  <th className="px-4 py-2.5 font-medium text-right">Required</th>
                  <th className="px-4 py-2.5 font-medium text-right">Eligible / Pool</th>
                  <th className="px-5 py-2.5 font-medium">Top Ranked Eligible Packs</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-400/[0.08]">
                {result.candidate_matrix_preview.map((row) => (
                  <tr key={row.request_id} className="hover:bg-[#151D2B]/60">
                    <td className="px-5 py-2.5">
                      <span className="font-mono text-cyan-300">{row.request_code}</span>
                      <span className="text-[#94A3B8] ml-2">{row.driver_name}</span>
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[#CBD5E1]">{row.battery_format}</td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[#E6EDF5]">
                      {row.required_energy_kwh.toFixed(2)} kWh
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                      <span className={row.eligible_count > 0 ? "text-emerald-300" : "text-red-300"}>
                        {row.eligible_count}
                      </span>
                      <span className="text-[#64748B]"> / {row.total_evaluated}</span>
                    </td>
                    <td className="px-5 py-2.5">
                      <div className="flex flex-wrap gap-1.5">
                        {row.top_candidates.map((c) => (
                          <span
                            key={c.battery_code}
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[#0B1018] border border-slate-400/15 font-mono text-[11px] text-[#CBD5E1]"
                          >
                            {c.battery_code}
                            <span className="text-cyan-300">{c.score}</span>
                          </span>
                        ))}
                        {row.top_candidates.length === 0 && (
                          <span className="text-[11px] text-red-300">No eligible packs</span>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Pending Driver Requests Queue */}
      <Card>
        <CardHeader>
          <div>
            <CardTitle>Pending Swap Requests ({reqs.length})</CardTitle>
            <p className="text-[12px] text-[#64748B]">
              Select specific requests or leave all unchecked to optimize the full queue.
            </p>
          </div>
          {selectedReqIds.length > 0 && (
            <Button variant="ghost" size="sm" onClick={() => setSelectedReqIds([])}>
              Clear selection ({selectedReqIds.length})
            </Button>
          )}
        </CardHeader>
        {reqs.length === 0 ? (
          <EmptyState
            icon={Zap}
            title="All driver requests dispatched"
            description="No pending swap requests remain in this filter scope. Create a new journey request under Drivers & Requests."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <thead>
                <tr className="border-b border-slate-400/[0.10] text-[11px] uppercase tracking-[0.06em] text-[#94A3B8]">
                  <th className="px-5 py-3 w-10"></th>
                  <th className="px-4 py-3 font-medium">Request</th>
                  <th className="px-4 py-3 font-medium">Driver &amp; Vehicle</th>
                  <th className="px-4 py-3 font-medium">Format</th>
                  <th className="px-4 py-3 font-medium">Station</th>
                  <th className="px-4 py-3 font-medium text-right">Distance</th>
                  <th className="px-5 py-3 font-medium text-right">Est. Energy (+Reserve)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-400/[0.08]">
                {reqs.map((r) => (
                  <tr
                    key={r.id}
                    onClick={() => toggleReq(r.id)}
                    className="hover:bg-[#151D2B]/70 transition-colors cursor-pointer"
                  >
                    <td className="px-5 py-3">
                      <input
                        type="checkbox"
                        checked={selectedReqIds.includes(r.id)}
                        onChange={() => {}}
                        aria-label={`Select request ${r.request_code}`}
                        className="h-4 w-4 rounded accent-cyan-400"
                      />
                    </td>
                    <td className="px-4 py-3 font-mono text-[12px] text-cyan-300">
                      {r.request_code}
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-medium text-[#E6EDF5]">{r.driver_name}</p>
                      <p className="text-[11px] text-[#64748B]">{r.vehicle_model}</p>
                    </td>
                    <td className="px-4 py-3 font-mono text-[12px] text-[#CBD5E1]">
                      {r.battery_format}
                    </td>
                    <td className="px-4 py-3 font-mono text-[12px] text-[#94A3B8]">
                      {r.station_code}
                    </td>
                    <td className="px-4 py-3 text-right font-mono tabular-nums text-[#E6EDF5]">
                      {r.distance_km.toFixed(1)} km
                    </td>
                    <td className="px-5 py-3 text-right">
                      <span className="font-mono font-semibold tabular-nums text-cyan-300">
                        {r.required_energy_kwh.toFixed(2)} kWh
                      </span>
                      <p className="text-[10.5px] text-[#64748B]">
                        base {r.base_energy_kwh.toFixed(2)} + {r.reserve_pct}%
                      </p>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <ExplanationDrawer allocation={activeAlloc} onClose={() => setActiveAlloc(null)} />
    </div>
  );
}
