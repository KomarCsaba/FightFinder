/** Training search filters <-> URL query (shareable links, e.g.
 *  /hu/training?sports=kickbox,muay-thai&day=tuesday&start_after=17:00&level=beginner). */

export const WEEKDAY_KEYS = [
  "monday",
  "tuesday",
  "wednesday",
  "thursday",
  "friday",
  "saturday",
  "sunday",
] as const;

export const LEVELS = ["beginner", "intermediate", "advanced", "competitor"] as const;
export const SORTS = ["start", "travel", "price"] as const;

export interface TrainingFilters {
  sports: string[];
  day?: (typeof WEEKDAY_KEYS)[number];
  start_after?: string;
  end_before?: string;
  level?: (typeof LEVELS)[number];
  district?: string;
  language?: string;
  trial?: boolean;
  free_trial?: boolean;
  gear_rental?: boolean;
  verified_only?: boolean;
  max_price?: number;
  lat?: number;
  lng?: number;
  max_travel_minutes?: number;
  sort: (typeof SORTS)[number];
}

type Raw = Record<string, string | string[] | undefined>;

const first = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);
const TIME = /^([01]\d|2[0-3]):[0-5]\d$/;

function num(v: string | undefined, min: number, max: number): number | undefined {
  if (v === undefined || v.trim() === "") return undefined;
  const n = Number(v);
  return Number.isFinite(n) && n >= min && n <= max ? n : undefined;
}

function oneOf<T extends readonly string[]>(v: string | undefined, values: T): T[number] | undefined {
  return v && (values as readonly string[]).includes(v) ? (v as T[number]) : undefined;
}

export function parseFilters(raw: Raw): TrainingFilters {
  const sports = ([] as string[])
    .concat(raw.sports ?? [])
    .flatMap((s) => s.split(","))
    .map((s) => s.trim())
    .filter(Boolean)
    .slice(0, 10);
  const time = (v: string | undefined) => (v && TIME.test(v) ? v : undefined);
  const lat = num(first(raw.lat), -90, 90);
  const lng = num(first(raw.lng), -180, 180);
  const hasOrigin = lat !== undefined && lng !== undefined;
  return {
    sports,
    day: oneOf(first(raw.day), WEEKDAY_KEYS),
    start_after: time(first(raw.start_after)),
    end_before: time(first(raw.end_before)),
    level: oneOf(first(raw.level), LEVELS),
    district: first(raw.district) || undefined,
    language: oneOf(first(raw.language), ["hu", "en"] as const),
    trial: first(raw.trial) === "true" || undefined,
    free_trial: first(raw.free_trial) === "true" || undefined,
    gear_rental: first(raw.gear_rental) === "true" || undefined,
    verified_only: first(raw.verified_only) === "true" || undefined,
    max_price: num(first(raw.max_price), 0, 1_000_000),
    lat: hasOrigin ? lat : undefined,
    lng: hasOrigin ? lng : undefined,
    max_travel_minutes: hasOrigin ? num(first(raw.max_travel_minutes), 1, 240) : undefined,
    sort: oneOf(first(raw.sort), SORTS) ?? "start",
  };
}

/** Query object for the backend /classes endpoint. */
export function toApiQuery(f: TrainingFilters, dateFrom: string, dateTo: string) {
  return {
    sports: f.sports,
    day: f.day,
    start_after: f.start_after,
    end_before: f.end_before,
    level: f.level,
    district: f.district,
    language: f.language,
    trial: f.trial,
    free_trial: f.free_trial,
    gear_rental: f.gear_rental,
    verified_only: f.verified_only,
    max_price: f.max_price,
    lat: f.lat,
    lng: f.lng,
    max_travel_minutes: f.max_travel_minutes,
    sort: f.sort === "start" ? undefined : f.sort,
    date_from: dateFrom,
    date_to: dateTo,
    limit: 200,
  };
}
