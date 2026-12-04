"use client";

import { useEffect, useState } from "react";
import { useFormatter, useNow, useTranslations } from "next-intl";
import { RequireAuth, ErrorNote } from "@/components/require-auth";
import { useAuth } from "@/lib/auth/provider";
import { apiFetch, HttpError, useApi } from "@/lib/auth/client-api";
import type { Me, NotificationList, NotificationSettings } from "@/lib/account-types";
import { currentSubscription, disablePush, enablePush, pushSupported } from "@/lib/push";
import { NOTIFICATIONS_CHANGED } from "@/components/notification-bell";

export default function NotificationsPage() {
  return (
    <RequireAuth>
      <Notifications />
    </RequireAuth>
  );
}

function Notifications() {
  const t = useTranslations("notifications");
  const format = useFormatter();
  const now = useNow({ updateInterval: 60_000 });
  const { token } = useAuth();
  const list = useApi<NotificationList>("/me/notifications?limit=50");
  const [err, setErr] = useState<string | null>(null);

  const markAll = async () => {
    try {
      await apiFetch(token, "/me/notifications/read-all", { method: "POST" });
      await list.reload();
      window.dispatchEvent(new Event(NOTIFICATIONS_CHANGED));
    } catch (e) {
      setErr(e instanceof HttpError ? e.detail : String(e));
    }
  };

  const open = async (id: number, url: string | null, read: boolean) => {
    if (!read) await apiFetch(token, `/me/notifications/${id}/read`, { method: "POST" }).catch(() => undefined);
    if (url) window.location.href = url.replace(/^https?:\/\/[^/]+/, "");
    else {
      await list.reload();
      window.dispatchEvent(new Event(NOTIFICATIONS_CHANGED));
    }
  };

  return (
    <div className="space-y-10">
      <header className="flex flex-wrap items-baseline justify-between gap-2">
        <h1 className="font-display text-4xl font-bold uppercase">{t("title")}</h1>
        {!!list.data?.unread && (
          <button onClick={markAll} className="rounded-md border border-border px-3 py-1.5 text-sm">
            {t("markAll")}
          </button>
        )}
      </header>
      {err && <ErrorNote detail={err} />}

      <section aria-label={t("title")}>
        {list.data?.items.length === 0 && <p className="text-muted">{t("empty")}</p>}
        <ul className="divide-y divide-border rounded-lg border border-border bg-surface">
          {list.data?.items.map((n) => (
            <li key={n.id}>
              <button
                onClick={() => open(n.id, n.url, !!n.read_at)}
                className="flex w-full gap-3 p-4 text-left hover:bg-surface-2"
              >
                <span
                  aria-hidden
                  className={`mt-1.5 size-2 shrink-0 rounded-full ${n.read_at ? "bg-transparent" : "bg-accent-strong"}`}
                />
                <span className="space-y-1">
                  <span className="block font-semibold">
                    {!n.read_at && <span className="sr-only">{t("unread")}: </span>}
                    {n.title}
                  </span>
                  <span className="block text-sm text-muted">{n.body}</span>
                  <time className="block text-xs text-muted" dateTime={n.created_at}>
                    {format.relativeTime(new Date(n.created_at), now)}
                  </time>
                </span>
              </button>
            </li>
          ))}
        </ul>
      </section>

      <SettingsSection onError={setErr} />
    </div>
  );
}

function SettingsSection({ onError }: { onError: (e: string | null) => void }) {
  const t = useTranslations("notifications");
  const { token } = useAuth();
  const me = useApi<Me>("/me");
  const settings = useApi<NotificationSettings>("/me/notification-settings");
  const [thisDevice, setThisDevice] = useState<boolean | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    currentSubscription().then((s) => setThisDevice(!!s)).catch(() => setThisDevice(false));
  }, []);

  const save = async (patch: Partial<NotificationSettings>) => {
    try {
      onError(null);
      settings.setData(
        await apiFetch<NotificationSettings>(token, "/me/notification-settings", { method: "PUT", body: JSON.stringify(patch) }),
      );
    } catch (e) {
      onError(e instanceof HttpError ? e.detail : String(e));
    }
  };

  const togglePush = async () => {
    setBusy(true);
    try {
      onError(null);
      if (thisDevice) {
        await disablePush(token);
        setThisDevice(false);
      } else {
        const r = await enablePush(token);
        if (r === "denied") onError(t("pushDenied"));
        setThisDevice(r === "granted");
      }
      await settings.reload();
    } catch (e) {
      onError(e instanceof HttpError ? e.detail : String(e));
    } finally {
      setBusy(false);
    }
  };

  const s = settings.data;
  if (!s) return null;
  const isOwner = (me.data?.memberships.length ?? 0) > 0;
  return (
    <section className="space-y-4">
      <h2 className="font-display text-2xl font-bold uppercase">{t("settings")}</h2>
      <p className="max-w-2xl text-sm text-muted">{t("settingsIntro")}</p>
      <div className="max-w-xl space-y-3 text-sm">
        <Toggle label={t("email")} checked={s.email_enabled} onChange={(v) => save({ email_enabled: v })} />
        <Toggle label={t("push")} checked={s.push_enabled} onChange={(v) => save({ push_enabled: v })} />
        {isOwner && (
          <Toggle label={t("ownerReminders")} checked={s.owner_reminders} onChange={(v) => save({ owner_reminders: v })} />
        )}
      </div>
      <div className="space-y-2 text-sm">
        {!s.push_available ? (
          <p className="text-muted">{t("pushNotConfigured")}</p>
        ) : !pushSupported() ? (
          <p className="text-muted">{t("pushUnsupported")}</p>
        ) : (
          <button
            disabled={busy || thisDevice === null}
            onClick={togglePush}
            className="rounded-md border border-border px-3 py-1.5 disabled:opacity-50"
          >
            {thisDevice ? t("pushDisableDevice") : t("pushEnableDevice")}
          </button>
        )}
        {s.push_devices > 0 && <p className="text-muted">{t("pushDevices", { count: s.push_devices })}</p>}
      </div>
    </section>
  );
}

function Toggle({ label, checked, onChange }: { label: string; checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <label className="flex items-center justify-between gap-4 rounded-md border border-border bg-surface px-3 py-2">
      <span>{label}</span>
      <input type="checkbox" role="switch" checked={checked} onChange={(e) => onChange(e.target.checked)} className="size-4 accent-[var(--accent)]" />
    </label>
  );
}
