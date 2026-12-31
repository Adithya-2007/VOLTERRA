import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  BatteryCharging,
  CheckCircle2,
  Plus,
  Search,
  Thermometer,
  X,
} from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import type { Battery, StationSummary, TelemetryPoint } from "@/types/api";
import { useAuth } from "@/contexts/AuthContext";
import {
  Button,
  Card,
  CardHeader,
  CardTitle,
  Input,
  Select,
  StatusBadge,
} from "@/components/ui/primitives";
import { BatteryBar, ProgressRing } from "@/components/ui/BatteryVisuals";
import { formatDateTime, formatRelativeAge } from "@/lib/utils";

export function BatteryIntelligencePage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const canEdit = user?.role === "admin" || user?.role === "operator";

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [formatFilter, setFormatFilter] = useState("");
  const [stationFilter, setStationFilter] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [showTelemetryForm, setShowTelemetryForm] = useState(false);

  const [telemSoc, setTelemSoc] = useState(85);
  const [telemSoh, setTelemSoh] = useState(92);
  const [telemTemp, setTelemTemp] = useState(28);
  const [telemVolt, setTelemVolt] = useState(51.4);

  const stations = useQuery({
    queryKey: ["stations"],
    queryFn: () => apiFetch<StationSummary[]>("/stations"),
  });

  const batteries = useQuery({
    queryKey: ["batteries", search, statusFilter, formatFilter, stationFilter],
    queryFn: () => {
      const p = new URLSearchParams();
      if (search) p.set("search", search);
      if (statusFilter) p.set("status", statusFilter);
      if (formatFilter) p.set("battery_format", formatFilter);
      if (stationFilter) p.set("station_id", stationFilter);
      return apiFetch<Battery[]>(`/batteries?${p.toString()}`);
    },
  });

  const history = useQuery({
    queryKey: ["battery-history", selectedId],
    enabled: !!selectedId,
    queryFn: () =>
      apiFetch<{ battery: Battery; points: TelemetryPoint[] }>(
        `/batteries/${selectedId}/health-history`
      ),
  });

  const telemMut = useMutation({
    mutationFn: () =>
      apiFetch(`/batteries/${selectedId}/telemetry`, {
        method: "POST",
        body: JSON.stringify({
          soc_pct: Number(telemSoc),
          soh_pct: Number(telemSoh),
          temperature_c: Number(telemTemp),
          voltage_v: Number(telemVolt),
          source: "operator_bms_entry",
        }),
      }),
    onSuccess: () => {
      toast.success("Telemetry snapshot recorded");
      setShowTelemetryForm(false);
      qc.invalidateQueries({ queryKey: ["batteries"] });
      qc.invalidateQueries({ queryKey: ["battery-history", selectedId] });
      qc.invalidateQueries({ queryKey: ["analytics"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Failed to record telemetry"),
  });

  const list = batteries.data ?? [];
  const selectedBat = history.data?.battery;

  return (
    <div className="space-y-5">
      {/* Filters */}
      <Card className="p-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="relative">
            <Search className="h-4 w-4 text-[#64748B] absolute left-3 top-2.5" />
            <Input
              className="pl-9"
              placeholder="Search code, format, chemistry..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <Select value={stationFilter} onChange={(e) => setStationFilter(e.target.value)}>
            <option value="">All Stations</option>
            {(stations.data ?? []).map((s) => (
              <option key={s.id} value={s.id}>
                {s.code} — {s.name}
              </option>
            ))}
          </Select>
          <Select value={formatFilter} onChange={(e) => setFormatFilter(e.target.value)}>
            <option value="">All Formats</option>
            <option value="LFP-48V">LFP-48V</option>
            <option value="LFP-60V">LFP-60V</option>
            <option value="NMC-72V">NMC-72V</option>
          </Select>
          <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            <option value="available">Available</option>
            <option value="charging">Charging</option>
            <option value="reserved">Reserved</option>
            <option value="in_use">In Use</option>
            <option value="faulty">Faulty</option>
            <option value="maintenance">Maintenance</option>
          </Select>
        </div>
      </Card>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5 items-start">
        {/* Battery Inventory Table */}
        <Card className={selectedId ? "xl:col-span-2" : "xl:col-span-3"}>
          <CardHeader>
            <CardTitle>Battery Pack Fleet ({list.length})</CardTitle>
            <span className="text-[11.5px] text-[#64748B]">Click a pack to inspect telemetry profile</span>
          </CardHeader>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <thead>
                <tr className="border-b border-slate-400/[0.10] text-[11px] uppercase tracking-[0.06em] text-[#94A3B8]">
                  <th className="px-5 py-3 font-medium">Battery ID</th>
                  <th className="px-4 py-3 font-medium">Station</th>
                  <th className="px-4 py-3 font-medium">SOC</th>
                  <th className="px-4 py-3 font-medium">SOH</th>
                  <th className="px-4 py-3 font-medium text-right">Usable</th>
                  <th className="px-4 py-3 font-medium text-right">Temp</th>
                  <th className="px-4 py-3 font-medium">Telemetry</th>
                  <th className="px-5 py-3 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-400/[0.08]">
                {list.map((b) => (
                  <tr
                    key={b.id}
                    onClick={() => {
                      setSelectedId(b.id);
                      setTelemSoc(b.soc_pct);
                      setTelemSoh(b.soh_pct);
                      setTelemTemp(b.temperature_c);
                    }}
                    className={`cursor-pointer transition-colors ${
                      selectedId === b.id ? "bg-cyan-500/[0.08]" : "hover:bg-[#151D2B]/70"
                    }`}
                  >
                    <td className="px-4 py-2.5 whitespace-nowrap">
                      <div className="flex items-center gap-1.5">
                        <span className="font-mono font-semibold text-[#E6EDF5]">{b.battery_code}</span>
                        {b.has_fault && <AlertTriangle className="h-3.5 w-3.5 text-red-400" />}
                      </div>
                      <p className="text-[11px] text-[#64748B]">
                        {b.battery_format} · {b.cycle_count} cycles
                      </p>
                    </td>
                    <td className="px-3 py-2.5 font-mono text-[12px] text-[#94A3B8] whitespace-nowrap">
                      {b.station_code}
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap">
                      <BatteryBar value={b.soc_pct} kind="soc" />
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap">
                      <BatteryBar value={b.soh_pct} kind="soh" />
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono tabular-nums text-cyan-300 whitespace-nowrap">
                      {b.usable_capacity_kwh.toFixed(2)} kWh
                    </td>
                    <td
                      className={`px-3 py-2.5 text-right font-mono tabular-nums whitespace-nowrap ${
                        b.temperature_c > 45 ? "text-red-400 font-semibold" : "text-[#CBD5E1]"
                      }`}
                    >
                      {b.temperature_c.toFixed(1)}°C
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap">
                      {b.telemetry_fresh ? (
                        <span className="inline-flex items-center gap-1 text-[11px] text-emerald-300">
                          <CheckCircle2 className="h-3 w-3" />
                          {formatRelativeAge(b.telemetry_age_seconds)}
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-[11px] text-amber-300">
                          <AlertTriangle className="h-3 w-3" />
                          Stale ({formatRelativeAge(b.telemetry_age_seconds)})
                        </span>
                      )}
                    </td>
                    <td className="px-5 py-2.5">
                      <StatusBadge status={b.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        {/* Detailed Battery Profile Panel */}
        {selectedId && (
          <Card className="sticky top-22">
            <CardHeader>
              <div className="min-w-0">
                <CardTitle className="font-mono text-cyan-300">
                  {selectedBat?.battery_code || "Loading..."}
                </CardTitle>
                <p className="text-[11.5px] text-[#64748B]">
                  {selectedBat?.station_name} · Slot #{selectedBat?.slot_number ?? "—"}
                </p>
              </div>
              <button
                onClick={() => setSelectedId(null)}
                className="h-7 w-7 rounded flex items-center justify-center text-slate-400 hover:text-white hover:bg-slate-800 cursor-pointer"
                aria-label="Close battery profile"
              >
                <X className="h-4 w-4" />
              </button>
            </CardHeader>
            {selectedBat && (
              <div className="p-5 space-y-5">
                <div className="flex items-center justify-around">
                  <ProgressRing value={selectedBat.soc_pct} label="SOC" size={84} stroke={6} />
                  <ProgressRing
                    value={selectedBat.soh_pct}
                    label="SOH"
                    size={84}
                    stroke={6}
                    color={selectedBat.soh_pct >= 70 ? "#14B8A6" : "#EF4444"}
                  />
                </div>

                <div className="grid grid-cols-2 gap-2.5 text-[12px]">
                  <div className="p-3 rounded-md bg-[#0B1018] border border-slate-400/[0.10]">
                    <p className="text-[#64748B]">Rated / Usable</p>
                    <p className="font-mono text-[#E6EDF5] mt-0.5 tabular-nums">
                      {selectedBat.rated_capacity_kwh} /{" "}
                      <span className="text-cyan-300">{selectedBat.usable_capacity_kwh.toFixed(2)} kWh</span>
                    </p>
                  </div>
                  <div className="p-3 rounded-md bg-[#0B1018] border border-slate-400/[0.10]">
                    <p className="text-[#64748B] flex items-center gap-1">
                      <Thermometer className="h-3 w-3" /> Temp / Cycles
                    </p>
                    <p className="font-mono text-[#E6EDF5] mt-0.5 tabular-nums">
                      {selectedBat.temperature_c}°C · {selectedBat.cycle_count}
                    </p>
                  </div>
                </div>

                {selectedBat.has_fault && (
                  <div className="p-3 rounded-md bg-red-500/10 border border-red-500/30 text-[12px] text-red-200 flex items-center gap-2">
                    <AlertTriangle className="h-4 w-4 shrink-0" />
                    Active BMS Fault: <span className="font-mono">{selectedBat.fault_code}</span>
                  </div>
                )}

                <div>
                  <p className="text-[11px] uppercase tracking-[0.06em] text-[#94A3B8] mb-2">
                    Telemetry History (SOC &amp; Temp)
                  </p>
                  <div className="h-[175px]">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart
                        data={(history.data?.points ?? []).map((p) => ({
                          t: formatDateTime(p.recorded_at),
                          soc: p.soc_pct,
                          temp: p.temperature_c,
                        }))}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.08)" vertical={false} />
                        <XAxis dataKey="t" stroke="#64748B" fontSize={10} tickLine={false} axisLine={false} hide />
                        <YAxis stroke="#64748B" fontSize={10} tickLine={false} axisLine={false} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "#151D2B",
                            border: "1px solid rgba(148,163,184,0.22)",
                            borderRadius: "6px",
                            fontSize: "12px",
                          }}
                        />
                        <Area type="monotone" dataKey="soc" name="SOC %" stroke="#22D3EE" fill="#22D3EE22" strokeWidth={2} />
                        <Area type="monotone" dataKey="temp" name="Temp °C" stroke="#F59E0B" fill="transparent" strokeWidth={1.5} />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                {canEdit && (
                  <div className="pt-3 border-t border-slate-400/[0.10]">
                    {!showTelemetryForm ? (
                      <Button variant="secondary" className="w-full" onClick={() => setShowTelemetryForm(true)}>
                        <Plus className="h-4 w-4" />
                        Log Telemetry Snapshot
                      </Button>
                    ) : (
                      <div className="space-y-3">
                        <div className="grid grid-cols-2 gap-2.5">
                          <div>
                            <label className="text-[11px] text-[#94A3B8]">SOC (%)</label>
                            <Input type="number" min={0} max={100} value={telemSoc} onChange={(e) => setTelemSoc(Number(e.target.value))} />
                          </div>
                          <div>
                            <label className="text-[11px] text-[#94A3B8]">SOH (%)</label>
                            <Input type="number" min={0} max={100} value={telemSoh} onChange={(e) => setTelemSoh(Number(e.target.value))} />
                          </div>
                          <div>
                            <label className="text-[11px] text-[#94A3B8]">Temp (°C)</label>
                            <Input type="number" min={-20} max={90} value={telemTemp} onChange={(e) => setTelemTemp(Number(e.target.value))} />
                          </div>
                          <div>
                            <label className="text-[11px] text-[#94A3B8]">Voltage (V)</label>
                            <Input type="number" step="0.1" value={telemVolt} onChange={(e) => setTelemVolt(Number(e.target.value))} />
                          </div>
                        </div>
                        <div className="flex gap-2">
                          <Button className="flex-1" disabled={telemMut.isPending} onClick={() => telemMut.mutate()}>
                            <BatteryCharging className="h-4 w-4" />
                            Save
                          </Button>
                          <Button variant="ghost" onClick={() => setShowTelemetryForm(false)}>
                            Cancel
                          </Button>
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}
          </Card>
        )}
      </div>
    </div>
  );
}
