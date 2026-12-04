import type { SportRef } from "./types";

export type AppLocale = "hu" | "en";

/** "18:00:00" -> "18:00" */
export function hhmm(time: string): string {
  return time.slice(0, 5);
}

export function timeRange(start: string, end: string): string {
  return `${hhmm(start)}–${hhmm(end)}`;
}

export function sportName(sport: SportRef, locale: AppLocale): string {
  return locale === "hu" ? sport.name_hu : sport.name_en;
}

/** Pick `description_en` / `description_hu` etc., falling back to Hungarian. */
export function localized(obj: object, field: string, locale: AppLocale): string {
  const o = obj as Record<string, unknown>;
  return ((o[`${field}_${locale}`] ?? o[`${field}_hu`]) as string | null) ?? "";
}

export function formatHuf(value: string | number, locale: AppLocale): string {
  const n = typeof value === "string" ? Number(value) : value;
  return new Intl.NumberFormat(locale === "hu" ? "hu-HU" : "en-GB", {
    style: "currency",
    currency: "HUF",
    maximumFractionDigits: 0,
  }).format(n);
}

export function formatDate(iso: string, locale: AppLocale): string {
  const [y, m, d] = iso.split("-").map(Number);
  return new Intl.DateTimeFormat(locale === "hu" ? "hu-HU" : "en-GB", {
    weekday: "long",
    month: "long",
    day: "numeric",
    timeZone: "UTC",
  }).format(new Date(Date.UTC(y, m - 1, d)));
}

/** Today's date and wall-clock time in Budapest, independent of server timezone. */
export function budapestNow(now: Date = new Date()): { date: string; time: string } {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Europe/Budapest",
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

export function addDays(iso: string, days: number): string {
  const [y, m, d] = iso.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + days));
  return dt.toISOString().slice(0, 10);
}
