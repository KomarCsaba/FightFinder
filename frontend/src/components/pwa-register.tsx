"use client";

import { useEffect } from "react";
import { registerServiceWorker } from "@/lib/push";

/** Registers the service worker in production builds (offline fallback, push). */
export function PwaRegister() {
  useEffect(() => {
    if (process.env.NODE_ENV !== "production") return;
    registerServiceWorker().catch(() => undefined);
  }, []);
  return null;
}
