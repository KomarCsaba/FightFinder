"use client";

import { useTranslations } from "next-intl";
import { Link } from "@/i18n/routing";
import { useAuth } from "@/lib/auth/provider";

export function RequireAuth({ children }: { children: React.ReactNode }) {
  const t = useTranslations("auth");
  const { ready, token, configured } = useAuth();
  if (!ready) return <p className="text-muted">{t("loading")}</p>;
  if (!configured) return <p className="text-muted">{t("notConfigured")}</p>;
  if (!token)
    return (
      <div className="space-y-3 py-8">
        <p>{t("required")}</p>
        <Link href="/login" className="inline-block rounded-md bg-accent-strong px-4 py-2 font-semibold text-white">
          {t("login")}
        </Link>
      </div>
    );
  return <>{children}</>;
}

export function ErrorNote({ detail }: { detail: string }) {
  const t = useTranslations("auth");
  return <p className="text-sm text-rose-700 dark:text-rose-400">{t("error", { detail })}</p>;
}
