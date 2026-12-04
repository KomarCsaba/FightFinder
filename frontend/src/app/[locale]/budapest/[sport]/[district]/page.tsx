import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { MapPin } from "lucide-react";
import { Link } from "@/i18n/routing";
import { ApiError, api } from "@/lib/api";
import { type AppLocale, addDays, budapestNow, sportName } from "@/lib/format";
import { ClassCard } from "@/components/class-card";

type Props = { params: Promise<{ locale: AppLocale; sport: string; district: string }> };

/** Landing page for "<sport> in <district>". Exists only when classes take place there. */
async function load(sportSlug: string, districtSlug: string) {
  const [index, districts] = await Promise.all([api.seoIndex(), api.districts()]);
  const page = index.landing_pages.find((p) => p.sport === sportSlug && p.district === districtSlug);
  const district = districts.find((d) => d.slug === districtSlug);
  if (!page || !district) notFound();
  let sport;
  try {
    sport = await api.sport(sportSlug);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }
  const otherDistricts = index.landing_pages
    .filter((p) => p.sport === sportSlug && p.district && p.district !== districtSlug)
    .map((p) => districts.find((d) => d.slug === p.district))
    .filter((d): d is NonNullable<typeof d> => !!d)
    .sort((a, b) => (a.number ?? 99) - (b.number ?? 99));
  return { page, district, sport, otherDistricts };
}

function titleFor(sport: string, district: string, locale: AppLocale) {
  return locale === "hu" ? `${sport} edzések – Budapest, ${district}` : `${sport} classes – Budapest, ${district}`;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { locale, sport: s, district: d } = await params;
  const { page, district, sport } = await load(s, d);
  const t = await getTranslations({ locale, namespace: "landing" });
  const dName = locale === "hu" ? district.name_hu : district.name_en;
  const path = (l: string) => `/${l}/budapest/${s}/${d}`;
  return {
    title: titleFor(sportName(sport, locale), dName, locale),
    description: t("description", { sport: sportName(sport, locale), district: dName, classes: page.classes, gyms: page.gyms }),
    alternates: { canonical: path(locale), languages: { hu: path("hu"), en: path("en") } },
  };
}

export default async function DistrictLanding({ params }: Props) {
  const { locale, sport: s, district: d } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("landing");
  const { page, district, sport, otherDistricts } = await load(s, d);
  const today = budapestNow().date;
  const [classes, gyms] = await Promise.all([
    api.classes({ sports: [s], district: [d], date_from: today, date_to: addDays(today, 6), limit: 24 }),
    api.gyms({ sport: s, district: d }),
  ]);
  const name = sportName(sport, locale);
  const dName = locale === "hu" ? district.name_hu : district.name_en;
  const site = process.env.SITE_URL ?? "http://localhost:3000";
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "ItemList",
    name: titleFor(name, dName, locale),
    itemListElement: gyms.map((g, i) => ({
      "@type": "ListItem",
      position: i + 1,
      item: {
        "@type": "SportsActivityLocation",
        name: g.name,
        url: `${site}/${locale}/gyms/${g.slug}`,
        address: g.locations[0]?.address,
      },
    })),
  };
  return (
    <div className="space-y-8">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, "\\u003c") }} />
      <nav aria-label="Breadcrumb" className="text-sm text-muted">
        <Link href="/sports" className="hover:text-fg">
          {t("sports")}
        </Link>{" "}
        ›{" "}
        <Link href={`/sports/${s}`} className="hover:text-fg">
          {name}
        </Link>{" "}
        › {dName}
      </nav>
      <header className="space-y-2 border-l-8 pl-4" style={{ borderLeftColor: sport.color }}>
        <h1 className="font-display text-4xl font-bold uppercase md:text-5xl">{titleFor(name, dName, locale)}</h1>
        <p className="max-w-3xl text-muted">
          {t("intro", { sport: name, district: dName, classes: page.classes, gyms: page.gyms })}
        </p>
        <Link href={{ pathname: "/training", query: { sports: s, district: d } }} className="inline-block text-sm font-semibold text-accent">
          {t("search")} →
        </Link>
      </header>

      <section className="space-y-3">
        <h2 className="font-display text-2xl font-bold uppercase">{t("gyms")}</h2>
        <ul className="grid gap-3 md:grid-cols-2">
          {gyms.map((g) => (
            <li key={g.slug} className="rounded-lg border border-border bg-surface p-4">
              <Link href={`/gyms/${g.slug}`} className="font-display text-xl font-bold hover:text-accent">
                {g.name}
              </Link>
              {g.locations
                .filter((l) => l.district?.slug === d)
                .map((l) => (
                  <p key={l.slug} className="flex items-start gap-1 text-sm text-muted">
                    <MapPin size={14} aria-hidden className="mt-0.5 shrink-0" /> {l.address}
                  </p>
                ))}
            </li>
          ))}
        </ul>
      </section>

      <section className="space-y-3">
        <h2 className="font-display text-2xl font-bold uppercase">{t("thisWeek")}</h2>
        {classes.items.length === 0 ? (
          <p className="text-muted">{t("noneThisWeek")}</p>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {classes.items.map((o) => (
              <ClassCard key={`${o.template_id}-${o.date}`} item={o} showDate />
            ))}
          </div>
        )}
      </section>

      {otherDistricts.length > 0 && (
        <section className="space-y-3">
          <h2 className="font-display text-2xl font-bold uppercase">{t("otherDistricts", { sport: name })}</h2>
          <ul className="flex flex-wrap gap-2">
            {otherDistricts.map((o) => (
              <li key={o.slug}>
                <Link href={`/budapest/${s}/${o.slug}`} className="block rounded-md border border-border px-3 py-1.5 text-sm hover:border-accent">
                  {locale === "hu" ? o.name_hu : o.name_en}
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
