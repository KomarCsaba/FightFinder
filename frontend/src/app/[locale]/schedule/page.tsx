import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { Link } from "@/i18n/routing";
import { api } from "@/lib/api";
import { type AppLocale, addDays, budapestNow, hhmm, sportName, textOn } from "@/lib/format";

type Props = {
  params: Promise<{ locale: AppLocale }>;
  searchParams: Promise<{ week?: string; sports?: string }>;
};

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "schedule" });
  return { title: t("title") };
}

const ISO = /^\d{4}-\d{2}-\d{2}$/;

export default async function SchedulePage({ params, searchParams }: Props) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations();
  const sp = await searchParams;
  const week = sp.week && ISO.test(sp.week) ? sp.week : budapestNow().date;
  const sports = sp.sports?.split(",").filter(Boolean) ?? [];
  const [data, categories] = await Promise.all([api.weekly({ week_start: week, sports }), api.sports()]);
  const allSports = categories.flatMap((c) => c.sports).filter((s) => !s.parent_slug);
  const q = (extra: Record<string, string | undefined>) => {
    const query: Record<string, string> = {};
    const merged = { week: data.week_start, sports: sports.join(",") || undefined, ...extra };
    for (const [k, v] of Object.entries(merged)) if (v) query[k] = v;
    return query;
  };
  const toggle = (slug: string) =>
    (sports.includes(slug) ? sports.filter((s) => s !== slug) : [...sports, slug]).join(",") || undefined;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="font-display text-4xl font-bold uppercase">{t("schedule.title")}</h1>
        <nav className="flex items-center gap-2 text-sm" aria-label="Week">
          <Link
            href={{ pathname: "/schedule", query: q({ week: addDays(data.week_start, -7) }) }}
            className="inline-flex items-center rounded-md border border-border px-2 py-1"
          >
            <ChevronLeft size={16} aria-hidden /> {t("schedule.prevWeek")}
          </Link>
          <Link href={{ pathname: "/schedule", query: q({ week: undefined }) }} className="px-2 text-muted">
            {t("schedule.thisWeek")}
          </Link>
          <Link
            href={{ pathname: "/schedule", query: q({ week: addDays(data.week_start, 7) }) }}
            className="inline-flex items-center rounded-md border border-border px-2 py-1"
          >
            {t("schedule.nextWeek")} <ChevronRight size={16} aria-hidden />
          </Link>
        </nav>
      </div>

      <div className="flex flex-wrap gap-2">
        {allSports.map((s) => {
          const active = sports.includes(s.slug);
          return (
            <Link
              key={s.slug}
              href={{ pathname: "/schedule", query: q({ sports: toggle(s.slug) }) }}
              aria-current={active ? "true" : undefined}
              className={`rounded-full border px-3 py-1 text-sm ${active ? "border-transparent" : "border-border text-muted"}`}
              style={active ? { background: s.color, color: textOn(s.color) } : undefined}
            >
              {sportName(s, locale)}
            </Link>
          );
        })}
      </div>

      <div className="grid gap-3 md:grid-cols-7">
        {data.days.map((day) => (
          <section key={day.date} className="rounded-lg border border-border bg-surface p-2" aria-label={t(`weekdays.long.${day.weekday}`)}>
            <h2 className="flex items-baseline justify-between px-1 pb-2">
              <span className="font-display text-lg font-bold uppercase">{t(`weekdays.short.${day.weekday}`)}</span>
              <span className="text-xs text-muted">{day.date.slice(5).replace("-", ".")}</span>
            </h2>
            <ul className="space-y-2">
              {day.items.length === 0 && <li className="px-1 text-xs text-muted">{t("schedule.noClasses")}</li>}
              {day.items.map((o) => (
                <li
                  key={o.template_id}
                  className={`rounded-md border-l-4 bg-surface-2 p-2 text-xs ${o.status === "cancelled" ? "opacity-50" : ""}`}
                  style={{ borderLeftColor: o.sport.color }}
                >
                  <div className={`font-semibold ${o.status === "cancelled" ? "line-through" : ""}`}>
                    {hhmm(o.start_time)}–{hhmm(o.end_time)}
                  </div>
                  <div className="font-display text-sm font-semibold">{sportName(o.sport, locale)}</div>
                  <Link href={`/gyms/${o.gym.slug}`} className="block truncate text-muted hover:text-fg">
                    {o.gym.name}
                  </Link>
                  <div className="text-muted">{t(`levels.${o.level}`)}</div>
                  {o.status === "cancelled" && <div className="text-rose-700 dark:text-rose-400">{t("status.cancelled")}</div>}
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </div>
  );
}
