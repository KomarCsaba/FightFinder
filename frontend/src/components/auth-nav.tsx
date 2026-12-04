"use client";

import { useTranslations } from "next-intl";
import { LogIn, ShieldCheck, Store, UserRound } from "lucide-react";
import { Link } from "@/i18n/routing";
import { useAuth } from "@/lib/auth/provider";
import { useApi } from "@/lib/auth/client-api";
import type { Me } from "@/lib/account-types";
import { NotificationBell } from "./notification-bell";

export function AuthNav() {
  const t = useTranslations("auth");
  const { ready, configured, token } = useAuth();
  const { data: me } = useApi<Me>(token ? "/me" : null);
  if (!ready || !configured) return null;
  if (!token) {
    return (
      <Link href="/login" className="inline-flex items-center gap-1 text-sm text-muted hover:text-fg">
        <LogIn size={16} aria-hidden /> {t("login")}
      </Link>
    );
  }
  const link = "inline-flex items-center gap-1 text-sm text-muted hover:text-fg";
  return (
    <div className="flex items-center gap-4">
      <NotificationBell />
      {me && me.role !== "user" && (
        <Link href="/admin" className={link}>
          <ShieldCheck size={16} aria-hidden /> <span className="hidden sm:inline">{t("admin")}</span>
        </Link>
      )}
      {me && me.memberships.length > 0 && (
        <Link href="/owner" className={link}>
          <Store size={16} aria-hidden /> <span className="hidden sm:inline">{t("owner")}</span>
        </Link>
      )}
      <Link href="/account" className={link}>
        <UserRound size={16} aria-hidden /> <span className="hidden sm:inline">{t("account")}</span>
      </Link>
    </div>
  );
}
