import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Plus, Search, Truck, Zap } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import type { Driver, StationSummary, SwapRequest } from "@/types/api";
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

export function DriverManagementPage() {
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [showReqForm, setShowReqForm] = useState(false);

  const [driverId, setDriverId] = useState("");
  const [stationId, setStationId] = useState("");
  const [distanceKm, setDistanceKm] = useState(38);
  const [reservePct, setReservePct] = useState(20);
  const [priority, setPriority] = useState(2);

  const drivers = useQuery({
    queryKey: ["drivers", search],
    queryFn: () => apiFetch<Driver[]>(`/drivers${search ? `?search=${encodeURIComponent(search)}` : ""}`),
  });

  const stations = useQuery({
    queryKey: ["stations"],
    queryFn: () => apiFetch<StationSummary[]>("/stations"),
  });

  const requests = useQuery({
    queryKey: ["requests"],
    queryFn: () => apiFetch<SwapRequest[]>("/requests"),
  });

  const selectedDriver = (drivers.data ?? []).find((d) => d.id === driverId) || (drivers.data ?? [])[0];
  const selectedVehicle = selectedDriver?.vehicles?.[0];
  const estBase = selectedVehicle ? distanceKm * selectedVehicle.consumption_kwh_per_km : 0;
  const estTotal = estBase * (1 + reservePct / 100);

  const createReqMut = useMutation({
    mutationFn: () => {
      if (!selectedDriver || !selectedVehicle) throw new Error("Select a driver with a vehicle.");
      const targetStation = stationId || selectedDriver.home_station_id || stations.data?.[0]?.id;
      return apiFetch<SwapRequest>("/requests", {
        method: "POST",
        body: JSON.stringify({
          driver_id: selectedDriver.id,
          vehicle_id: selectedVehicle.id,
          station_id: targetStation,
          distance_km: Number(distanceKm),
          reserve_pct: Number(reservePct),
          priority: Number(priority),
        }),
      });
    },
    onSuccess: (r) => {
      toast.success(`Swap request ${r.request_code} created (${r.required_energy_kwh.toFixed(2)} kWh estimated)`);
      setShowReqForm(false);
      qc.invalidateQueries({ queryKey: ["requests"] });
      qc.invalidateQueries({ queryKey: ["analytics"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Failed to create request"),
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    createReqMut.mutate();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="relative w-full sm:w-80">
          <Search className="h-4 w-4 text-[#64748B] absolute left-3 top-2.5" />
          <Input
            className="pl-9"
            placeholder="Search driver name, code, phone..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <Button onClick={() => setShowReqForm((v) => !v)}>
          <Plus className="h-4 w-4" />
          New Journey Request
        </Button>
      </div>

      {showReqForm && (
        <Card className="border-cyan-500/30">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Zap className="h-4 w-4 text-cyan-400" />
              Create Swap Request — Live Energy Estimator
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
              <div className="space-y-1.5">
                <label className="text-[11px] uppercase tracking-[0.06em] text-[#94A3B8]">Driver</label>
                <Select
                  value={selectedDriver?.id || ""}
                  onChange={(e) => setDriverId(e.target.value)}
                >
                  {(drivers.data ?? []).map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.full_name} ({d.vehicles[0]?.battery_format || "N/A"})
                    </option>
                  ))}
                </Select>
              </div>
              <div className="space-y-1.5">
                <label className="text-[11px] uppercase tracking-[0.06em] text-[#94A3B8]">Station</label>
                <Select
                  value={stationId || selectedDriver?.home_station_id || ""}
                  onChange={(e) => setStationId(e.target.value)}
                >
                  {(stations.data ?? []).map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.code} — {s.name}
                    </option>
                  ))}
                </Select>
              </div>
              <div className="space-y-1.5">
                <label className="text-[11px] uppercase tracking-[0.06em] text-[#94A3B8]">Distance (km)</label>
                <Input type="number" min={1} max={250} value={distanceKm} onChange={(e) => setDistanceKm(Number(e.target.value))} />
              </div>
              <div className="space-y-1.5">
                <label className="text-[11px] uppercase tracking-[0.06em] text-[#94A3B8]">Safety Reserve (%)</label>
                <Input type="number" min={0} max={60} value={reservePct} onChange={(e) => setReservePct(Number(e.target.value))} />
              </div>
              <div className="space-y-1.5">
                <label className="text-[11px] uppercase tracking-[0.06em] text-[#94A3B8]">Priority</label>
                <Select value={priority} onChange={(e) => setPriority(Number(e.target.value))}>
                  <option value={1}>1 — Low</option>
                  <option value={2}>2 — Normal</option>
                  <option value={3}>3 — High</option>
                  <option value={4}>4 — Urgent</option>
                </Select>
              </div>

              <div className="sm:col-span-2 lg:col-span-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-3 border-t border-slate-400/[0.10]">
                <div className="text-[12.5px] text-[#94A3B8]">
                  Physics estimate (labeled <span className="font-mono text-amber-300">is_estimate=true</span>):{" "}
                  <span className="font-mono text-[#E6EDF5]">{estBase.toFixed(2)} kWh</span> base +{" "}
                  <span className="font-mono text-[#E6EDF5]">{reservePct}%</span> reserve ={" "}
                  <span className="font-mono font-semibold text-cyan-300">{estTotal.toFixed(2)} kWh required</span>
                </div>
                <div className="flex gap-2">
                  <Button type="button" variant="ghost" onClick={() => setShowReqForm(false)}>
                    Cancel
                  </Button>
                  <Button type="submit" disabled={createReqMut.isPending}>
                    Submit Request
                  </Button>
                </div>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Driver Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {(drivers.data ?? []).map((d) => {
          const v = d.vehicles[0];
          return (
            <Card key={d.id} className="p-4 hover:border-slate-400/25 transition-colors">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="font-semibold text-[#E6EDF5]">{d.full_name}</p>
                  <p className="text-[11px] font-mono text-[#64748B]">
                    {d.driver_code} · {d.phone}
                  </p>
                </div>
                <StatusBadge status={d.status} />
              </div>
              {v && (
                <div className="mt-3 p-3 rounded-md bg-[#0B1018] border border-slate-400/[0.10] flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5 min-w-0">
                    <Truck className="h-4 w-4 text-cyan-400 shrink-0" />
                    <div className="min-w-0">
                      <p className="text-[12.5px] font-medium text-[#E6EDF5] truncate">{v.model_name}</p>
                      <p className="text-[11px] font-mono text-[#64748B]">{v.registration_no}</p>
                    </div>
                  </div>
                  <span className="px-2 py-0.5 rounded text-[11px] font-mono bg-cyan-500/10 border border-cyan-500/25 text-cyan-300 shrink-0">
                    {v.battery_format}
                  </span>
                </div>
              )}
              <div className="mt-3 flex items-center justify-between text-[11.5px] text-[#94A3B8]">
                <span>{d.home_station_name || "Roam"}</span>
                <span className="font-mono tabular-nums">
                  {d.total_swaps} swaps · {d.avg_daily_km.toFixed(0)} km/day
                </span>
              </div>
            </Card>
          );
        })}
      </div>

      {/* Recent Swap Requests */}
      <Card>
        <CardHeader>
          <CardTitle>Journey Requests ({requests.data?.length ?? 0})</CardTitle>
        </CardHeader>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[13px]">
            <thead>
              <tr className="border-b border-slate-400/[0.10] text-[11px] uppercase tracking-[0.06em] text-[#94A3B8]">
                <th className="px-5 py-3 font-medium">Request</th>
                <th className="px-4 py-3 font-medium">Driver</th>
                <th className="px-4 py-3 font-medium">Format</th>
                <th className="px-4 py-3 font-medium">Station</th>
                <th className="px-4 py-3 font-medium text-right">Distance</th>
                <th className="px-4 py-3 font-medium text-right">Required kWh</th>
                <th className="px-5 py-3 font-medium">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-400/[0.08]">
              {(requests.data ?? []).slice(0, 20).map((r) => (
                <tr key={r.id} className="hover:bg-[#151D2B]/60">
                  <td className="px-5 py-2.5 font-mono text-[12px] text-cyan-300">{r.request_code}</td>
                  <td className="px-4 py-2.5 text-[#E6EDF5]">{r.driver_name}</td>
                  <td className="px-4 py-2.5 font-mono text-[12px] text-[#94A3B8]">{r.battery_format}</td>
                  <td className="px-4 py-2.5 font-mono text-[12px] text-[#94A3B8]">{r.station_code}</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">{r.distance_km.toFixed(1)} km</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums text-cyan-300">
                    {r.required_energy_kwh.toFixed(2)} kWh
                  </td>
                  <td className="px-5 py-2.5">
                    <StatusBadge status={r.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
