"use client";

import { useEffect, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useAuth } from "@/lib/auth/provider";
import { useRouter } from "@/i18n/routing";

export default function LoginPage() {
  const t = useTranslations("auth");
  const locale = useLocale();
  const router = useRouter();
  const { configured, token, signInWithEmail } = useAuth();
  const [email, setEmail] = useState("");
  const [state, setState] = useState<"idle" | "sending" | "sent" | "error">("idle");
  const [error, setError] = useState("");

  useEffect(() => {
    if (token) router.replace("/account");
  }, [token, router]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setState("sending");
    const res = await signInWithEmail(email, `${window.location.origin}/${locale}/account`);
    if (res.error) {
      setError(res.error);
      setState("error");
    } else setState("sent");
  }

  return (
    <div className="mx-auto max-w-md space-y-4 py-8">
      <h1 className="font-display text-4xl font-bold uppercase">{t("title")}</h1>
      {!configured ? (
        <p className="text-muted">{t("notConfigured")}</p>
      ) : state === "sent" ? (
        <p className="rounded-md border border-emerald-500/40 bg-emerald-500/10 p-4">{t("sent")}</p>
      ) : (
        <form onSubmit={submit} className="space-y-3">
          <p className="text-muted">{t("intro")}</p>
          <label className="block text-sm">
            <span className="text-muted">{t("email")}</span>
            <input
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-md border border-border bg-surface px-3 py-2"
            />
          </label>
          {state === "error" && <p className="text-sm text-rose-700 dark:text-rose-400">{t("error", { detail: error })}</p>}
          <button disabled={state === "sending"} className="w-full rounded-md bg-accent-strong py-2 font-semibold text-white disabled:opacity-60">
            {t("send")}
          </button>
        </form>
      )}
    </div>
  );
}
