import type { MetadataRoute } from "next";
import { api } from "@/lib/api";

const LOCALES = ["hu", "en"] as const;
// Rendered per request (the API call itself is cached for an hour): at build time the
// API is usually not reachable, and a sitemap baked then would stay empty.
export const dynamic = "force-dynamic";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const site = (process.env.SITE_URL ?? "http://localhost:3000").replace(/\/$/, "");
  const entry = (path: string, opts: Partial<MetadataRoute.Sitemap[number]> = {}) =>
    LOCALES.map((l) => ({
      url: `${site}/${l}${path}`,
      alternates: { languages: Object.fromEntries(LOCALES.map((x) => [x, `${site}/${x}${path}`])) },
      ...opts,
    }));

  let index;
  try {
    index = await api.seoIndex();
  } catch {
    // API down at request time: still serve the static part.
    index = { landing_pages: [], gyms: [], sports: [] };
  }
  const withContent = new Set(index.landing_pages.filter((p) => !p.district).map((p) => p.sport));
  return [
    ...entry("", { changeFrequency: "daily", priority: 1 }),
    ...["/training", "/schedule", "/gyms", "/map", "/sports", "/planner"].flatMap((p) =>
      entry(p, { changeFrequency: "daily", priority: 0.8 }),
    ),
    ...[...withContent].flatMap((s) => entry(`/sports/${s}`, { changeFrequency: "daily", priority: 0.8 })),
    ...index.landing_pages
      .filter((p) => p.district)
      .flatMap((p) => entry(`/budapest/${p.sport}/${p.district}`, { changeFrequency: "daily", priority: 0.6 })),
    ...index.gyms.flatMap((g) =>
      entry(`/gyms/${g.slug}`, { changeFrequency: "weekly", priority: 0.7, lastModified: g.updated_at ?? undefined }),
    ),
  ];
}
