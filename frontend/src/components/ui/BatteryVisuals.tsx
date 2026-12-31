import { cn, socColor, sohColor } from "@/lib/utils";

/** Precision SVG circular gauge for battery SOC or SOH. */
export function ProgressRing({
  value,
  label,
  size = 64,
  stroke = 5,
  color,
}: {
  value: number;
  label?: string;
  size?: number;
  stroke?: number;
  color?: string;
}) {
  const clamped = Math.max(0, Math.min(100, value));
  const r = (size - stroke) / 2;
  const circ = 2 * Math.PI * r;
  const offset = circ - (clamped / 100) * circ;
  const strokeColor = color || socColor(clamped);

  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke="rgba(148,163,184,0.14)"
          strokeWidth={stroke}
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={strokeColor}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={circ}
          strokeDashoffset={offset}
          className="transition-all duration-500 ease-out"
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center leading-none">
        <span className="font-mono text-[13px] font-semibold tabular-nums text-[#E6EDF5]">
          {Math.round(clamped)}%
        </span>
        {label && (
          <span className="text-[9px] uppercase tracking-wider text-[#64748B] mt-0.5">{label}</span>
        )}
      </div>
    </div>
  );
}

/** Compact segmented charge bar for dense inventory & allocation tables. */
export function BatteryBar({
  value,
  kind = "soc",
  className,
}: {
  value: number;
  kind?: "soc" | "soh";
  className?: string;
}) {
  const clamped = Math.max(0, Math.min(100, value));
  const color = kind === "soc" ? socColor(clamped) : sohColor(clamped);
  return (
    <div className={cn("flex items-center gap-2", className)}>
      <div className="h-2 w-20 rounded-sm bg-slate-800/90 overflow-hidden border border-slate-400/10">
        <div
          className="h-full rounded-sm transition-all duration-500 ease-out"
          style={{ width: `${clamped}%`, backgroundColor: color }}
        />
      </div>
      <span className="font-mono text-[12px] tabular-nums text-[#E6EDF5] w-10 text-right">
        {clamped.toFixed(0)}%
      </span>
    </div>
  );
}
