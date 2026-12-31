import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatDateTime(iso?: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("en-IN", {
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatRelativeAge(seconds: number): string {
  if (seconds < 60) return `${seconds}s ago`;
  const m = Math.floor(seconds / 60);
  if (m < 60) return `${m}m ago`;
  const h = Math.floor(m / 60);
  return `${h}h ${m % 60}m ago`;
}

export function socColor(soc: number): string {
  if (soc >= 75) return "#10B981"; // emerald
  if (soc >= 50) return "#22D3EE"; // cyan
  if (soc >= 30) return "#F59E0B"; // amber
  return "#EF4444"; // red
}

export function sohColor(soh: number): string {
  if (soh >= 90) return "#10B981";
  if (soh >= 80) return "#14B8A6";
  if (soh >= 70) return "#F59E0B";
  return "#EF4444";
}
