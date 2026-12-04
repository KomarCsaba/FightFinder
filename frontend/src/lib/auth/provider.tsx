"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { SupabaseClient } from "@supabase/supabase-js";

// Supabase JS is ~70 kB; load it lazily so public pages stay light.
const supabaseConfigured = !!(process.env.NEXT_PUBLIC_SUPABASE_URL && process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY);

/** Local development without a Supabase project: put a backend-signed test token in
 *  localStorage["ff-dev-token"] (see README). Disabled in production builds. */
const DEV_TOKEN_KEY = "ff-dev-token";
// Dev tokens: in `next dev`, or in an end-to-end test build (NEXT_PUBLIC_E2E_DEV_AUTH=1)
// that has no Supabase project. Production builds always configure Supabase, so the
// flag cannot turn this on there; the API still verifies every token's signature.
const devAuthAllowed =
  process.env.NODE_ENV === "development" ||
  (process.env.NEXT_PUBLIC_E2E_DEV_AUTH === "1" && !process.env.NEXT_PUBLIC_SUPABASE_URL);

interface AuthState {
  ready: boolean;
  configured: boolean;
  token: string | null;
  email: string | null;
  signInWithEmail: (email: string, redirectTo: string) => Promise<{ error?: string }>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [supabase, setSupabase] = useState<SupabaseClient | null>(null);
  const [ready, setReady] = useState(false);
  const [token, setToken] = useState<string | null>(null);
  const [email, setEmail] = useState<string | null>(null);

  useEffect(() => {
    if (supabaseConfigured && !supabase) {
      import("./supabase").then((m) => setSupabase(m.getSupabase()));
      return;
    }
    if (!supabase) {
      if (devAuthAllowed) {
        const t = window.localStorage.getItem(DEV_TOKEN_KEY);
        setToken(t);
        setEmail(t ? "dev@localhost" : null);
      }
      setReady(true);
      return;
    }
    supabase.auth.getSession().then(({ data }) => {
      setToken(data.session?.access_token ?? null);
      setEmail(data.session?.user.email ?? null);
      setReady(true);
    });
    const { data } = supabase.auth.onAuthStateChange((_event, session) => {
      setToken(session?.access_token ?? null);
      setEmail(session?.user.email ?? null);
    });
    return () => data.subscription.unsubscribe();
  }, [supabase]);

  const signInWithEmail = useCallback(
    async (address: string, redirectTo: string) => {
      if (!supabase) return { error: "not_configured" };
      const { error } = await supabase.auth.signInWithOtp({
        email: address,
        options: { emailRedirectTo: redirectTo },
      });
      return error ? { error: error.message } : {};
    },
    [supabase],
  );

  const signOut = useCallback(async () => {
    if (supabase) await supabase.auth.signOut();
    else window.localStorage.removeItem(DEV_TOKEN_KEY);
    setToken(null);
    setEmail(null);
  }, [supabase]);

  const value = useMemo(
    () => ({ ready, configured: supabaseConfigured || devAuthAllowed, token, email, signInWithEmail, signOut }),
    [ready, token, email, signInWithEmail, signOut],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
