import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { ExternalLink, MapPin } from "lucide-react";
import { ApiError, api } from "@/lib/api";
import { type AppLocale, formatHuf, hhmm, localized, sportName, textOn } from "@/lib/format";
import { VerificationBadge } from "@/components/badges";

type Props = { params: Promise<{ locale: AppLocale; slug: string }> };

async function load(slug: string) {
  try {
    return await api.gym(slug);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { locale, slug } = await params;
  const gym = await load(slug);
  return {
    title: gym.name,
    description: localized(gym, "description", locale) || undefined,
    alternates: { canonical: `/${locale}/gyms/${slug}`, languages: { hu: `/hu/gyms/${slug}`, en: `/en/gyms/${slug}` } },
  };
}

export default async function GymPage({ params }: Props) {
  const { locale, slug } = await params;
  setRequestLocale(locale);
  const t = await getTranslations();
  const gym = await load(slug);
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "SportsActivityLocation",
    name: gym.name,
    url: gym.website ?? undefined,
    address: gym.locations.map((l) => ({ "@type": "PostalAddress", streetAddress: l.address, addressLocality: "Budapest", addressCountry: "HU" })),
  };
  const byDay = Array.from({ length: 7 }, (_, d) => gym.classes.filter((c) => c.weekday === d));
  const multi = gym.locations.length > 1;

  return (
    <article className="space-y-10">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, "\\u003c") }} />
      <header className="space-y-3">
        <h1 className="font-display text-5xl font-bold uppercase">{gym.name}</h1>
        <div className="flex flex-wrap gap-1">
          {gym.sports.map((s) => (
            <span key={s.slug} className="rounded px-2 py-0.5 text-xs" style={{ background: s.color, color: textOn(s.color) }}>
              {sportName(s, locale)}
            </span>
          ))}
          {gym.has_competition_team && (
            <span className="rounded bg-surface-2 px-2 py-0.5 text-xs text-muted">{t("gyms.competitionTeam")}</span>
          )}
        </div>
        <p className="max-w-3xl text-muted">{localized(gym, "description", locale)}</p>
        {gym.website && (
          <a href={gym.website} rel="noopener nofollow" className="inline-flex items-center gap-1 text-sm text-accent">
            {t("gyms.website")} <ExternalLink size={14} aria-hidden />
          </a>
        )}
      </header>

      <section className="space-y-3">
        <h2 className="font-display text-2xl font-bold uppercase">{t("gyms.locations")}</h2>
        <div className="grid gap-4 md:grid-cols-2">
          {gym.locations.map((l) => (
            <div key={l.slug} className="space-y-2 rounded-lg border border-border bg-surface p-4 text-sm">
              <h3 className="font-display text-xl font-semibold">{l.name}</h3>
              <p className="flex items-start gap-1 text-muted">
                <MapPin size={14} aria-hidden className="mt-0.5" />
                <a
                  href={`https://www.openstreetmap.org/?mlat=${l.latitude}&mlon=${l.longitude}#map=17/${l.latitude}/${l.longitude}`}
                  rel="noopener"
                  className="hover:text-fg"
                >
                  {l.address}
                </a>
              </p>
              {l.facilities.length > 0 && (
                <p>
                  <span className="text-muted">{t("gyms.facilities")}:</span> {l.facilities.join(", ")}
                </p>
              )}
              {l.amenities.length > 0 && (
                <p>
                  <span className="text-muted">{t("gyms.amenities")}:</span> {l.amenities.join(", ")}
                </p>
              )}
              {l.gear_rental && <p>✓ {t("gyms.gearRental")}</p>}
              {l.accepted_passes.length > 0 && (
                <p>
                  <span className="text-muted">{t("gyms.passes")}:</span> {l.accepted_passes.join(", ")}
                </p>
              )}
            </div>
          ))}
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="font-display text-2xl font-bold uppercase">{t("gyms.weekly")}</h2>
        <div className="grid gap-3 md:grid-cols-7">
          {byDay.map((classes, d) => (
            <div key={d} className="rounded-lg border border-border bg-surface p-2">
              <h3 className="px-1 pb-2 font-display font-bold uppercase">{t(`weekdays.short.${d}`)}</h3>
              <ul className="space-y-2">
                {classes.map((c) => (
                  <li key={c.id} className="rounded-md border-l-4 bg-surface-2 p-2 text-xs" style={{ borderLeftColor: c.sport.color }}>
                    <div className="font-semibold">
                      {hhmm(c.start_time)}–{hhmm(c.end_time)}
                    </div>
                    <div>{c.title}</div>
                    <div className="text-muted">{t(`levels.${c.level}`)}</div>
                    {multi && <div className="text-muted">{gym.locations.find((l) => l.slug === c.location_slug)?.name}</div>}
                    <VerificationBadge status={c.verification_status} compact />
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </section>

      {gym.plans.length > 0 && (
        <section className="space-y-3">
          <h2 className="font-display text-2xl font-bold uppercase">{t("gyms.prices")}</h2>
          <table className="w-full max-w-2xl text-sm">
            <tbody>
              {gym.plans.map((p) => (
                <tr key={p.id} className="border-b border-border">
                  <td className="py-2">
                    {p.name}
                    <span className="ml-2 text-xs text-muted">
                      {t(`gyms.kinds.${p.kind}`)}
                      {p.sessions && ` · ${t("gyms.sessions", { count: p.sessions })}`}
                      {p.validity_days && ` · ${t("gyms.validity", { days: p.validity_days })}`}
                      {p.is_student && ` · ${t("gyms.student")}`}
                    </span>
                  </td>
                  <td className="py-2 text-right font-semibold">{formatHuf(p.price_huf, locale)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      <footer className="space-y-1 border-t border-border pt-4 text-sm text-muted">
        {gym.locations[0]?.last_verified_at && (
          <p>
            {t("gyms.lastVerified")}: {new Date(gym.locations[0].last_verified_at).toLocaleDateString(locale === "hu" ? "hu-HU" : "en-GB")}
          </p>
        )}
        {gym.sources.length > 0 && (
          <p>
            {t("gyms.sources")}:{" "}
            {gym.sources.map((s) => (
              <a key={s} href={s} rel="noopener nofollow" className="underline">
                {new URL(s).hostname}
              </a>
            ))}
          </p>
        )}
      </footer>
    </article>
  );
}
