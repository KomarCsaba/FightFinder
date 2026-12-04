"use client";

import { use, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Check, Pencil, X } from "lucide-react";
import { Link } from "@/i18n/routing";
import { useAuth } from "@/lib/auth/provider";
import { apiFetch, HttpError, useApi } from "@/lib/auth/client-api";
import type { OwnerClass, OwnerGym } from "@/lib/account-types";
import type { SportCategory } from "@/lib/types";
import { type AppLocale, formatHuf, hhmm, sportName } from "@/lib/format";
import { VerificationBadge } from "@/components/badges";
import { ErrorNote, RequireAuth } from "@/components/require-auth";
import type { VerificationStatus } from "@/lib/types";

const input = "rounded-md border border-border bg-bg px-2 py-1 text-sm";
const LEVELS = ["all", "beginner", "intermediate", "advanced", "competitor"] as const;

export default function OwnerGymPage({ params }: { params: Promise<{ gymId: string }> }) {
  const { gymId } = use(params);
  return (
    <RequireAuth>
      <Dashboard gymId={Number(gymId)} />
    </RequireAuth>
  );
}

function nextDates(weekday: number, count = 8): string[] {
  const out: string[] = [];
  const d = new Date();
  d.setHours(12, 0, 0, 0);
  while (out.length < count) {
    if ((d.getDay() + 6) % 7 === weekday) out.push(d.toISOString().slice(0, 10));
    d.setDate(d.getDate() + 1);
  }
  return out;
}

