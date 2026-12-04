"use client";

import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Link } from "@/i18n/routing";
import { type AppLocale, formatHuf, hhmm, textOn } from "@/lib/format";
import type { PlanVariant } from "@/lib/types";

type SportOption = { slug: string; name: string; color: string };

export function PlannerForm({ sports }: { sports: SportOption[] }) {
  const t = useTranslations();
  const locale = useLocale() as AppLocale;
  const [selected, setSelected] = useState<string[]>(["kickboxing", "muay-thai"].filter((s) => sports.some((x) => x.slug === s)));
  const [perWeek, setPerWeek] = useState(4);
  const [budget, setBudget] = useState(35000);
  const [rest, setRest] = useState(1);
  const [maxTravel, setMaxTravel] = useState(30);
  const [level, setLevel] = useState("");
  const [student, setStudent] = useState(false);
  const [origin, setOrigin] = useState<{ lat: number; lng: number } | null>(null);
  const [state, setState] = useState<"idle" | "working" | "error">("idle");
  const [error, setError] = useState<string | null>(null);
  const [variants, setVariants] = useState<PlanVariant[] | null>(null);

  const toggle = (slug: string) =>
    setSelected((cur) => (cur.includes(slug) ? cur.filter((s) => s !== slug) : [...cur, slug]));

  const locate = () =>
    navigator.geolocation?.getCurrentPosition((p) =>
      setOrigin({ lat: +p.coords.latitude.toFixed(3), lng: +p.coords.longitude.toFixed(3) }),
    );

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!selected.length) {
      setError(t("planner.needSport"));
      return;
    }
    setState("working");
    setError(null);
    try {
      const res = await fetch("/api/v1/plans/optimize", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sports: selected,
          sessions_per_week: perWeek,
          max_monthly_cost_huf: budget,
          min_rest_days: rest,
          levels: level ? [level] : null,
          student,
          ...(origin ? { origin_lat: origin.lat, origin_lng: origin.lng, max_travel_minutes: maxTravel } : {}),
        }),
      });
      if (!res.ok) throw new Error(String(res.status));
      setVariants(await res.json());
      setState("idle");
    } catch {
      setState("error");
    }
  }

  const range = "w-full accent-[var(--accent)]";
  return (
    <div className="grid gap-8 lg:grid-cols-[360px_1fr]">
      <form onSubmit={submit} className="space-y-5 rounded-lg border border-border bg-surface p-4">
        <fieldset>
          <legend className="mb-2 text-sm text-muted">{t("planner.sports")}</legend>
          <div className="flex flex-wrap gap-2">
            {sports.map((s) => {
              const on = selected.includes(s.slug);
              return (
                <button
                  key={s.slug}
                  type="button"
                  aria-pressed={on}
                  onClick={() => toggle(s.slug)}
                  className={`rounded-full border px-3 py-1 text-sm ${on ? "border-transparent" : "border-border text-muted"}`}
                  style={on ? { background: s.color, color: textOn(s.color) } : undefined}
                >
                  {s.name}
                </button>
              );
            })}
          </div>
        </fieldset>

        <label className="block text-sm">
          <span className="flex justify-between text-muted">
            {t("planner.perWeek")} <strong className="text-fg">{perWeek}</strong>
          </span>
          <input type="range" min={1} max={12} value={perWeek} onChange={(e) => setPerWeek(+e.target.value)} className={range} />
        </label>

        <label className="block text-sm">
          <span className="flex justify-between text-muted">
            {t("planner.budget")} <strong className="text-fg">{formatHuf(budget, locale)}</strong>
          </span>
          <input type="range" min={5000} max={100000} step={1000} value={budget} onChange={(e) => setBudget(+e.target.value)} className={range} />
        </label>

        <fieldset className="text-sm">
          <legend className="mb-1 text-muted">{t("planner.rest")}</legend>
          <div className="flex gap-2">
            {[0, 1, 2, 3].map((n) => (
              <button
                key={n}
                type="button"
                aria-pressed={rest === n}
                onClick={() => setRest(n)}
                className={`flex-1 rounded-md border py-1 ${rest === n ? "border-accent bg-accent/15 text-accent" : "border-border"}`}
              >
                {n}
              </button>
            ))}
          </div>
        </fieldset>

        <label className="block text-sm">
          <span className="text-muted">{t("planner.level")}</span>
          <select value={level} onChange={(e) => setLevel(e.target.value)} className="w-full rounded-md border border-border bg-bg px-2 py-1.5">
            <option value="">{t("filters.anyLevel")}</option>
            {(["beginner", "intermediate", "advanced", "competitor"] as const).map((l) => (
              <option key={l} value={l}>
                {t(`levels.${l}`)}
              </option>
            ))}
          </select>
        </label>

        <div className="space-y-2 text-sm">
          {origin ? (
            <label className="block">
              <span className="flex justify-between text-muted">
                {t("planner.maxTravel")} <strong className="text-fg">{maxTravel}</strong>
              </span>
              <input type="range" min={10} max={90} step={5} value={maxTravel} onChange={(e) => setMaxTravel(+e.target.value)} className={range} />
            </label>
          ) : (
            <button type="button" onClick={locate} className="rounded-md border border-border px-3 py-1.5">
              {t("filters.useLocation")}
            </button>
          )}
          <p className="text-xs text-muted">{origin ? t("filters.locationNote") : t("planner.locationHint")}</p>
        </div>

        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={student} onChange={(e) => setStudent(e.target.checked)} />
          {t("planner.student")}
        </label>

        {error && <p className="text-sm text-rose-700 dark:text-rose-400">{error}</p>}
        <button disabled={state === "working"} className="w-full rounded-md bg-accent-strong py-2 font-semibold text-white disabled:opacity-60">
          {state === "working" ? t("planner.working") : t("planner.submit")}
        </button>
      </form>

      <section aria-live="polite" className="space-y-6">
        {state === "error" && <p className="text-rose-700 dark:text-rose-400">{t("planner.error")}</p>}
        {variants && variants.every((v) => v.sessions === 0) && <p className="text-muted">{t("planner.none")}</p>}
        {variants
          ?.filter((v) => v.sessions > 0)
          .map((v) => (
            <article key={v.variant} className="space-y-3 rounded-lg border border-border bg-surface p-4">
              <header className="flex flex-wrap items-baseline justify-between gap-2">
                <h2 className="font-display text-2xl font-bold uppercase">{t(`planner.variants.${v.variant}`)}</h2>
                <dl className="flex gap-4 text-sm">
                  <div>
                    <dt className="text-muted">{t("planner.sessions")}</dt>
                    <dd className="font-display text-xl font-bold">{v.sessions}</dd>
                  </div>
                  <div>
                    <dt className="text-muted">{t("planner.monthlyCost")}</dt>
                    <dd className="font-display text-xl font-bold">{formatHuf(v.monthly_cost_huf, locale)}</dd>
                  </div>
                  {origin && (
                    <div>
                      <dt className="text-muted">{t("planner.travel")}</dt>
                      <dd className="font-display text-xl font-bold">{v.weekly_travel_minutes}′</dd>
                    </div>
                  )}
                </dl>
              </header>
              <ol className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
                {Array.from({ length: 7 }, (_, d) => {
                  const day = v.classes.filter((c) => c.weekday === d);
                  return (
                    <li key={d} className="rounded-md bg-surface-2 p-2 text-sm">
                      <div className="font-display font-bold uppercase">{t(`weekdays.long.${d}`)}</div>
                      {day.length === 0 && <div className="text-xs text-muted">{t("planner.rest_day")}</div>}
                      {day.map((c) => (
                        <div key={c.template_id} className="mt-1">
                          <div className="font-semibold">
                            {hhmm(c.start_time)}–{hhmm(c.end_time)}
                          </div>
                          <div className="text-xs">{c.title}</div>
                          <Link href={`/gyms/${c.gym_slug}`} className="text-xs text-muted hover:text-fg">
                            {c.gym_name}
                          </Link>
                        </div>
                      ))}
                    </li>
                  );
                })}
              </ol>
            </article>
          ))}
      </section>
    </div>
  );
}
