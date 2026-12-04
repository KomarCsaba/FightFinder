import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Link } from "@/i18n/routing";
import { api } from "@/lib/api";
import { type AppLocale, addDays, budapestNow, formatDate, sportName } from "@/lib/format";
import { LEVELS, WEEKDAY_KEYS, parseFilters, toApiQuery } from "@/lib/search-params";
import type { Occurrence } from "@/lib/types";
import { ClassCard } from "@/components/class-card";
import { LocationButton } from "@/components/location-button";

type Props = {
  params: Promise<{ locale: AppLocale }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
};

export async function generateMetadata({ params, searchParams }: Props): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "nav" });
  // Filtered result pages are not indexed (thin/duplicate content); SEO landing pages are separate.
  const filtered = Object.keys(await searchParams).length > 0;
  return { title: t("training"), robots: filtered ? { index: false, follow: true } : undefined };
}

const field = "w-full rounded-md border border-border bg-bg px-2 py-1.5 text-sm";

export default async function TrainingPage({ params, searchParams }: Props) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations();
  const f = parseFilters(await searchParams);
  const now = budapestNow();
  const categories = await api.sports();
  const known = new Set(categories.flatMap((c) => c.sports.map((s) => s.slug)));
  // Free text from the home search ("thai box") -> canonical slugs, so the checkboxes match.
  const resolved = await Promise.all(f.sports.map((s) => (known.has(s) ? s : api.resolveSport(s))));
  const freeText = f.sports.filter((_, i) => resolved[i] === null);
  f.sports = [...new Set([...resolved.filter((s): s is string => !!s), ...freeText])];
  const [results, districts] = await Promise.all([
    api.classes(toApiQuery(f, now.date, addDays(now.date, 6))),
    api.districts(),
  ]);
  // Hide classes that already started today.
  const items = results.items.filter((o) => o.date !== now.date || o.start_time.slice(0, 5) >= now.time);
  const byDate = new Map<string, Occurrence[]>();
  for (const o of items) byDate.set(o.date, [...(byDate.get(o.date) ?? []), o]);

  return (
    <div className="grid gap-8 md:grid-cols-[280px_1fr]">
      <aside className="order-2 md:order-1">
        <form className="space-y-4 rounded-lg border border-border bg-surface p-4" aria-label={t("filters.title")}>
          <h2 className="font-display text-xl font-bold uppercase">{t("filters.title")}</h2>
          {f.lat !== undefined && <input type="hidden" name="lat" value={f.lat} />}
          {f.lng !== undefined && <input type="hidden" name="lng" value={f.lng} />}
          {freeText.map((s) => (
            <input key={s} type="hidden" name="sports" value={s} />
          ))}

          <fieldset>
            <legend className="mb-1 text-sm text-muted">{t("filters.sports")}</legend>
            <div className="max-h-56 space-y-1 overflow-y-auto pr-1">
              {categories.flatMap((c) => c.sports).map((s) => (
                <label key={s.slug} className="flex items-center gap-2 text-sm">
                  <input type="checkbox" name="sports" value={s.slug} defaultChecked={f.sports.includes(s.slug)} />
                  <span className="inline-block size-2 rounded-full" style={{ background: s.color }} />
                  {sportName(s, locale)}
                </label>
              ))}
            </div>
          </fieldset>

          <label className="block text-sm">
            <span className="text-muted">{t("filters.day")}</span>
            <select name="day" defaultValue={f.day ?? ""} className={field}>
              <option value="">{t("filters.anyDay")}</option>
              {WEEKDAY_KEYS.map((d, i) => (
                <option key={d} value={d}>
                  {t(`weekdays.long.${i}`)}
                </option>
              ))}
            </select>
          </label>

          <div className="grid grid-cols-2 gap-2">
            <label className="block text-sm">
              <span className="text-muted">{t("filters.from")}</span>
              <input type="time" name="start_after" defaultValue={f.start_after} className={field} />
            </label>
            <label className="block text-sm">
              <span className="text-muted">{t("filters.until")}</span>
              <input type="time" name="end_before" defaultValue={f.end_before} className={field} />
            </label>
          </div>

          <label className="block text-sm">
            <span className="text-muted">{t("filters.level")}</span>
            <select name="level" defaultValue={f.level ?? ""} className={field}>
              <option value="">{t("filters.anyLevel")}</option>
              {LEVELS.map((l) => (
                <option key={l} value={l}>
                  {t(`levels.${l}`)}
                </option>
              ))}
            </select>
          </label>

          <label className="block text-sm">
            <span className="text-muted">{t("filters.district")}</span>
            <select name="district" defaultValue={f.district ?? ""} className={field}>
              <option value="">{t("filters.anyDistrict")}</option>
              {districts.map((d) => (
                <option key={d.slug} value={d.slug}>
                  {locale === "hu" ? d.name_hu : d.name_en}
                </option>
              ))}
            </select>
          </label>

          <label className="block text-sm">
            <span className="text-muted">{t("filters.language")}</span>
            <select name="language" defaultValue={f.language ?? ""} className={field}>
              <option value="">{t("filters.anyLanguage")}</option>
              <option value="hu">Magyar</option>
              <option value="en">English</option>
            </select>
          </label>

          <label className="block text-sm">
            <span className="text-muted">{t("filters.maxPrice")}</span>
            <input type="number" name="max_price" min={0} step={500} defaultValue={f.max_price} className={field} />
          </label>

          <div className="space-y-2 border-t border-border pt-3">
            <LocationButton
              labels={{ use: t("filters.useLocation"), set: t("filters.locationSet"), clear: t("filters.clearLocation") }}
            />
            {f.lat !== undefined && (
              <label className="block text-sm">
                <span className="text-muted">{t("filters.maxTravel")}</span>
                <input
                  type="number"
                  name="max_travel_minutes"
                  min={5}
                  max={120}
                  step={5}
                  defaultValue={f.max_travel_minutes}
                  className={field}
                />
              </label>
            )}
            <p className="text-xs text-muted">{t("filters.locationNote")}</p>
          </div>

          <div className="space-y-1 border-t border-border pt-3 text-sm">
            {(
              [
                ["trial", t("filters.trial")],
                ["free_trial", t("filters.freeTrial")],
                ["gear_rental", t("filters.gearRental")],
                ["verified_only", t("filters.verified")],
              ] as const
            ).map(([name, label]) => (
              <label key={name} className="flex items-center gap-2">
                <input type="checkbox" name={name} value="true" defaultChecked={!!f[name]} />
                {label}
              </label>
            ))}
          </div>

          <label className="block text-sm">
            <span className="text-muted">{t("filters.sort")}</span>
            <select name="sort" defaultValue={f.sort} className={field}>
              <option value="start">{t("filters.sortStart")}</option>
              {f.lat !== undefined && <option value="travel">{t("filters.sortTravel")}</option>}
              <option value="price">{t("filters.sortPrice")}</option>
            </select>
          </label>

          <div className="flex gap-2">
            <button className="flex-1 rounded-md bg-accent-strong py-2 font-semibold text-white">{t("filters.apply")}</button>
            <Link href="/training" className="rounded-md border border-border px-3 py-2 text-sm">
              {t("filters.reset")}
            </Link>
          </div>
        </form>
      </aside>

      <section className="order-1 space-y-6 md:order-2">
        <div className="flex items-baseline justify-between">
          <h1 className="font-display text-4xl font-bold uppercase">{t("nav.training")}</h1>
          <p className="text-sm text-muted">{t("filters.results", { count: items.length })}</p>
        </div>
        {items.length === 0 && <p className="text-muted">{t("filters.empty")}</p>}
        {[...byDate.entries()].map(([date, list]) => (
          <div key={date} className="space-y-3">
            <h2 className="font-display text-xl font-semibold text-muted">{formatDate(date, locale)}</h2>
            <div className="grid gap-3 lg:grid-cols-2">
              {list.map((o) => (
                <ClassCard key={`${o.template_id}-${o.date}`} item={o} />
              ))}
            </div>
          </div>
        ))}
      </section>
    </div>
  );
}
