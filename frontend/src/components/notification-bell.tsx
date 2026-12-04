"use client";

import { useEffect } from "react";
import { useTranslations } from "next-intl";
import { Bell } from "lucide-react";
import { Link } from "@/i18n/routing";
import { useApi } from "@/lib/auth/client-api";
import type { NotificationList } from "@/lib/account-types";

/** Fired after notifications are marked read so the header badge refreshes at once. */
export const NOTIFICATIONS_CHANGED = "ff:notifications-changed";

export function NotificationBell() {
  const t = useTranslations("notifications");
  const { data, reload } = useApi<NotificationList>("/me/notifications?limit=1");
  useEffect(() => {
    const id = setInterval(() => void reload(), 120_000);
    const onFocus = () => void reload();
    window.addEventListener("focus", onFocus);
    window.addEventListener(NOTIFICATIONS_CHANGED, onFocus);
    return () => {
      clearInterval(id);
      window.removeEventListener("focus", onFocus);
      window.removeEventListener(NOTIFICATIONS_CHANGED, onFocus);
    };
  }, [reload]);
  const unread = data?.unread ?? 0;
  return (
    <Link
      href="/notifications"
      className="relative inline-flex items-center text-muted hover:text-fg"
    >
      <Bell size={18} aria-hidden />
      <span className="sr-only">{unread ? t("bellUnread", { count: unread }) : t("title")}</span>
      {unread > 0 && (
        <span aria-hidden className="absolute -top-1.5 -right-2 min-w-4 rounded-full bg-accent-strong px-1 text-center text-[10px] leading-4 font-bold text-white">
          {unread > 9 ? "9+" : unread}
        </span>
      )}
    </Link>
  );
}
