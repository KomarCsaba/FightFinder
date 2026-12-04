"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { useAuth } from "@/lib/auth/provider";
import { apiFetch, HttpError, useApi } from "@/lib/auth/client-api";
import type { Me } from "@/lib/account-types";
import { ErrorNote, RequireAuth } from "@/components/require-auth";

type Stats = {
  classes_by_status: Record<string, number>;
  gyms: number;
  pending_changes: number;
  open_reports: number;
  pending_claims: number;
  failing_sources: number;
};
type Change = {
  id: number;
  gym_name: string;
  action: string;
  class_title: string | null;
  current: Record<string, unknown> | null;
  payload: Record<string, unknown>;
  reason: string | null;
};
type Report = { id: number; gym_id: number | null; class_template_id: number | null; category: string; message: string; created_at: string };
type ClaimRow = { id: number; gym_name: string; user_email: string | null; message: string; evidence_url: string | null; created_at: string };
type Source = { id: number; gym_id: number; kind: string; url: string | null; adapter: string | null; usage_permitted: boolean; is_active: boolean; last_status: string | null; last_success_at: string | null };

const TABS = ["changes", "reports", "claims", "sources"] as const;

export default function AdminPage() {
  return (
    <RequireAuth>
      <Admin />
    </RequireAuth>
  );
}

function Admin() {
  const t = useTranslations();
  const me = useApi<Me>("/me");
  const [tab, setTab] = useState<(typeof TABS)[number]>("changes");
  if (!me.data) return <p className="text-muted">{t("auth.loading")}</p>;
  if (me.data.role === "user") return <p className="text-muted">{t("admin.forbidden")}</p>;
  const isAdmin = me.data.role === "admin";
  const tabs = TABS.filter((x) => isAdmin || x === "changes" || x === "reports");
  return (
    <div className="space-y-6">
      <h1 className="font-display text-4xl font-bold uppercase">{t("admin.title")}</h1>
      <StatsPanel />
      <div role="tablist" className="flex gap-2 border-b border-border">
        {tabs.map((x) => (
          <button
            key={x}
            role="tab"
            aria-selected={tab === x}
            onClick={() => setTab(x)}
            className={`-mb-px border-b-2 px-3 py-2 text-sm ${tab === x ? "border-accent text-fg" : "border-transparent text-muted"}`}
          >
            {t(`admin.${x}`)}
          </button>
        ))}
      </div>
      {tab === "changes" && <Changes />}
      {tab === "reports" && <Reports />}
      {tab === "claims" && isAdmin && <Claims />}
      {tab === "sources" && isAdmin && <Sources />}
    </div>
  );
}

function StatsPanel() {
  const t = useTranslations();
  const { data } = useApi<Stats>("/admin/stats");
  if (!data) return null;
  const cards: [string, number][] = [
    [t("admin.changes"), data.pending_changes],
    [t("admin.reports"), data.open_reports],
    [t("admin.pendingClaims"), data.pending_claims],
    [t("admin.failingSources"), data.failing_sources],
  ];
  return (
    <div className="space-y-3">
      <dl className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {cards.map(([label, v]) => (
          <div key={label} className="rounded-lg border border-border bg-surface p-4">
            <dt className="text-sm text-muted">{label}</dt>
            <dd className={`font-display text-4xl font-bold ${v > 0 ? "text-accent" : ""}`}>{v}</dd>
          </div>
        ))}
      </dl>
      <p className="text-sm text-muted">
        {t("admin.byStatus")}:{" "}
        {Object.entries(data.classes_by_status)
          .map(([k, v]) => `${t(`status.${k}`)} ${v}`)
          .join(" · ")}
      </p>
    </div>
  );
}

function useAction(reload: () => Promise<void>) {
  const { token } = useAuth();
  const [err, setErr] = useState<string | null>(null);
  const act = async (path: string, body?: unknown) => {
    try {
      setErr(null);
      await apiFetch(token, path, { method: "POST", body: body ? JSON.stringify(body) : undefined });
      await reload();
    } catch (e) {
      setErr(e instanceof HttpError ? e.detail : String(e));
    }
  };
  return { act, err };
}

const btn = "rounded-md px-3 py-1 text-sm";

/** "19:30:00" and "19:30" are the same value; null/undefined render as a dash. */
function show(v: unknown): string {
  if (v === null || v === undefined || v === "") return "—";
  const s = String(v);
  return /^\d{2}:\d{2}:00$/.test(s) ? s.slice(0, 5) : s;
}

