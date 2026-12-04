"use client";

import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Trash2 } from "lucide-react";
import { Link } from "@/i18n/routing";
import { useAuth } from "@/lib/auth/provider";
import { apiFetch, HttpError, useApi } from "@/lib/auth/client-api";
import type { Claim, Me, PersonalPlan } from "@/lib/account-types";
import type { GymSummary } from "@/lib/types";
import { type AppLocale, hhmm, sportName } from "@/lib/format";
import { ErrorNote, RequireAuth } from "@/components/require-auth";

export default function AccountPage() {
  return (
    <RequireAuth>
      <Account />
    </RequireAuth>
  );
}

function Account() {
  const t = useTranslations();
  const { token, signOut } = useAuth();
  const me = useApi<Me>("/me");
  const plans = useApi<PersonalPlan[]>("/me/plans");
  const [name, setName] = useState("");
  const [err, setErr] = useState<string | null>(null);

  const run = async (fn: () => Promise<unknown>) => {
    try {
      setErr(null);
      await fn();
    } catch (e) {
      setErr(e instanceof HttpError ? e.detail : String(e));
    }
  };

  const exportData = () =>
    run(async () => {
      const data = await apiFetch(token, "/me/export");
      const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
      const a = Object.assign(document.createElement("a"), { href: url, download: "fightfinder-data.json" });
      a.click();
      URL.revokeObjectURL(url);
    });

  return (
    <div className="space-y-10">
      <header className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h1 className="font-display text-4xl font-bold uppercase">{t("account.title")}</h1>
          <p className="text-sm text-muted">{me.data?.email}</p>
        </div>
        <button onClick={signOut} className="rounded-md border border-border px-3 py-1.5 text-sm">
          {t("auth.logout")}
        </button>
      </header>
      {err && <ErrorNote detail={err} />}

      <section className="space-y-4">
        <h2 className="font-display text-2xl font-bold uppercase">{t("account.plans")}</h2>
        <form
          className="flex max-w-md gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (!name.trim()) return;
            void run(async () => {
              await apiFetch(token, "/me/plans", { method: "POST", body: JSON.stringify({ name: name.trim() }) });
              setName("");
              await plans.reload();
            });
          }}
        >
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder={t("account.newPlan")}
            aria-label={t("account.newPlan")}
            maxLength={120}
            className="flex-1 rounded-md border border-border bg-surface px-3 py-2 text-sm"
          />
          <button className="rounded-md bg-accent-strong px-4 text-sm font-semibold text-white">{t("account.create")}</button>
        </form>
        {plans.data?.length === 0 && <p className="text-muted">{t("account.empty")}</p>}
        {plans.data?.map((p) => (
          <PlanCard key={p.id} plan={p} onChange={plans.reload} run={run} />
        ))}
      </section>

      <ClaimSection run={run} />

      <section className="space-y-3">
        <h2 className="font-display text-2xl font-bold uppercase">{t("account.privacy")}</h2>
        <div className="flex flex-wrap gap-3 text-sm">
          <button onClick={exportData} className="rounded-md border border-border px-3 py-1.5">
            {t("account.export")}
          </button>
          <button
            onClick={() =>
              confirm(t("account.deleteConfirm")) &&
              run(async () => {
                await apiFetch(token, "/me", { method: "DELETE" });
                await signOut();
              })
            }
            className="rounded-md border border-rose-500/50 px-3 py-1.5 text-rose-700 dark:text-rose-400"
          >
            {t("account.deleteAccount")}
          </button>
        </div>
      </section>
    </div>
  );
}

