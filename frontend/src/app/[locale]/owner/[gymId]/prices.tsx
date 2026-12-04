"use client";

import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Pencil, Trash2 } from "lucide-react";
import type { OwnerGym, OwnerPlan } from "@/lib/account-types";
import { type AppLocale, formatHuf } from "@/lib/format";

type Call = (path: string, init: RequestInit) => Promise<boolean>;
type Draft = { name: string; kind: OwnerPlan["kind"]; price_huf: string; sessions: string; validity_days: string; is_student: boolean };

const EMPTY: Draft = { name: "", kind: "drop_in", price_huf: "", sessions: "", validity_days: "", is_student: false };
const input = "w-full rounded-md border border-border bg-surface px-2 py-1.5 text-sm";

function toDraft(p: OwnerPlan): Draft {
  return {
    name: p.name,
    kind: p.kind,
    price_huf: String(Math.round(Number(p.price_huf))),
    sessions: p.sessions ? String(p.sessions) : "",
    validity_days: p.validity_days ? String(p.validity_days) : "",
    is_student: p.is_student,
  };
}

function PlanForm({ initial, onSave, onCancel }: { initial: Draft; onSave: (d: Draft) => Promise<boolean>; onCancel?: () => void }) {
  const t = useTranslations("prices");
  const tk = useTranslations("gyms.kinds");
  const [d, setD] = useState(initial);
  const set = (patch: Partial<Draft>) => setD({ ...d, ...patch });
  return (
    <form
      className="grid gap-2 rounded-md border border-border bg-surface p-3 sm:grid-cols-6"
      onSubmit={async (e) => {
        e.preventDefault();
        if ((await onSave(d)) && !onCancel) setD(EMPTY);
      }}
    >
      <label className="text-sm sm:col-span-2">
        <span className="text-muted">{t("name")}</span>
        <input required maxLength={200} className={input} value={d.name} onChange={(e) => set({ name: e.target.value })} placeholder={t("namePlaceholder")} />
      </label>
      <label className="text-sm">
        <span className="text-muted">{t("kind")}</span>
        <select className={input} value={d.kind} onChange={(e) => set({ kind: e.target.value as Draft["kind"] })}>
          {(["drop_in", "pass", "unlimited"] as const).map((k) => (
            <option key={k} value={k}>
              {tk(k)}
            </option>
          ))}
        </select>
      </label>
      <label className="text-sm">
        <span className="text-muted">{t("price")}</span>
        <input required type="number" min={0} max={1000000} step={100} inputMode="numeric" className={input} value={d.price_huf} onChange={(e) => set({ price_huf: e.target.value })} />
      </label>
      {d.kind === "pass" && (
        <label className="text-sm">
          <span className="text-muted">{t("sessions")}</span>
          <input required type="number" min={1} max={200} className={input} value={d.sessions} onChange={(e) => set({ sessions: e.target.value })} />
        </label>
      )}
      {d.kind !== "drop_in" && (
        <label className="text-sm">
          <span className="text-muted">{t("validity")}</span>
          <input required={d.kind === "unlimited"} type="number" min={1} max={400} className={input} value={d.validity_days} onChange={(e) => set({ validity_days: e.target.value })} />
        </label>
      )}
      <label className="flex items-center gap-2 text-sm sm:col-span-2">
        <input type="checkbox" checked={d.is_student} onChange={(e) => set({ is_student: e.target.checked })} />
        {t("student")}
      </label>
      <div className="flex items-end gap-2 sm:col-span-6">
        <button className="rounded-md bg-accent-strong px-3 py-1.5 text-sm font-semibold text-white">{onCancel ? t("save") : t("add")}</button>
        {onCancel && (
          <button type="button" onClick={onCancel} className="rounded-md border border-border px-3 py-1.5 text-sm">
            {t("cancel")}
          </button>
        )}
      </div>
    </form>
  );
}

function body(d: Draft, sportSlugs: string[] = []) {
  return JSON.stringify({
    name: d.name.trim(),
    kind: d.kind,
    price_huf: Number(d.price_huf),
    sessions: d.kind === "pass" ? Number(d.sessions) : null,
    validity_days: d.kind !== "drop_in" && d.validity_days ? Number(d.validity_days) : null,
    is_student: d.is_student,
    sport_slugs: sportSlugs,
  });
}

