"use client";

import { useTranslations } from "next-intl";
import { Link } from "@/i18n/routing";
import { useApi } from "@/lib/auth/client-api";
import { ErrorNote, RequireAuth } from "@/components/require-auth";

type OwnedGym = { id: number; slug: string; name: string; role: string };

export default function OwnerIndex() {
  return (
    <RequireAuth>
      <GymList />
    </RequireAuth>
  );
}

function GymList() {
  const t = useTranslations("owner");
  const { data, error } = useApi<OwnedGym[]>("/owner/gyms");
  return (
    <div className="space-y-6">
      <h1 className="font-display text-4xl font-bold uppercase">{t("title")}</h1>
      {error && <ErrorNote detail={error.detail} />}
      {data?.length === 0 && (
        <p className="text-muted">
          {t("none")}{" "}
          <Link href="/account" className="text-accent">
            →
          </Link>
        </p>
      )}
      <ul className="grid gap-3 md:grid-cols-2">
        {data?.map((g) => (
          <li key={g.id}>
            <Link href={`/owner/${g.id}`} className="block rounded-lg border border-border bg-surface p-4 font-display text-2xl font-bold hover:border-accent">
              {g.name}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
