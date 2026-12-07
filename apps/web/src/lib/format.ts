import { TIME_ZONE } from "./site";

const WOCHENTAG_KURZ = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"];

/** "2026-12-12" → Date um 12:00 UTC (kein Verrutschen über Zeitzonen) */
export function parseIsoDate(iso: string): Date {
  return new Date(`${iso}T12:00:00Z`);
}

export function isIsoDate(s: string | undefined): s is string {
  return !!s && /^\d{4}-\d{2}-\d{2}$/.test(s) && !Number.isNaN(parseIsoDate(s).getTime());
}

export function isClock(s: string | undefined): s is string {
  return !!s && /^([01]\d|2[0-3]):[0-5]\d$/.test(s);
}

/** "Sa, 12.12.2026" */
export function formatDateLong(iso: string): string {
  const d = parseIsoDate(iso);
  const dd = String(d.getUTCDate()).padStart(2, "0");
  const mm = String(d.getUTCMonth() + 1).padStart(2, "0");
  return `${WOCHENTAG_KURZ[d.getUTCDay()]}, ${dd}.${mm}.${d.getUTCFullYear()}`;
}

/** "12.12." */
export function formatDateShort(iso: string): string {
  const d = parseIsoDate(iso);
  return `${String(d.getUTCDate()).padStart(2, "0")}.${String(d.getUTCMonth() + 1).padStart(2, "0")}.`;
}

export function weekdayShort(iso: string): string {
  return WOCHENTAG_KURZ[parseIsoDate(iso).getUTCDay()];
}

export function addDays(iso: string, days: number): string {
  const d = parseIsoDate(iso);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

/** Heute und jetzt in Berlin, als "YYYY-MM-DD" und "HH:MM" */
export function nowInBerlin(now: Date): { date: string; time: string } {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: TIME_ZONE,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(now);
  const get = (t: string) => parts.find((p) => p.type === t)?.value ?? "";
  return { date: `${get("year")}-${get("month")}-${get("day")}`, time: `${get("hour")}:${get("minute")}` };
}

/** 0.5654 → "57 %" (unter 1 % als "< 1 %") */
export function pct(p: number): string {
  if (p > 0 && p < 0.005) return "< 1 %";
  return `${Math.round(p * 100)} %`;
}

export function clockMinutes(hhmm: string): number {
  const [h, m] = hhmm.split(":").map(Number);
  return h * 60 + m;
}

/** Fahrzeit aus Abfahrt und Ankunft, auch über Mitternacht */
export function minutesBetween(dep: string, arr: string): number {
  return (clockMinutes(arr) - clockMinutes(dep) + 1440) % 1440;
}

/** 144 → "2 h 24 Min." */
export function duration(minutes: number): string {
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (h === 0) return `${m} Min.`;
  return `${h} h ${String(m).padStart(2, "0")} Min.`;
}

export function deNumber(n: number, digits = 0): string {
  return n.toLocaleString("de-DE", { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

export function first(v: string | string[] | undefined): string | undefined {
  return Array.isArray(v) ? v[0] : v;
}