export function Prices({ gym, call }: { gym: OwnerGym; call: Call }) {
  const t = useTranslations("prices");
  const tk = useTranslations("gyms.kinds");
  const locale = useLocale() as AppLocale;
  const [editing, setEditing] = useState<number | null>(null);
  return (
    <section className="space-y-3">
      <h2 className="font-display text-2xl font-bold uppercase">{t("title")}</h2>
      <p className="max-w-2xl text-sm text-muted">{t("intro")}</p>
      <ul className="max-w-3xl space-y-1 text-sm">
        {gym.plans.map((p) =>
          editing === p.id ? (
            <li key={p.id}>
              <PlanForm
                initial={toDraft(p)}
                onCancel={() => setEditing(null)}
                onSave={async (d) => {
                  const ok = await call(`/owner/plans/${p.id}`, { method: "PUT", body: body(d, p.sport_slugs) });
                  if (ok) setEditing(null);
                  return ok;
                }}
              />
            </li>
          ) : (
            <li key={p.id} className="flex items-center gap-3 border-b border-border py-1.5">
              <span className="flex-1">
                {p.name}{" "}
                <span className="text-xs text-muted">
                  {tk(p.kind)}
                  {p.sessions ? ` · ${t("sessionsShort", { count: p.sessions })}` : ""}
                  {p.validity_days ? ` · ${t("daysShort", { count: p.validity_days })}` : ""}
                  {p.is_student ? ` · ${t("studentShort")}` : ""}
                </span>
              </span>
              <span className="font-semibold">{formatHuf(p.price_huf, locale)}</span>
              <button aria-label={`${t("edit")}: ${p.name}`} onClick={() => setEditing(p.id)} className="text-muted hover:text-fg">
                <Pencil size={14} aria-hidden />
              </button>
              <button
                aria-label={`${t("delete")}: ${p.name}`}
                onClick={() => confirm(t("deleteConfirm", { name: p.name })) && call(`/owner/plans/${p.id}`, { method: "DELETE" })}
                className="text-muted hover:text-rose-400"
              >
                <Trash2 size={14} aria-hidden />
              </button>
            </li>
          ),
        )}
      </ul>
      <details className="max-w-3xl">
        <summary className="cursor-pointer text-sm text-accent">{t("new")}</summary>
        <div className="mt-2">
          <PlanForm initial={EMPTY} onSave={(d) => call(`/owner/gyms/${gym.id}/plans`, { method: "POST", body: body(d) })} />
        </div>
      </details>
    </section>
  );
}

export function EmbedSnippet({ slug }: { slug: string }) {
  const t = useTranslations("embed");
  const locale = useLocale();
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [copied, setCopied] = useState(false);
  const origin = typeof window === "undefined" ? "" : window.location.origin;
  const src = `${origin}/embed/${slug}?lang=${locale}&theme=${theme}`;
  const code = `<iframe src="${src}" title="FightFinder" loading="lazy" style="width:100%;height:480px;border:0"></iframe>`;
  return (
    <section className="space-y-3">
      <h2 className="font-display text-2xl font-bold uppercase">{t("title")}</h2>
      <p className="max-w-2xl text-sm text-muted">{t("intro")}</p>
      <div className="flex gap-2 text-sm" role="group">
        {(["light", "dark"] as const).map((x) => (
          <button key={x} aria-pressed={theme === x} aria-label={t(x)} onClick={() => setTheme(x)} className={`rounded-md border px-3 py-1 ${theme === x ? "border-accent" : "border-border text-muted"}`}>
            {x === "light" ? "☀" : "☾"}
          </button>
        ))}
      </div>
      <div className="flex flex-wrap items-start gap-2">
        <code tabIndex={0} className="block max-w-full flex-1 overflow-x-auto rounded bg-surface-2 p-2 text-xs whitespace-nowrap">{code}</code>
        <button
          className="rounded-md border border-border px-3 py-1.5 text-sm"
          onClick={async () => {
            await navigator.clipboard.writeText(code);
            setCopied(true);
          }}
        >
          {copied ? t("copied") : t("copy")}
        </button>
      </div>
      <details>
        <summary className="cursor-pointer text-sm text-muted">{t("preview")}</summary>
        <iframe src={src} title="FightFinder" loading="lazy" className="mt-2 h-[480px] w-full rounded-md border border-border" />
      </details>
    </section>
  );
}