function Dashboard({ gymId }: { gymId: number }) {
  const t = useTranslations();
  const locale = useLocale() as AppLocale;
  const { token } = useAuth();
  const gym = useApi<OwnerGym>(`/owner/gyms/${gymId}`);
  const sports = useApi<SportCategory[]>("/sports");
  const [err, setErr] = useState<string | null>(null);

  const call = async (path: string, init: RequestInit) => {
    try {
      setErr(null);
      await apiFetch(token, path, init);
      await gym.reload();
      return true;
    } catch (e) {
      setErr(e instanceof HttpError ? e.detail : String(e));
      return false;
    }
  };

  if (gym.error) return <ErrorNote detail={gym.error.detail} />;
  const g = gym.data;
  if (!g) return <p className="text-muted">{t("auth.loading")}</p>;
  const allSports = sports.data?.flatMap((c) => c.sports) ?? [];
  const sportBySlug = new Map(allSports.map((s) => [s.slug, s]));
  const active = g.classes.filter((c) => c.is_active);
  const inactive = g.classes.filter((c) => !c.is_active);
  const classById = new Map(g.classes.map((c) => [c.id, c]));

  return (
    <div className="space-y-10">
      <header className="flex flex-wrap items-baseline justify-between gap-3">
        <h1 className="font-display text-4xl font-bold uppercase">{g.name}</h1>
        <Link href={`/gyms/${g.slug}`} className="text-sm text-accent">
          {t("owner.publicPage")} →
        </Link>
      </header>
      {err && <ErrorNote detail={err} />}

      <dl className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {(
          [
            ["weeklyClasses", g.stats.weekly_classes],
            ["needsAttention", g.stats.needs_attention],
            ["pendingChanges", g.pending_changes],
            ["openReports", g.open_reports],
          ] as const
        ).map(([k, v]) => (
          <div key={k} className="rounded-lg border border-border bg-surface p-4">
            <dt className="text-sm text-muted">{t(`owner.${k}`)}</dt>
            <dd className={`font-display text-4xl font-bold ${k === "needsAttention" && v > 0 ? "text-amber-400" : ""}`}>{v}</dd>
          </div>
        ))}
      </dl>

      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-display text-2xl font-bold uppercase">{t("gyms.weekly")}</h2>
          <button onClick={() => call(`/owner/gyms/${gymId}/confirm-all`, { method: "POST" })} className="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-semibold text-white">
            <Check size={14} className="mr-1 inline" aria-hidden />
            {t("owner.confirmAll")}
          </button>
        </div>
        <div className="overflow-x-auto rounded-lg border border-border">
          <table className="w-full min-w-[720px] text-sm">
            <tbody>
              {active.map((c) => (
                <ClassRow key={c.id} c={c} sportLabel={sportBySlug.get(c.sport_slug) ? sportName(sportBySlug.get(c.sport_slug)!, locale) : c.sport_slug} call={call} />
              ))}
            </tbody>
          </table>
        </div>
        {inactive.length > 0 && (
          <p className="text-xs text-muted">
            {t("owner.inactive")}: {inactive.map((c) => `${t(`weekdays.short.${c.weekday}`)} ${hhmm(c.start_time)} ${c.title}`).join(" · ")}
          </p>
        )}
      </section>

      <NewClass gym={g} sports={allSports.map((s) => ({ slug: s.slug, name: sportName(s, locale) }))} call={call} />

      <section className="grid gap-6 md:grid-cols-2">
        <div className="space-y-2">
          <h2 className="font-display text-2xl font-bold uppercase">{t("owner.upcomingExceptions")}</h2>
          {g.exceptions.length === 0 && <p className="text-sm text-muted">—</p>}
          <ul className="space-y-1 text-sm">
            {g.exceptions.map((e) => {
              const c = classById.get(e.template_id);
              return (
                <li key={e.id} className="flex items-center gap-2">
                  <span className="font-semibold">{e.date}</span>
                  <span>{c?.title}</span>
                  <span className="text-rose-400">{e.kind === "cancelled" ? t("status.cancelled_short") : t("status.modified")}</span>
                  {e.reason && <span className="text-muted">· {e.reason}</span>}
                  <button aria-label="✕" onClick={() => call(`/owner/exceptions/${e.id}`, { method: "DELETE" })} className="ml-auto text-muted hover:text-fg">
                    <X size={14} aria-hidden />
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
        <Closures gym={g} call={call} />
      </section>

      <section className="space-y-2">
        <h2 className="font-display text-2xl font-bold uppercase">{t("owner.prices")}</h2>
        <ul className="max-w-xl text-sm">
          {g.plans.map((p) => (
            <li key={p.id} className="flex justify-between border-b border-border py-1.5">
              <span>
                {p.name} <span className="text-xs text-muted">{t(`gyms.kinds.${p.kind}`)}</span>
              </span>
              <span className="font-semibold">{formatHuf(p.price_huf, locale)}</span>
            </li>
          ))}
        </ul>
        <p className="text-xs text-muted">{t("owner.widget")}</p>
      </section>
    </div>
  );
}

type Call = (path: string, init: RequestInit) => Promise<boolean>;

function ClassRow({ c, sportLabel, call }: { c: OwnerClass; sportLabel: string; call: Call }) {
  const t = useTranslations();
  const [mode, setMode] = useState<"view" | "edit" | "cancel">("view");
  const [edit, setEdit] = useState({ start_time: hhmm(c.start_time), end_time: hhmm(c.end_time), coach_name: c.coach_name ?? "", level: c.level, title: c.title });
  const [cancel, setCancel] = useState({ date: nextDates(c.weekday)[0], reason: "" });

  return (
    <tr className="border-b border-border align-top last:border-0">
      <td className="w-14 p-2 font-display font-bold uppercase">{t(`weekdays.short.${c.weekday}`)}</td>
      {mode === "edit" ? (
        <td className="p-2" colSpan={3}>
          <form
            className="flex flex-wrap items-end gap-2"
            onSubmit={async (e) => {
              e.preventDefault();
              if (await call(`/owner/classes/${c.id}`, { method: "PATCH", body: JSON.stringify({ ...edit, coach_name: edit.coach_name || null }) })) setMode("view");
            }}
          >
            <input aria-label={t("owner.titleField")} className={`${input} w-48`} value={edit.title} onChange={(e) => setEdit({ ...edit, title: e.target.value })} />
            <input aria-label={t("owner.start")} type="time" className={input} value={edit.start_time} onChange={(e) => setEdit({ ...edit, start_time: e.target.value })} />
            <input aria-label={t("owner.end")} type="time" className={input} value={edit.end_time} onChange={(e) => setEdit({ ...edit, end_time: e.target.value })} />
            <select aria-label={t("owner.level")} className={input} value={edit.level} onChange={(e) => setEdit({ ...edit, level: e.target.value })}>
              {LEVELS.map((l) => (
                <option key={l} value={l}>
                  {t(`levels.${l}`)}
                </option>
              ))}
            </select>
            <input aria-label={t("owner.coach")} placeholder={t("owner.coach")} className={`${input} w-36`} value={edit.coach_name} onChange={(e) => setEdit({ ...edit, coach_name: e.target.value })} />
            <button className="rounded-md bg-accent px-3 py-1 text-white">{t("owner.save")}</button>
            <button type="button" onClick={() => setMode("view")} className="px-2 text-muted">
              {t("owner.cancel")}
            </button>
          </form>
        </td>
      ) : (
        <>
          <td className="w-28 p-2 font-semibold">
            {hhmm(c.start_time)}–{hhmm(c.end_time)}
          </td>
          <td className="p-2">
            <div>{c.title}</div>
            <div className="text-xs text-muted">
              {sportLabel} · {t(`levels.${c.level}`)}
              {c.coach_name && ` · ${c.coach_name}`}
            </div>
            {mode === "cancel" && (
              <form
                className="mt-2 flex flex-wrap items-end gap-2"
                onSubmit={async (e) => {
                  e.preventDefault();
                  const ok = await call(`/owner/classes/${c.id}/exceptions`, {
                    method: "POST",
                    body: JSON.stringify({ date: cancel.date, kind: "cancelled", reason: cancel.reason || null }),
                  });
                  if (ok) setMode("view");
                }}
              >
                <select aria-label={t("owner.date")} className={input} value={cancel.date} onChange={(e) => setCancel({ ...cancel, date: e.target.value })}>
                  {nextDates(c.weekday).map((d) => (
                    <option key={d}>{d}</option>
                  ))}
                </select>
                <input aria-label={t("owner.reason")} placeholder={t("owner.reason")} className={`${input} w-56`} value={cancel.reason} onChange={(e) => setCancel({ ...cancel, reason: e.target.value })} />
                <button className="rounded-md bg-rose-600 px-3 py-1 text-white">{t("owner.cancelSubmit")}</button>
                <button type="button" onClick={() => setMode("view")} className="px-2 text-muted">
                  {t("owner.cancel")}
                </button>
              </form>
            )}
          </td>
          <td className="w-[340px] p-2">
            <div className="flex flex-wrap items-center justify-end gap-2">
              <VerificationBadge status={c.verification_status as VerificationStatus} compact />
              {c.verification_status !== "owner_confirmed" && (
                <button onClick={() => call(`/owner/classes/${c.id}/confirm`, { method: "POST" })} className="rounded border border-emerald-600/60 px-2 py-0.5 text-xs text-emerald-400">
                  {t("owner.confirm")}
                </button>
              )}
              <button onClick={() => setMode("edit")} className="rounded border border-border px-2 py-0.5 text-xs">
                <Pencil size={12} className="mr-1 inline" aria-hidden />
                {t("owner.edit")}
              </button>
              <button onClick={() => setMode("cancel")} className="rounded border border-border px-2 py-0.5 text-xs">
                {t("owner.cancelDate")}
              </button>
              <button
                onClick={() => confirm(t("owner.deactivateConfirm")) && call(`/owner/classes/${c.id}`, { method: "DELETE" })}
                className="rounded border border-rose-500/50 px-2 py-0.5 text-xs text-rose-400"
              >
                {t("owner.deactivate")}
              </button>
            </div>
          </td>
        </>
      )}
    </tr>
  );
}

function NewClass({ gym, sports, call }: { gym: OwnerGym; sports: { slug: string; name: string }[]; call: Call }) {
  const t = useTranslations();
  const empty = { location_id: gym.locations[0]?.id ?? 0, sport_slug: "", title: "", weekday: 0, start_time: "18:00", end_time: "19:30", level: "all", coach_name: "" };
  const [f, setF] = useState(empty);
  return (
    <section className="space-y-2">
      <h2 className="font-display text-2xl font-bold uppercase">{t("owner.newClass")}</h2>
      <form
        className="flex flex-wrap items-end gap-2 text-sm"
        onSubmit={async (e) => {
          e.preventDefault();
          const ok = await call(`/owner/gyms/${gym.id}/classes`, {
            method: "POST",
            body: JSON.stringify({ ...f, coach_name: f.coach_name || null }),
          });
          if (ok) setF(empty);
        }}
      >
        {gym.locations.length > 1 && (
          <select aria-label={t("owner.location")} className={input} value={f.location_id} onChange={(e) => setF({ ...f, location_id: Number(e.target.value) })}>
            {gym.locations.map((l) => (
              <option key={l.id} value={l.id}>
                {l.name}
              </option>
            ))}
          </select>
        )}
        <select required aria-label={t("owner.sport")} className={input} value={f.sport_slug} onChange={(e) => setF({ ...f, sport_slug: e.target.value })}>
          <option value="">{t("owner.sport")}</option>
          {sports.map((s) => (
            <option key={s.slug} value={s.slug}>
              {s.name}
            </option>
          ))}
        </select>
        <input required aria-label={t("owner.titleField")} placeholder={t("owner.titleField")} className={`${input} w-48`} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} />
        <select aria-label={t("owner.day")} className={input} value={f.weekday} onChange={(e) => setF({ ...f, weekday: Number(e.target.value) })}>
          {Array.from({ length: 7 }, (_, d) => (
            <option key={d} value={d}>
              {t(`weekdays.long.${d}`)}
            </option>
          ))}
        </select>
        <input aria-label={t("owner.start")} type="time" className={input} value={f.start_time} onChange={(e) => setF({ ...f, start_time: e.target.value })} />
        <input aria-label={t("owner.end")} type="time" className={input} value={f.end_time} onChange={(e) => setF({ ...f, end_time: e.target.value })} />
        <select aria-label={t("owner.level")} className={input} value={f.level} onChange={(e) => setF({ ...f, level: e.target.value })}>
          {LEVELS.map((l) => (
            <option key={l} value={l}>
              {t(`levels.${l}`)}
            </option>
          ))}
        </select>
        <button className="rounded-md bg-accent px-4 py-1.5 font-semibold text-white">{t("owner.add")}</button>
      </form>
    </section>
  );
}

function Closures({ gym, call }: { gym: OwnerGym; call: Call }) {
  const t = useTranslations("owner");
  const [f, setF] = useState({ location_id: gym.locations[0]?.id ?? 0, start_date: "", end_date: "", reason: "" });
  return (
    <div className="space-y-2">
      <h2 className="font-display text-2xl font-bold uppercase">{t("closures")}</h2>
      <ul className="space-y-1 text-sm">
        {gym.closures.map((c) => (
          <li key={c.id} className="flex items-center gap-2">
            <span className="font-semibold">
              {c.start_date} – {c.end_date}
            </span>
            {c.reason && <span className="text-muted">{c.reason}</span>}
            <button aria-label="✕" onClick={() => call(`/owner/closures/${c.id}`, { method: "DELETE" })} className="ml-auto text-muted hover:text-fg">
              <X size={14} aria-hidden />
            </button>
          </li>
        ))}
      </ul>
      <form
        className="flex flex-wrap items-end gap-2 text-sm"
        onSubmit={async (e) => {
          e.preventDefault();
          if (await call(`/owner/gyms/${gym.id}/closures`, { method: "POST", body: JSON.stringify({ ...f, reason: f.reason || null }) }))
            setF({ ...f, start_date: "", end_date: "", reason: "" });
        }}
      >
        <input required aria-label={t("from")} type="date" className={input} value={f.start_date} onChange={(e) => setF({ ...f, start_date: e.target.value })} />
        <input required aria-label={t("to")} type="date" className={input} value={f.end_date} onChange={(e) => setF({ ...f, end_date: e.target.value })} />
        <input aria-label={t("reason")} placeholder={t("reason")} className={`${input} w-40`} value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} />
        <button className="rounded-md border border-border px-3 py-1">{t("addClosure")}</button>
      </form>
    </div>
  );
}
