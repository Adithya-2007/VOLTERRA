import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Building2, MapPin } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { Battery, StationSummary } from "@/types/api";
import { Card, CardHeader, CardTitle, StatusBadge } from "@/components/ui/primitives";
import { BatteryBar } from "@/components/ui/BatteryVisuals";

export function StationInventoryPage() {
  const [selectedStationId, setSelectedStationId] = useState<string | null>(null);

  const stations = useQuery({
    queryKey: ["stations"],
    queryFn: () => apiFetch<StationSummary[]>("/stations"),
  });

  const activeId = selectedStationId || stations.data?.[0]?.id || null;

  const inventory = useQuery({
    queryKey: ["station-inventory", activeId],
    enabled: !!activeId,
    queryFn: () =>
      apiFetch<{ station: StationSummary; batteries: Battery[] }>(
        `/stations/${activeId}/inventory`
      ),
  });

  return (
    <div className="space-y-6">
      {/* Station Selector Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4">
        {(stations.data ?? []).map((st) => {
          const isSel = activeId === st.id;
          const fillPct = Math.min(100, Math.round((st.total_batteries / st.capacity_slots) * 100));
          return (
            <button
              key={st.id}
              onClick={() => setSelectedStationId(st.id)}
              className={`text-left p-4 rounded-lg border transition-colors cursor-pointer ${
                isSel
                  ? "bg-[#121D2B] border-cyan-400/60"
                  : "bg-[#101620] border-slate-400/[0.12] hover:border-slate-400/30"
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="h-7 w-7 rounded bg-cyan-500/10 border border-cyan-500/20 flex items-center justify-center text-cyan-300">
                  <Building2 className="h-3.5 w-3.5" />
                </div>
                <StatusBadge status={st.status} />
              </div>
              <p className="mt-3 font-semibold text-[14px] text-[#E6EDF5] truncate">{st.name}</p>
              <p className="text-[11px] font-mono text-[#64748B] flex items-center gap-1 mt-0.5">
                <MapPin className="h-3 w-3" /> {st.code} · {st.city}
              </p>
              <div className="mt-3 space-y-1.5">
                <div className="flex justify-between text-[11px] font-mono tabular-nums">
                  <span className="text-[#94A3B8]">Slots</span>
                  <span className="text-[#E6EDF5]">
                    {st.total_batteries}/{st.capacity_slots} ({fillPct}%)
                  </span>
                </div>
                <div className="h-1.5 w-full rounded bg-slate-800 overflow-hidden">
                  <div className="h-full bg-cyan-400/80 rounded" style={{ width: `${fillPct}%` }} />
                </div>
                <div className="flex justify-between text-[11px] text-[#94A3B8] pt-1">
                  <span className="text-emerald-300 font-mono">{st.available_batteries} ready</span>
                  <span className="text-amber-300 font-mono">{st.pending_requests} req</span>
                </div>
              </div>
            </button>
          );
        })}
      </div>

      {/* Selected Station Inventory Table */}
      {inventory.data && (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>
                {inventory.data.station.name} — Bay Inventory ({inventory.data.batteries.length} packs)
              </CardTitle>
              <p className="text-[12px] text-[#64748B] mt-0.5">
                {inventory.data.station.address} · Lat {inventory.data.station.latitude.toFixed(4)}, Lng{" "}
                {inventory.data.station.longitude.toFixed(4)}
              </p>
            </div>
            <StatusBadge status={inventory.data.station.status} />
          </CardHeader>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <thead>
                <tr className="border-b border-slate-400/[0.10] text-[11px] uppercase tracking-[0.06em] text-[#94A3B8]">
                  <th className="px-5 py-3 font-medium">Slot</th>
                  <th className="px-4 py-3 font-medium">Battery</th>
                  <th className="px-4 py-3 font-medium">Format</th>
                  <th className="px-4 py-3 font-medium">SOC</th>
                  <th className="px-4 py-3 font-medium">SOH</th>
                  <th className="px-4 py-3 font-medium text-right">Usable kWh</th>
                  <th className="px-4 py-3 font-medium text-right">Temp</th>
                  <th className="px-5 py-3 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-400/[0.08]">
                {inventory.data.batteries.map((b) => (
                  <tr key={b.id} className="hover:bg-[#151D2B]/60">
                    <td className="px-5 py-2.5 font-mono text-[12px] text-[#64748B]">
                      #{b.slot_number ?? "—"}
                    </td>
                    <td className="px-4 py-2.5 font-mono font-semibold text-[#E6EDF5]">
                      {b.battery_code}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[12px] text-[#94A3B8]">
                      {b.battery_format}
                    </td>
                    <td className="px-4 py-2.5">
                      <BatteryBar value={b.soc_pct} kind="soc" />
                    </td>
                    <td className="px-4 py-2.5">
                      <BatteryBar value={b.soh_pct} kind="soh" />
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums text-cyan-300">
                      {b.usable_capacity_kwh.toFixed(2)}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[#CBD5E1]">
                      {b.temperature_c.toFixed(1)}°C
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
      )}
    </div>
  );
}
