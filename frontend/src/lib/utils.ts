import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  const idx = Math.min(units.length - 1, Math.floor(Math.log(bytes) / Math.log(1024)));
  const val = bytes / 1024 ** idx;
  return `${val >= 100 ? val.toFixed(0) : val.toFixed(1)} ${units[idx]}`;
}

export function formatDuration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds)) return "--:--";
  const total = Math.max(0, seconds);
  const mins = Math.floor(total / 60);
  const secs = total - mins * 60;
  return `${String(mins).padStart(2, "0")}:${secs < 10 ? "0" : ""}${secs.toFixed(1)}`;
}

export function validateTrimRange(
  start: number,
  end: number,
  maxDuration?: number | null
): string | null {
  if (!Number.isFinite(start) || !Number.isFinite(end)) {
    return "Start and end timestamps must be valid numbers.";
  }
  if (start < 0) return "Start timestamp cannot be negative.";
  if (end <= start) return "End timestamp must be greater than start timestamp.";
  if (maxDuration !== null && maxDuration !== undefined && end > maxDuration + 0.25) {
    return `End timestamp (${end.toFixed(1)}s) exceeds source duration (${maxDuration.toFixed(1)}s).`;
  }
  return null;
}
