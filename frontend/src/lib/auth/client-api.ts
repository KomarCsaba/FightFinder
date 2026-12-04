"use client";

import { useCallback, useEffect, useState } from "react";
import { useAuth } from "./provider";

export class HttpError extends Error {
  constructor(
    public status: number,
    public detail: string,
  ) {
    super(`${status}: ${detail}`);
  }
}

/** Authenticated browser call to /api/v1 (proxied to FastAPI by next.config rewrites). */
export async function apiFetch<T>(token: string | null, path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  const res = await fetch(`/api/v1${path}`, { ...init, headers });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* not JSON */
    }
    throw new HttpError(res.status, detail);
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

/** Load an authenticated resource; `reload()` refetches after mutations. */
export function useApi<T>(path: string | null) {
  const { token, ready } = useAuth();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<HttpError | null>(null);
  const [loading, setLoading] = useState(true);

  const reload = useCallback(async () => {
    if (!ready) return;
    if (!path || !token) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      setData(await apiFetch<T>(token, path));
      setError(null);
    } catch (e) {
      setError(e instanceof HttpError ? e : new HttpError(0, String(e)));
    } finally {
      setLoading(false);
    }
  }, [path, token, ready]);

  useEffect(() => {
    void reload();
  }, [reload]);

  return { data, error, loading, reload, setData };
}
