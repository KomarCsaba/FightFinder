import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations } from "next-intl/server";
import { ApiError, api } from "@/lib/api";
import { type AppLocale, budapestNow, hhmm, sportName } from "@/lib/format";
import type { Occurrence } from "@/lib/types";

type Props = {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ lang?: string; theme?: string; week?: string }>;
};

export const metadata: Metadata = { robots: { index: false, follow: true } };

/**
 * Embeddable weekly timetable for a gym's own website:
 *   <iframe src="https://fightfinder.hu/embed/<gym>?lang=hu&theme=light" ...>
 * Always shows the current FightFinder data, including cancellations.
 */
export default async function EmbedSchedule({ params, searchParams }: Props) {
  const { slug } = await params;
  const sp = await searchParams;
  const locale: AppLocale = sp.lang === "en" ? "en" : "hu";
  const theme = sp.theme === "dark" ? "dark" : "light";
  const t = await getTranslations({ locale, namespace: "embed" });
  const wd = await getTranslations({ locale, namespace: "weekdays" });

  let gym;
  try {
    gym = await api.gym(slug);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }
  const weekStart = sp.week && /^\d{4}-\d{2}-\d{2}$/.test(sp.week) ? sp.week : budapestNow().date;
  const week = await api.weekly({ gym: slug, week_start: weekStart });
  const site = (process.env.SITE_URL ?? "http://localhost:3000").replace(/\/$/, "");
  const colors =
    theme === "dark"
      ? { bg: "#0b0d10", fg: "#f5f5f5", muted: "#94a3b8", border: "#262d38", card: "#14181f" }
      : { bg: "#ffffff", fg: "#0b0d10", muted: "#556070", border: "#dde1e7", card: "#f7f7f8" };
  const shift = (days: number) => {
    const d = new Date(`${week.week_start}T12:00:00Z`);
    d.setUTCDate(d.getUTCDate() + days);
    return d.toISOString().slice(0, 10);
  };
  const qs = (w: string) => `?lang=${locale}&theme=${theme}&week=${w}`;

  return (
    <html lang={locale}>
      <body style={{ background: colors.bg, color: colors.fg, margin: 0 }} className="font-sans text-sm">
        <div className="space-y-3 p-3">
          <header className="flex flex-wrap items-baseline justify-between gap-2">
            <h1 className="font-display text-xl font-bold uppercase">{gym.name}</h1>
            <nav className="flex items-center gap-3 text-xs" style={{ color: colors.muted }}>
              <a href={qs(shift(-7))} aria-label={t("prev")}>
                ←
              </a>
              <span>
                {week.week_start.slice(5).replace("-", ".")}–{shift(6).slice(5).replace("-", ".")}
              </span>
              <a href={qs(shift(7))} aria-label={t("next")}>
                →
              </a>
            </nav>
          </header>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-7">
            {week.days.map((day) => (
              <section key={day.date} className="rounded-md p-2" style={{ background: colors.card, border: `1px solid ${colors.border}` }}>
                <h2 className="font-display text-sm font-bold uppercase">
                  {wd(`long.${day.weekday}`)} <span style={{ color: colors.muted }}>{day.date.slice(5).replace("-", ".")}</span>
                </h2>
                {day.items.length === 0 && <p style={{ color: colors.muted }}>–</p>}
                <ul className="space-y-1.5">
                  {day.items.map((o: Occurrence) => (
                    <li key={`${o.template_id}-${o.date}`} className="border-l-2 pl-1.5" style={{ borderLeftColor: o.sport.color, opacity: o.status === "cancelled" ? 0.6 : 1 }}>
                      <div className={o.status === "cancelled" ? "line-through" : "font-semibold"}>
                        {hhmm(o.start_time)}–{hhmm(o.end_time)}
                      </div>
                      <div>{o.title}</div>
                      <div className="text-xs" style={{ color: colors.muted }}>
                        {sportName(o.sport, locale)}
                        {o.coach_name ? ` · ${o.coach_name}` : ""}
                      </div>
                      {o.status !== "scheduled" && (
                        <div className="text-xs font-semibold" style={{ color: "#e11d48" }}>
                          {o.status === "cancelled" ? t("cancelled") : t("changed")}
                          {o.note ? `: ${o.note}` : ""}
                        </div>
                      )}
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </div>
          <footer className="text-xs" style={{ color: colors.muted }}>
            <a href={`${site}/${locale}/gyms/${slug}`} target="_blank" rel="noopener">
              {t("poweredBy")} <strong>FIGHT<span style={{ color: theme === "dark" ? "#ff4d24" : "#a8330e" }}>FINDER</span></strong>
            </a>
          </footer>
        </div>
      </body>
    </html>
  );
}
