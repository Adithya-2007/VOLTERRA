import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { CheckCircle2, Search, ShieldCheck, XCircle } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import type { Allocation } from "@/types/api";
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
import { ExplanationDrawer } from "@/components/ExplanationDrawer";
import { formatDateTime } from "@/lib/utils";

export function AllocationHistoryPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const canAct = user?.role === "admin" || user?.role === "operator";

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [selected, setSelected] = useState<Allocation | null>(null);

  const allocs = useQuery({
    queryKey: ["allocations", statusFilter, search],
    queryFn: () => {
      const p = new URLSearchParams();
      if (statusFilter) p.set("status", statusFilter);
      if (search) p.set("search", search);
      return apiFetch<Allocation[]>(`/allocations?${p.toString()}`);
    },
  });

  const actionMut = useMutation({
    mutationFn: ({ id, action }: { id: string; action: "confirm" | "complete" | "cancel" }) =>
      apiFetch<Allocation>(`/allocations/${id}/${action}`, { method: "POST" }),
    onSuccess: (updated, vars) => {
      toast.success(`Allocation ${updated.allocation_code} ${vars.action}ed`);
      qc.invalidateQueries({ queryKey: ["allocations"] });
      qc.invalidateQueries({ queryKey: ["analytics"] });
      qc.invalidateQueries({ queryKey: ["batteries"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Action failed"),
  });

  return (
    <div className="space-y-5">
      <Card className="p-4">
        <div className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="h-4 w-4 text-[#64748B] absolute left-3 top-2.5" />
            <Input
              className="pl-9"
              placeholder="Search allocation ID, driver, battery, request..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <Select className="sm:w-52" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            <option value="proposed">Proposed</option>
            <option value="confirmed">Confirmed</option>
            <option value="completed">Completed</option>
            <option value="unassigned">Unassigned</option>
            <option value="cancelled">Cancelled</option>
          </Select>
        </div>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Allocation Records ({allocs.data?.length ?? 0})</CardTitle>
        </CardHeader>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[13px]">
            <thead>
              <tr className="border-b border-slate-400/[0.10] text-[11px] uppercase tracking-[0.06em] text-[#94A3B8]">
                <th className="px-5 py-3 font-medium">Allocation</th>
                <th className="px-4 py-3 font-medium">Driver / Request</th>
                <th className="px-4 py-3 font-medium">Battery</th>
                <th className="px-4 py-3 font-medium">Strategy</th>
                <th className="px-4 py-3 font-medium text-right">Score</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Timestamp</th>
                <th className="px-5 py-3 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-400/[0.08]">
              {(allocs.data ?? []).map((a) => (
                <tr key={a.id} className="hover:bg-[#151D2B]/60">
                  <td className="px-5 py-2.5 font-mono text-[12px] text-cyan-300">{a.allocation_code}</td>
                  <td className="px-4 py-2.5">
                    <p className="text-[#E6EDF5] font-medium">{a.driver_name}</p>
                    <p className="text-[11px] font-mono text-[#64748B]">{a.request_code}</p>
                  </td>
                  <td className="px-4 py-2.5 font-mono text-[12px] text-[#CBD5E1]">
                    {a.battery_code || "—"}
                  </td>
                  <td className="px-4 py-2.5 text-[12px] text-[#94A3B8] capitalize">
                    {a.strategy.replace("_", " ")}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[#E6EDF5]">
                    {a.score != null ? a.score.toFixed(0) : "—"}
                  </td>
                  <td className="px-4 py-2.5">
                    <StatusBadge status={a.status} />
                  </td>
                  <td className="px-4 py-2.5 font-mono text-[11px] text-[#64748B]">
                    {formatDateTime(a.created_at)}
                  </td>
                  <td className="px-5 py-2.5 text-right">
                    <div className="inline-flex items-center gap-1">
                      <Button variant="ghost" size="sm" onClick={() => setSelected(a)}>
                        <ShieldCheck className="h-3.5 w-3.5 text-cyan-400" />
                      </Button>
                      {canAct && a.status === "proposed" && (
                        <>
                          <Button
                            variant="success"
                            size="sm"
                            onClick={() => actionMut.mutate({ id: a.id, action: "confirm" })}
                            title="Confirm allocation"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                          </Button>
                          <Button
                            variant="danger"
                            size="sm"
                            onClick={() => actionMut.mutate({ id: a.id, action: "cancel" })}
                            title="Cancel allocation"
                          >
                            <XCircle className="h-3.5 w-3.5" />
                          </Button>
                        </>
                      )}
                      {canAct && a.status === "confirmed" && (
                        <Button
                          variant="success"
                          size="sm"
                          onClick={() => actionMut.mutate({ id: a.id, action: "complete" })}
                        >
                          Complete
                        </Button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <ExplanationDrawer allocation={selected} onClose={() => setSelected(null)} />
    </div>
  );
}
