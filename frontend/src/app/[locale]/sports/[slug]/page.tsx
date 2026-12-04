import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Link } from "@/i18n/routing";
import { ApiError, api } from "@/lib/api";
import { type AppLocale, addDays, budapestNow, localized, sportName } from "@/lib/format";
import { ClassCard } from "@/components/class-card";

type Props = { params: Promise<{ locale: AppLocale; slug: string }> };

async function load(slug: string) {
  try {
    return await api.sport(slug);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { locale, slug } = await params;
  const sport = await load(slug);
  const name = sportName(sport, locale);
  return {
    title: locale === "hu" ? `${name} edzések Budapesten` : `${name} classes in Budapest`,
    description: localized(sport, "description", locale) || undefined,
    alternates: { canonical: `/${locale}/sports/${slug}`, languages: { hu: `/hu/sports/${slug}`, en: `/en/sports/${slug}` } },
  };
}

export default async function SportPage({ params }: Props) {
  const { locale, slug } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("sports");
  const sport = await load(slug);
  const today = budapestNow().date;
  const [classes, gyms, index, districts] = await Promise.all([
    api.classes({ sports: [slug], date_from: today, date_to: addDays(today, 6), limit: 12 }),
    api.gyms({ sport: slug }),
    api.seoIndex(),
    api.districts(),
  ]);
  const tl = await getTranslations("landing");
  const byDistrict = index.landing_pages
    .filter((p) => p.sport === slug && p.district)
    .map((p) => ({ ...p, d: districts.find((x) => x.slug === p.district) }))
    .filter((p) => p.d)
    .sort((a, b) => (a.d!.number ?? 99) - (b.d!.number ?? 99));
  return (
    <div className="space-y-8">
      <header className="space-y-2 border-l-8 pl-4" style={{ borderLeftColor: sport.color }}>
        <h1 className="font-display text-5xl font-bold uppercase">{sportName(sport, locale)}</h1>
        <p className="max-w-3xl text-muted">{localized(sport, "description", locale)}</p>
        {sport.aliases.length > 0 && (
          <p className="text-xs text-muted">
            {t("aliases")}: {sport.aliases.join(", ")}
          </p>
        )}
      </header>
      <section className="space-y-3">
        <h2 className="font-display text-2xl font-bold uppercase">{t("upcoming")}</h2>
        <div className="grid gap-3 md:grid-cols-2">
          {classes.items.map((o) => (
            <ClassCard key={`${o.template_id}-${o.date}`} item={o} showDate />
          ))}
        </div>
      </section>
      <section className="space-y-3">
        <h2 className="font-display text-2xl font-bold uppercase">{t("gyms")}</h2>
        <ul className="flex flex-wrap gap-2">
          {gyms.map((g) => (
            <li key={g.slug}>
              <Link href={`/gyms/${g.slug}`} className="block rounded-md border border-border px-3 py-2 hover:border-accent">
                {g.name}
              </Link>
            </li>
          ))}
        </ul>
      </section>
      {byDistrict.length > 0 && (
        <section className="space-y-3">
          <h2 className="font-display text-2xl font-bold uppercase">{tl("byDistrict")}</h2>
          <ul className="flex flex-wrap gap-2">
            {byDistrict.map((p) => (
              <li key={p.district}>
                <Link href={`/budapest/${slug}/${p.district}`} className="block rounded-md border border-border px-3 py-1.5 text-sm hover:border-accent">
                  {locale === "hu" ? p.d!.name_hu : p.d!.name_en} <span className="text-muted">({p.classes})</span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