function Changes() {
  const t = useTranslations("admin");
  const { data, reload } = useApi<Change[]>("/admin/change-requests");
  const { act, err } = useAction(reload);
  if (data?.length === 0) return <p className="text-muted">{t("empty")}</p>;
  return (
    <ul className="space-y-3">
      {err && <ErrorNote detail={err} />}
      {data?.map((c) => (
        <li key={c.id} className="space-y-2 rounded-lg border border-border bg-surface p-4 text-sm">
          <p>
            <strong>{c.gym_name}</strong> · {c.class_title} · <code>{c.action}</code>
            {c.reason && <span className="text-muted"> · {c.reason}</span>}
          </p>
          {c.action === "update" && (
            <table className="text-xs">
              <thead>
                <tr className="text-muted">
                  <th className="pr-4 text-left" />
                  <th className="pr-4 text-left">{t("current")}</th>
                  <th className="text-left">{t("proposed")}</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(c.payload).map(([k, v]) => {
                  const cur = c.current?.[k];
                  const changed = show(cur) !== show(v);
                  return (
                    <tr key={k} className={changed ? "text-accent" : "text-muted"}>
                      <td className="pr-4">{k}</td>
                      <td className="pr-4">{show(cur)}</td>
                      <td>{show(v)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
          <div className="flex gap-2">
            <button className={`${btn} bg-emerald-600 text-white`} onClick={() => act(`/admin/change-requests/${c.id}/approve`)}>
              {t("approve")}
            </button>
            <button className={`${btn} border border-border`} onClick={() => act(`/admin/change-requests/${c.id}/reject`)}>
              {t("reject")}
            </button>
          </div>
        </li>
      ))}
    </ul>
  );
}

function Reports() {
  const t = useTranslations("admin");
  const { data, reload } = useApi<Report[]>("/admin/reports");
  const { act, err } = useAction(reload);
  if (data?.length === 0) return <p className="text-muted">{t("empty")}</p>;
  return (
    <ul className="space-y-3">
      {err && <ErrorNote detail={err} />}
      {data?.map((r) => (
        <li key={r.id} className="space-y-2 rounded-lg border border-border bg-surface p-4 text-sm">
          <p>
            <code>{r.category}</code> · gym #{r.gym_id ?? "—"} · class #{r.class_template_id ?? "—"} · {r.created_at.slice(0, 10)}
          </p>
          <p>{r.message}</p>
          <div className="flex gap-2">
            <button className={`${btn} bg-emerald-600 text-white`} onClick={() => act(`/admin/reports/${r.id}`, { status: "resolved" })}>
              {t("resolve")}
            </button>
            <button className={`${btn} border border-border`} onClick={() => act(`/admin/reports/${r.id}`, { status: "dismissed" })}>
              {t("dismiss")}
            </button>
          </div>
        </li>
      ))}
    </ul>
  );
}

function Claims() {
  const t = useTranslations("admin");
  const { data, reload } = useApi<ClaimRow[]>("/admin/claims");
  const { act, err } = useAction(reload);
  if (data?.length === 0) return <p className="text-muted">{t("empty")}</p>;
  return (
    <ul className="space-y-3">
      {err && <ErrorNote detail={err} />}
      {data?.map((c) => (
        <li key={c.id} className="space-y-2 rounded-lg border border-border bg-surface p-4 text-sm">
          <p>
            <strong>{c.gym_name}</strong> ← {c.user_email} · {c.created_at.slice(0, 10)}
          </p>
          <p>{c.message}</p>
          {c.evidence_url && (
            <a href={c.evidence_url} rel="noopener noreferrer nofollow" target="_blank" className="text-accent underline">
              {c.evidence_url}
            </a>
          )}
          <div className="flex gap-2">
            <button className={`${btn} bg-emerald-600 text-white`} onClick={() => act(`/admin/claims/${c.id}/approve`)}>
              {t("approve")}
            </button>
            <button className={`${btn} border border-border`} onClick={() => act(`/admin/claims/${c.id}/reject`)}>
              {t("reject")}
            </button>
          </div>
        </li>
      ))}
    </ul>
  );
}

function Sources() {
  const { data } = useApi<Source[]>("/admin/sources");
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="text-left text-muted">
          <tr>
            <th className="p-2">#</th>
            <th className="p-2">gym</th>
            <th className="p-2">kind</th>
            <th className="p-2">adapter</th>
            <th className="p-2">permitted</th>
            <th className="p-2">status</th>
            <th className="p-2">last success</th>
          </tr>
        </thead>
        <tbody>
          {data?.map((s) => (
            <tr key={s.id} className="border-t border-border">
              <td className="p-2">{s.id}</td>
              <td className="p-2">{s.gym_id}</td>
              <td className="p-2">{s.kind}</td>
              <td className="p-2">{s.adapter ?? "—"}</td>
              <td className="p-2">{s.usage_permitted ? "✓" : "✗"}</td>
              <td className={`p-2 ${s.last_status === "error" || s.last_status === "suspicious" ? "text-rose-400" : ""}`}>{s.last_status ?? "—"}</td>
              <td className="p-2">{s.last_success_at?.slice(0, 16).replace("T", " ") ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
