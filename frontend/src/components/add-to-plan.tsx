"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { Link } from "@/i18n/routing";
import { useAuth } from "@/lib/auth/provider";
import { apiFetch } from "@/lib/auth/client-api";
import type { PersonalPlan } from "@/lib/account-types";

export function AddToPlanButton({ templateId }: { templateId: number }) {
  const t = useTranslations("plan");
  const { ready, configured, token } = useAuth();
  const [plans, setPlans] = useState<PersonalPlan[] | null>(null);
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);
  const cls = "rounded px-2 py-0.5 text-xs border border-border hover:border-accent disabled:opacity-50";
  if (!ready || !configured) return null;
  if (!token)
    return (
      <Link href="/login" className={cls}>
        {t("add")}
      </Link>
    );
  if (done) return <span className="px-2 py-0.5 text-xs text-emerald-700 dark:text-emerald-400">{t("added")}</span>;

  const add = async (planId: number) => {
    setBusy(true);
    try {
      await apiFetch(token, `/me/plans/${planId}/items`, {
        method: "POST",
        body: JSON.stringify({ class_template_id: templateId }),
      });
      setDone(true);
    } finally {
      setBusy(false);
    }
  };

  const start = async () => {
    setBusy(true);
    try {
      let list = await apiFetch<PersonalPlan[]>(token, "/me/plans");
      if (list.length === 0) {
        list = [await apiFetch<PersonalPlan>(token, "/me/plans", { method: "POST", body: JSON.stringify({ name: t("defaultName") }) })];
      }
      if (list.length === 1) await add(list[0].id);
      else setPlans(list);
    } finally {
      setBusy(false);
    }
  };

  if (plans)
    return (
      <select
        aria-label={t("choose")}
        className="rounded border border-border bg-bg px-1 text-xs"
        defaultValue=""
        onChange={(e) => e.target.value && add(Number(e.target.value))}
      >
        <option value="" disabled>
          {t("choose")}
        </option>
        {plans.map((p) => (
          <option key={p.id} value={p.id}>
            {p.name}
          </option>
        ))}
      </select>
    );
  return (
    <button type="button" className={cls} onClick={start} disabled={busy}>
      {t("add")}
    </button>
  );
}
