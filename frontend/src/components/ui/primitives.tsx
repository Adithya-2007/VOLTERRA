import React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

/* ---- Button ---- */
const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-[13px] font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400/70 focus-visible:ring-offset-2 focus-visible:ring-offset-[#080C12] disabled:pointer-events-none disabled:opacity-45 cursor-pointer",
  {
    variants: {
      variant: {
        primary: "bg-cyan-400 text-[#041219] hover:bg-cyan-300 font-semibold",
        secondary:
          "bg-[#151D2B] text-[#E6EDF5] border border-slate-400/20 hover:bg-[#1A2435] hover:border-slate-400/35",
        ghost: "text-[#94A3B8] hover:text-[#E6EDF5] hover:bg-[#151D2B]",
        danger:
          "bg-red-500/15 text-red-300 border border-red-500/30 hover:bg-red-500/25",
        success:
          "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 hover:bg-emerald-500/25",
      },
      size: {
        sm: "h-8 px-3 text-xs",
        md: "h-9 px-4",
        lg: "h-10 px-5 text-sm",
        icon: "h-8 w-8",
      },
    },
    defaultVariants: {
      variant: "primary",
      size: "md",
    },
  }
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

export function Button({ className, variant, size, ...props }: ButtonProps) {
  return <button className={cn(buttonVariants({ variant, size }), className)} {...props} />;
}

/* ---- Card ---- */
export function Card({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "rounded-lg bg-[#101620] border border-slate-400/[0.12]",
        className
      )}
      {...props}
    />
  );
}

export function CardHeader({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("px-5 py-4 border-b border-slate-400/[0.10] flex items-center justify-between gap-3", className)} {...props} />;
}

export function CardTitle({ className, ...props }: React.HTMLAttributes<HTMLHeadingElement>) {
  return <h2 className={cn("text-[14px] font-semibold tracking-[-0.01em] text-[#E6EDF5]", className)} {...props} />;
}

export function CardContent({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("p-5", className)} {...props} />;
}

/* ---- Status Badge ---- */
const STATUS_MAP: Record<string, { dot: string; bg: string; text: string; label?: string }> = {
  available: { dot: "bg-emerald-400", bg: "bg-emerald-500/10 border-emerald-500/25", text: "text-emerald-300" },
  operational: { dot: "bg-emerald-400", bg: "bg-emerald-500/10 border-emerald-500/25", text: "text-emerald-300" },
  completed: { dot: "bg-emerald-400", bg: "bg-emerald-500/10 border-emerald-500/25", text: "text-emerald-300" },
  confirmed: { dot: "bg-cyan-400", bg: "bg-cyan-500/10 border-cyan-500/25", text: "text-cyan-300" },
  proposed: { dot: "bg-sky-400", bg: "bg-sky-500/10 border-sky-500/25", text: "text-sky-300" },
  allocated: { dot: "bg-sky-400", bg: "bg-sky-500/10 border-sky-500/25", text: "text-sky-300" },
  reserved: { dot: "bg-cyan-400", bg: "bg-cyan-500/10 border-cyan-500/25", text: "text-cyan-300" },
  in_use: { dot: "bg-teal-400", bg: "bg-teal-500/10 border-teal-500/25", text: "text-teal-300", label: "in use" },
  charging: { dot: "bg-sky-400", bg: "bg-sky-500/10 border-sky-500/25", text: "text-sky-300" },
  pending: { dot: "bg-amber-400", bg: "bg-amber-500/10 border-amber-500/25", text: "text-amber-300" },
  degraded: { dot: "bg-amber-400", bg: "bg-amber-500/10 border-amber-500/25", text: "text-amber-300" },
  maintenance: { dot: "bg-amber-400", bg: "bg-amber-500/10 border-amber-500/25", text: "text-amber-300" },
  running: { dot: "bg-cyan-400", bg: "bg-cyan-500/10 border-cyan-500/25", text: "text-cyan-300" },
  created: { dot: "bg-slate-400", bg: "bg-slate-500/10 border-slate-500/25", text: "text-slate-300" },
  faulty: { dot: "bg-red-400", bg: "bg-red-500/10 border-red-500/25", text: "text-red-300" },
  unassigned: { dot: "bg-red-400", bg: "bg-red-500/10 border-red-500/25", text: "text-red-300" },
  cancelled: { dot: "bg-slate-400", bg: "bg-slate-500/10 border-slate-500/25", text: "text-slate-400" },
  failed: { dot: "bg-red-400", bg: "bg-red-500/10 border-red-500/25", text: "text-red-300" },
  offline: { dot: "bg-red-400", bg: "bg-red-500/10 border-red-500/25", text: "text-red-300" },
  active: { dot: "bg-emerald-400", bg: "bg-emerald-500/10 border-emerald-500/25", text: "text-emerald-300" },
};