function PlanCard({ plan, onChange, run }: { plan: PersonalPlan; onChange: () => Promise<void>; run: (fn: () => Promise<unknown>) => Promise<void> }) {
  const t = useTranslations();
  const locale = useLocale() as AppLocale;
  const { token } = useAuth();
  const [copied, setCopied] = useState(false);
  const conflictIds = new Set(plan.conflicts.flat());
  const call = (path: string, init: RequestInit) => run(async () => { await apiFetch(token, path, init); await onChange(); });

  return (
    <article className="space-y-3 rounded-lg border border-border bg-surface p-4">
      <header className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="font-display text-xl font-bold">{plan.name}</h3>
        <p className="text-sm text-muted">
          {t("account.stats", { sessions: plan.sessions, hours: Math.round((plan.weekly_minutes / 60) * 10) / 10, rest: plan.rest_days })}
          {plan.conflicts.length > 0 && <span className="ml-2 text-rose-700 dark:text-rose-400">{t("account.conflicts", { count: plan.conflicts.length })}</span>}
        </p>
      </header>
      <ol className="grid gap-2 sm:grid-cols-2 lg:grid-cols-7">
        {Array.from({ length: 7 }, (_, d) => (
          <li key={d} className="rounded-md bg-surface-2 p-2 text-xs">
            <div className="font-display text-sm font-bold uppercase">{t(`weekdays.short.${d}`)}</div>
            {plan.items
              .filter((i) => i.weekday === d)
              .map((i) => (
                <div
                  key={i.item_id}
                  className={`mt-1 border-l-2 pl-1.5 ${conflictIds.has(i.item_id) ? "bg-rose-500/10" : ""} ${i.is_active ? "" : "opacity-50"}`}
                  style={{ borderLeftColor: i.sport.color }}
                >
                  <div className="font-semibold">
                    {hhmm(i.start_time)}–{hhmm(i.end_time)}
                  </div>
                  <div>{sportName(i.sport, locale)}</div>
                  <Link href={`/gyms/${i.gym.slug}`} className="text-muted hover:text-fg">
                    {i.gym.name}
                  </Link>
                  {!i.is_active && <div className="text-rose-700 dark:text-rose-400">{t("account.inactive")}</div>}
                  <button
                    onClick={() => call(`/me/plans/${plan.id}/items/${i.item_id}`, { method: "DELETE" })}
                    className="block text-muted hover:text-rose-400"
                    aria-label={`${t("account.remove")}: ${i.title}`}
                  >
                    <Trash2 size={12} aria-hidden />
                  </button>
                </div>
              ))}
          </li>
        ))}
      </ol>
      <div className="space-y-1 text-xs">
        <p className="text-muted">{t("account.calendar")}</p>
        <div className="flex flex-wrap items-center gap-2">
          <code className="max-w-full truncate rounded bg-bg px-2 py-1">{plan.calendar_url}</code>
          <button
            className="rounded border border-border px-2 py-1"
            onClick={async () => {
              await navigator.clipboard.writeText(plan.calendar_url);
              setCopied(true);
            }}
          >
            {copied ? t("account.copied") : t("account.copy")}
          </button>
          <button className="rounded border border-border px-2 py-1" onClick={() => call(`/me/plans/${plan.id}/calendar-token`, { method: "POST" })}>
            {t("account.rotate")}
          </button>
          <button className="ml-auto rounded border border-rose-500/50 px-2 py-1 text-rose-700 dark:text-rose-400" onClick={() => call(`/me/plans/${plan.id}`, { method: "DELETE" })}>
            {t("account.delete")}
          </button>
        </div>
      </div>
    </article>
  );
}

function ClaimSection({ run }: { run: (fn: () => Promise<unknown>) => Promise<void> }) {
  const t = useTranslations("account");
  const { token } = useAuth();
  const claims = useApi<Claim[]>("/me/claims");
  const [gyms, setGyms] = useState<GymSummary[] | null>(null);
  const [form, setForm] = useState({ gym_id: "", message: "", evidence_url: "" });

  return (
    <section className="space-y-3">
      <h2 className="font-display text-2xl font-bold uppercase">{t("claimTitle")}</h2>
      <p className="max-w-2xl text-sm text-muted">{t("claimIntro")}</p>
      {claims.data?.map((c) => (
        <p key={c.id} className="text-sm">
          {c.gym_name} – <strong>{t(`claimStatus.${c.status}`)}</strong>
          {c.review_note && <span className="text-muted"> · {c.review_note}</span>}
        </p>
      ))}
      <form
        className="grid max-w-xl gap-2 text-sm"
        onFocus={() => !gyms && apiFetch<GymSummary[]>(null, "/gyms").then(setGyms)}
        onSubmit={(e) => {
          e.preventDefault();
          void run(async () => {
            await apiFetch(token, "/gym-claims", {
              method: "POST",
              body: JSON.stringify({ gym_id: Number(form.gym_id), message: form.message, evidence_url: form.evidence_url || null }),
            });
            setForm({ gym_id: "", message: "", evidence_url: "" });
            await claims.reload();
          });
        }}
      >
        <label>
          <span className="text-muted">{t("claimGym")}</span>
          <select required value={form.gym_id} onChange={(e) => setForm({ ...form, gym_id: e.target.value })} className="w-full rounded-md border border-border bg-surface px-2 py-2">
            <option value="" />
            {gyms?.map((g) => (
              <option key={g.id} value={g.id}>
                {g.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span className="text-muted">{t("claimMessage")}</span>
          <textarea required minLength={10} maxLength={2000} value={form.message} onChange={(e) => setForm({ ...form, message: e.target.value })} className="w-full rounded-md border border-border bg-surface px-2 py-2" />
        </label>
        <label>
          <span className="text-muted">{t("claimEvidence")}</span>
          <input type="url" value={form.evidence_url} onChange={(e) => setForm({ ...form, evidence_url: e.target.value })} className="w-full rounded-md border border-border bg-surface px-2 py-2" />
        </label>
        <button className="justify-self-start rounded-md bg-accent-strong px-4 py-2 font-semibold text-white">{t("claimSubmit")}</button>
      </form>
    </section>
  );
}
