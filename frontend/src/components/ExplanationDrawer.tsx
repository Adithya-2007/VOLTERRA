import { AnimatePresence, motion } from "framer-motion";
import { CheckCircle2, Info, ShieldAlert, X, XCircle, Zap } from "lucide-react";
import type { Allocation } from "@/types/api";
import { StatusBadge } from "@/components/ui/primitives";
import { BatteryBar } from "@/components/ui/BatteryVisuals";

export function ExplanationDrawer({
  allocation,
  onClose,
}: {
  allocation: Allocation | null;
  onClose: () => void;
}) {
  return (
    <AnimatePresence>
      {allocation && (
        <>
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.16 }}
            onClick={onClose}
            className="fixed inset-0 z-40 bg-black/60 backdrop-blur-[2px]"
          />
          <motion.aside
            role="dialog"
            aria-label="Allocation Explanation"
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ duration: 0.24, ease: [0.22, 1, 0.36, 1] }}
            className="fixed right-0 top-0 bottom-0 z-50 w-full max-w-xl bg-[#0D131D] border-l border-slate-400/20 flex flex-col shadow-2xl"
          >
            <div className="px-6 py-4 border-b border-slate-400/15 flex items-center justify-between gap-3">
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-sm font-semibold text-cyan-300">
                    {allocation.allocation_code}
                  </span>
                  <StatusBadge status={allocation.status} />
                </div>
                <p className="text-[12px] text-[#94A3B8] mt-0.5 truncate">
                  {allocation.driver_name} · {allocation.request_code} · {allocation.battery_format}
                </p>
              </div>
              <button
                onClick={onClose}
                aria-label="Close explanation drawer"
                className="h-8 w-8 rounded-md flex items-center justify-center text-slate-400 hover:text-white hover:bg-slate-800 cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto p-6 space-y-6">
              {/* Summary */}
              <div className="p-4 rounded-lg bg-[#121A27] border border-cyan-500/20">
                <div className="flex items-center gap-2 text-cyan-300 text-[11px] font-semibold uppercase tracking-[0.06em] mb-1.5">
                  <Zap className="h-3.5 w-3.5" />
                  Decision Summary
                </div>
                <p className="text-[13px] leading-relaxed text-[#E6EDF5]">
                  {allocation.explanation?.summary ||
                    allocation.unassigned_reason ||
                    "No detailed explanation recorded."}
                </p>
              </div>

              {/* Energy Assessment */}
              {allocation.explanation?.energy_assessment && (
                <div>
                  <h3 className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#94A3B8] mb-2.5">
                    Energy Requirement Check
                  </h3>
                  <div className="grid grid-cols-3 gap-3">
                    <div className="p-3 rounded-md bg-[#101620] border border-slate-400/12">
                      <p className="text-[11px] text-[#64748B]">Required</p>
                      <p className="font-mono text-base font-semibold text-[#E6EDF5] tabular-nums mt-0.5">
                        {allocation.required_energy_kwh.toFixed(2)} kWh
                      </p>
                    </div>
                    <div className="p-3 rounded-md bg-[#101620] border border-slate-400/12">
                      <p className="text-[11px] text-[#64748B]">Allocated Usable</p>
                      <p className="font-mono text-base font-semibold text-cyan-300 tabular-nums mt-0.5">
                        {allocation.allocated_usable_kwh != null
                          ? `${allocation.allocated_usable_kwh.toFixed(2)} kWh`
                          : "—"}
                      </p>
                    </div>
                    <div className="p-3 rounded-md bg-[#101620] border border-slate-400/12">
                      <p className="text-[11px] text-[#64748B]">Safety Margin</p>
                      <p className="font-mono text-base font-semibold text-emerald-300 tabular-nums mt-0.5">
                        {allocation.energy_surplus_kwh != null
                          ? `+${allocation.energy_surplus_kwh.toFixed(2)} kWh`
                          : "—"}
                      </p>
                    </div>
                  </div>
                </div>
              )}

              {/* Score Breakdown */}
              {allocation.explanation?.score_breakdown?.components && (
                <div>
                  <div className="flex items-center justify-between mb-2.5">
                    <h3 className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#94A3B8]">
                      Multi-Objective Score Breakdown
                    </h3>
                    <span className="font-mono text-xs font-semibold text-cyan-300 tabular-nums">
                      {allocation.explanation.score_breakdown.total_score} / 1000
                    </span>
                  </div>
                  <div className="space-y-2.5 p-4 rounded-lg bg-[#101620] border border-slate-400/12">
                    {Object.entries(allocation.explanation.score_breakdown.components).map(
                      ([k, val]) => (
                        <div key={k} className="space-y-1">
                          <div className="flex justify-between text-[12px]">
                            <span className="capitalize text-[#CBD5E1]">{k.replace("_", " ")}</span>
                            <span className="font-mono tabular-nums text-[#E6EDF5]">
                              {Number(val).toFixed(1)}
                            </span>
                          </div>
                          <div className="h-1.5 w-full rounded bg-slate-800 overflow-hidden">
                            <div
                              className="h-full rounded bg-cyan-400/85"
                              style={{ width: `${Math.min(100, Number(val))}%` }}
                            />
                          </div>
                        </div>
                      )
                    )}
                  </div>
                </div>
              )}

              {/* Health Impact */}
              {allocation.explanation?.health_impact && (
                <div className="p-3.5 rounded-lg bg-[#101620] border border-slate-400/12 flex gap-2.5">
                  <Info className="h-4 w-4 text-teal-400 shrink-0 mt-0.5" />
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-teal-300 mb-0.5">
                      Lifecycle &amp; Health Impact
                    </p>
                    <p className="text-[12.5px] text-[#CBD5E1] leading-relaxed">
                      {allocation.explanation.health_impact}
                    </p>
                  </div>
                </div>
              )}

              {/* Safety Gates */}
              {allocation.explanation?.eligibility_checks &&
                allocation.explanation.eligibility_checks.length > 0 && (
                  <div>
                    <h3 className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#94A3B8] mb-2.5">
                      Hard Safety Gates ({allocation.explanation.eligibility_checks.length}/7)
                    </h3>
                    <div className="divide-y divide-slate-400/10 rounded-lg border border-slate-400/12 bg-[#101620]">
                      {allocation.explanation.eligibility_checks.map((chk) => (
                        <div key={chk.gate} className="px-3.5 py-2.5 flex items-start gap-2.5">
                          {chk.passed ? (
                            <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
                          ) : (
                            <XCircle className="h-4 w-4 text-red-400 shrink-0 mt-0.5" />
                          )}
                          <div className="min-w-0 flex-1">
                            <div className="flex items-center justify-between gap-2">
                              <span className="text-[12.5px] font-medium text-[#E6EDF5]">
                                {chk.label}
                              </span>
                              <span className="font-mono text-[11px] text-[#94A3B8] tabular-nums">
                                {chk.actual}
                              </span>
                            </div>
                            <p className="text-[11.5px] text-[#64748B] mt-0.5">{chk.reason}</p>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

              {/* Alternatives Considered */}
              {allocation.explanation?.alternatives_considered &&
                allocation.explanation.alternatives_considered.length > 0 && (
                  <div>
                    <h3 className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#94A3B8] mb-2.5">
                      Alternatives Considered
                    </h3>
                    <div className="space-y-2">
                      {allocation.explanation.alternatives_considered.map((alt) => (
                        <div
                          key={alt.battery_id}
                          className="p-3 rounded-md bg-[#101620] border border-slate-400/12 flex items-center justify-between gap-3"
                        >
                          <div>
                            <div className="flex items-center gap-2">
                              <span className="font-mono text-[12.5px] font-semibold text-[#E6EDF5]">
                                {alt.battery_code}
                              </span>
                              <span className="text-[11px] text-[#64748B]">{alt.station_code}</span>
                            </div>
                            <div className="flex items-center gap-3 mt-1.5">
                              <BatteryBar value={alt.soc_pct} kind="soc" />
                              <span className="font-mono text-[11px] text-[#94A3B8]">
                                SOH {alt.soh_pct}% · +{alt.excess_kwh} kWh
                              </span>
                            </div>
                          </div>
                          <div className="text-right">
                            <p className="font-mono text-sm font-semibold text-teal-300 tabular-nums">
                              {alt.score}
                            </p>
                            <p className="text-[10px] text-[#64748B] uppercase">score</p>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

              {/* Rejected Candidates */}
              {allocation.explanation?.rejected_candidates &&
                allocation.explanation.rejected_candidates.length > 0 && (
                  <div>
                    <h3 className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#94A3B8] mb-2.5 flex items-center gap-1.5">
                      <ShieldAlert className="h-3.5 w-3.5 text-amber-400" />
                      Rejected Candidates (Safety Filtered)
                    </h3>
                    <div className="space-y-2">
                      {allocation.explanation.rejected_candidates.map((rej) => (
                        <div
                          key={rej.battery_id}
                          className="p-3 rounded-md bg-[#101620] border border-red-500/15"
                        >
                          <div className="flex items-center justify-between">
                            <span className="font-mono text-[12px] font-medium text-red-200">
                              {rej.battery_code}
                            </span>
                            <span className="text-[11px] text-[#64748B]">{rej.station_code}</span>
                          </div>
                          <p className="text-[11.5px] text-[#94A3B8] mt-1 leading-snug">
                            {rej.reason}
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
            </div>
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );
}
