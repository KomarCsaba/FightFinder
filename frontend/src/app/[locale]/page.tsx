import { getTranslations, setRequestLocale } from "next-intl/server";
import { Search } from "lucide-react";
import { Link } from "@/i18n/routing";
import { api } from "@/lib/api";
import { type AppLocale, budapestNow, sportName } from "@/lib/format";
import { ClassCard } from "@/components/class-card";


export default async function HomePage({ params }: { params: Promise<{ locale: AppLocale }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("home");
  const now = budapestNow();
  const [today, categories, districts, beginner] = await Promise.all([
    api.classes({ date_from: now.date, date_to: now.date, start_after: now.time, limit: 8 }),
    api.sports(),
    api.districts(),
    api.classes({ date_from: now.date, level: "beginner", trial: true, limit: 4 }),
  ]);
  const topSports = categories.flatMap((c) => c.sports).filter((s) => !s.parent_slug).slice(0, 8);

  return (
    <div className="space-y-12">
      <section className="space-y-5 pt-4">
        <p className="text-xs font-semibold tracking-[0.3em] text-muted uppercase">{t("kicker")}</p>
        <h1 className="font-display text-5xl font-bold uppercase md:text-7xl">{t("title")}</h1>
        <p className="text-lg text-muted">{t("subtitle")}</p>
        <form action={`/${locale}/training`} role="search" className="flex max-w-2xl gap-2">
          <label className="relative flex-1">
            <span className="sr-only">{t("searchPlaceholder")}</span>
            <Search size={18} aria-hidden className="absolute top-1/2 left-3 -translate-y-1/2 text-muted" />
            <input
              name="sports"
              placeholder={t("searchPlaceholder")}
              className="w-full rounded-lg border border-border bg-surface py-3 pr-3 pl-10 outline-none focus:border-accent"
            />
          </label>
          <button className="rounded-lg bg-accent-strong px-5 font-semibold text-white">{t("searchButton")}</button>
        </form>
        <div className="flex flex-wrap gap-2">
          <Link href="/training" className="rounded-full bg-accent-strong px-4 py-1.5 text-sm font-medium text-white">
            {t("all")}
          </Link>
          {topSports.map((s) => (
            <Link
              key={s.slug}
              href={{ pathname: "/training", query: { sports: s.slug } }}
              className="rounded-full border border-border px-4 py-1.5 text-sm hover:border-accent"
            >
              {sportName(s, locale)}
            </Link>
          ))}
        </div>
        <p className="text-xs text-muted">{t("sampleNotice")}</p>
      </section>

      <section className="space-y-4">
        <div className="flex items-baseline justify-between">
          <h2 className="font-display text-3xl font-bold uppercase">{t("today")}</h2>
          <Link href="/training" className="text-sm text-accent">
            {t("seeAll")} →
          </Link>
        </div>
        {today.items.length ? (
          <div className="grid gap-3 md:grid-cols-2">
            {today.items.map((o) => (
              <ClassCard key={`${o.template_id}-${o.date}`} item={o} />
            ))}
          </div>
        ) : (
          <p className="text-muted">{t("noneToday")}</p>
        )}
      </section>

      {beginner.items.length > 0 && (
        <section className="space-y-4">
          <h2 className="font-display text-3xl font-bold uppercase">{t("beginner")}</h2>
          <div className="grid gap-3 md:grid-cols-2">
            {beginner.items.map((o) => (
              <ClassCard key={`${o.template_id}-${o.date}`} item={o} showDate />
            ))}
          </div>
        </section>
      )}

      <section className="space-y-4">
        <h2 className="font-display text-3xl font-bold uppercase">{t("exploreSports")}</h2>
        <div className="grid gap-4 md:grid-cols-4">
          {categories.map((c) => (
            <div key={c.slug} className="rounded-lg border border-border bg-surface p-4">
              <h3 className="font-display text-xl font-bold">{locale === "hu" ? c.name_hu : c.name_en}</h3>
              <ul className="mt-2 space-y-1 text-sm">
                {c.sports.map((s) => (
                  <li key={s.slug}>
                    <Link href={`/sports/${s.slug}`} className="text-muted hover:text-fg">
                      <span className="mr-2 inline-block size-2 rounded-full" style={{ background: s.color }} />
                      {sportName(s, locale)}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </section>

      <section className="space-y-4">
        <h2 className="font-display text-3xl font-bold uppercase">{t("exploreDistricts")}</h2>
        <div className="flex flex-wrap gap-2">
          {districts.map((d) => (
            <Link
              key={d.slug}
              href={{ pathname: "/training", query: { district: d.slug } }}
              className="rounded border border-border px-3 py-1 text-sm text-muted hover:border-accent hover:text-fg"
            >
              {locale === "hu" ? d.name_hu : d.name_en}
            </Link>
          ))}
        </div>
      </section>

      <section className="rounded-xl border border-accent/40 bg-accent/10 p-6">
        <h2 className="font-display text-2xl font-bold uppercase">{t("ownersTitle")}</h2>
        <p className="mt-2 max-w-2xl text-muted">{t("ownersText")}</p>
        {process.env.CONTACT_EMAIL && (
          <a
            href={`mailto:${process.env.CONTACT_EMAIL}`}
            className="mt-4 inline-block rounded-lg bg-accent-strong px-4 py-2 font-semibold text-white"
          >
            {t("ownersCta")}
          </a>
        )}
      </section>
    </div>
  );
}
