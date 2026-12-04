import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { MapPin } from "lucide-react";
import { Link } from "@/i18n/routing";
import { api } from "@/lib/api";
import { type AppLocale, sportName, textOn } from "@/lib/format";

type Props = { params: Promise<{ locale: AppLocale }>; searchParams: Promise<{ q?: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { locale } = await params;
  return { title: (await getTranslations({ locale, namespace: "gyms" }))("title") };
}

export default async function GymsPage({ params, searchParams }: Props) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("gyms");
  const { q } = await searchParams;
  const gyms = await api.gyms({ q: q?.slice(0, 100) });
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="font-display text-4xl font-bold uppercase">{t("title")}</h1>
        <div className="flex items-center gap-3">
        <Link href="/map" className="inline-flex items-center gap-1 rounded-md border border-border px-3 py-2 text-sm">
          <MapPin size={14} aria-hidden /> {t("showMap")}
        </Link>
        <form role="search">
          <input
            name="q"
            defaultValue={q}
            aria-label={t("searchPlaceholder")}
            placeholder={t("searchPlaceholder")}
            className="rounded-md border border-border bg-surface px-3 py-2 text-sm"
          />
        </form>
        </div>
      </div>
      <ul className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {gyms.map((g) => (
          <li key={g.slug} className="rounded-lg border border-border bg-surface p-4">
            <Link href={`/gyms/${g.slug}`} className="font-display text-2xl font-bold hover:text-accent">
              {g.name}
            </Link>
            <ul className="mt-2 space-y-1 text-sm text-muted">
              {g.locations.map((l) => (
                <li key={l.slug} className="flex items-start gap-1">
                  <MapPin size={14} aria-hidden className="mt-0.5 shrink-0" />
                  <span>
                    {l.address}
                    {l.district && ` · ${locale === "hu" ? l.district.name_hu : l.district.name_en}`}
                  </span>
                </li>
              ))}
            </ul>
            <div className="mt-3 flex flex-wrap gap-1">
              {g.sports.map((s) => (
                <span key={s.slug} className="rounded px-2 py-0.5 text-xs" style={{ background: s.color, color: textOn(s.color) }}>
                  {sportName(s, locale)}
                </span>
              ))}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
