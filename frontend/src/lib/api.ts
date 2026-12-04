import type {
  District,
  GymDetail,
  GymSummary,
  MapPoint,
  SeoIndex,
  SearchResponse,
  Sport,
  SportCategory,
  WeeklyResponse,
} from "./types";

const API_URL = process.env.API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

type Query = Record<string, string | number | boolean | string[] | undefined | null>;

export function toQueryString(query: Query = {}): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value === undefined || value === null || value === "" || value === false) continue;
    if (Array.isArray(value)) {
      if (value.length) params.set(key, value.join(","));
    } else {
      params.set(key, String(value));
    }
  }
  const s = params.toString();
  return s ? `?${s}` : "";
}

/** Server-side fetch against the FastAPI backend (Server Components). */
async function get<T>(path: string, query?: Query, revalidate = 300): Promise<T> {
  const res = await fetch(`${API_URL}/api/v1${path}${toQueryString(query)}`, {
    next: { revalidate },
    headers: { Accept: "application/json" },
  });
  if (!res.ok) throw new ApiError(res.status, `${res.status} ${path}`);
  return res.json() as Promise<T>;
}

export const api = {
  sports: () => get<SportCategory[]>("/sports", undefined, 3600),
  /** Resolve free text / synonyms ("thai box") to a canonical sport slug, or null. */
  resolveSport: async (q: string) => {
    try {
      return (await get<Sport>("/sports/resolve", { q }, 3600)).slug;
    } catch {
      return null;
    }
  },
  sport: (slug: string) => get<Sport>(`/sports/${encodeURIComponent(slug)}`, undefined, 3600),
  districts: () => get<District[]>("/districts", undefined, 86400),
  gyms: (query?: Query) => get<GymSummary[]>("/gyms", query),
  seoIndex: () => get<SeoIndex>("/seo/index", undefined, 3600),
  mapPoints: () => get<MapPoint[]>("/map/gyms"),
  gym: (slug: string) => get<GymDetail>(`/gyms/${encodeURIComponent(slug)}`),
  classes: (query?: Query) => get<SearchResponse>("/classes", query, 60),
  weekly: (query?: Query) => get<WeeklyResponse>("/schedules/weekly", query, 60),
};