export function StatusBadge({ status, className }: { status: string; className?: string }) {
  const key = status.toLowerCase();
  const st = STATUS_MAP[key] || {
    dot: "bg-slate-400",
    bg: "bg-slate-500/10 border-slate-500/25",
    text: "text-slate-300",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-[11px] font-medium border capitalize whitespace-nowrap",
        st.bg,
        st.text,
        className
      )}
    >
      <span className={cn("h-1.5 w-1.5 rounded-full shrink-0", st.dot)} />
      {st.label || key.replace("_", " ")}
    </span>
  );
}

/* ---- Input / Select ---- */
export function Input({ className, ...props }: React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={cn(
        "h-9 w-full rounded-md bg-[#0B1018] border border-slate-400/20 px-3 text-[13px] text-[#E6EDF5] placeholder:text-[#64748B] transition-colors focus:outline-none focus:border-cyan-400/70 focus:ring-1 focus:ring-cyan-400/40",
        className
      )}
      {...props}
    />
  );
}

export function Select({ className, ...props }: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      className={cn(
        "h-9 w-full rounded-md bg-[#0B1018] border border-slate-400/20 px-3 text-[13px] text-[#E6EDF5] transition-colors focus:outline-none focus:border-cyan-400/70 focus:ring-1 focus:ring-cyan-400/40",
        className
      )}
      {...props}
    />
  );
}

/* ---- Skeleton ---- */
export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-md bg-slate-700/30", className)} />;
}

/* ---- KPI Card ---- */
export function KpiCard({
  label,
  value,
  sublabel,
  icon: Icon,
  accent = "default",
}: {
  label: string;
  value: string | number;
  sublabel?: string;
  icon: React.ComponentType<{ className?: string }>;
  accent?: "default" | "cyan" | "emerald" | "amber" | "red";
}) {
  const iconColors = {
    default: "text-slate-400 bg-slate-500/10 border-slate-400/15",
    cyan: "text-cyan-400 bg-cyan-500/10 border-cyan-500/20",
    emerald: "text-emerald-400 bg-emerald-500/10 border-emerald-500/20",
    amber: "text-amber-400 bg-amber-500/10 border-amber-500/20",
    red: "text-red-400 bg-red-500/10 border-red-500/20",
  }[accent];

  return (
    <Card className="p-4 hover:border-slate-400/25 transition-colors">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[11px] font-medium uppercase tracking-[0.06em] text-[#94A3B8] truncate">
            {label}
          </p>
          <p className="mt-2 text-[28px] leading-none font-semibold tracking-[-0.03em] text-[#E6EDF5] font-mono tabular-nums">
            {value}
          </p>
          {sublabel && (
            <p className="mt-2 text-[12px] text-[#64748B] truncate">{sublabel}</p>
          )}
        </div>
        <div className={cn("h-9 w-9 rounded-md border flex items-center justify-center shrink-0", iconColors)}>
          <Icon className="h-4 w-4" />
        </div>
      </div>
    </Card>
  );
}

/* ---- Empty State ---- */
export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
}: {
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center py-12 px-6 text-center">
      <div className="h-11 w-11 rounded-lg bg-[#151D2B] border border-slate-400/15 flex items-center justify-center text-slate-400 mb-3">
        <Icon className="h-5 w-5" />
      </div>
      <h3 className="text-sm font-semibold text-[#E6EDF5]">{title}</h3>
      <p className="mt-1 text-[13px] text-[#94A3B8] max-w-md">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
