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

/** Black or white text, whichever is more readable on the given background (WCAG). */
export function textOn(hex: string): "#ffffff" | "#0b0d10" {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex);
  if (!m) return "#ffffff";
  const [r, g, b] = [0, 2, 4].map((i) => {
    const c = parseInt(m[1].slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  const L = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  const vsWhite = 1.05 / (L + 0.05);
  const vsBlack = (L + 0.05) / (0.0044 + 0.05);
  return vsWhite >= vsBlack ? "#ffffff" : "#0b0d10";
}
