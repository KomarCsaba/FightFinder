"use client";

import { useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { LocateFixed, X } from "lucide-react";

/** Puts the user's coordinates into the URL (rounded to ~100 m). Nothing is stored server-side. */
export function LocationButton({ labels }: { labels: { use: string; set: string; clear: string } }) {
  const router = useRouter();
  const params = useSearchParams();
  const [busy, setBusy] = useState(false);
  const hasOrigin = params.has("lat") && params.has("lng");

  const update = (mut: (p: URLSearchParams) => void) => {
    const p = new URLSearchParams(params.toString());
    mut(p);
    router.push(`?${p.toString()}`);
  };

  if (hasOrigin) {
    return (
      <div className="flex items-center gap-2 text-sm text-emerald-700 dark:text-emerald-400">
        <LocateFixed size={16} aria-hidden /> {labels.set}
        <button
          type="button"
          className="inline-flex items-center gap-1 text-muted hover:text-fg"
          onClick={() =>
            update((p) => {
              p.delete("lat");
              p.delete("lng");
              p.delete("max_travel_minutes");
              if (p.get("sort") === "travel") p.delete("sort");
            })
          }
        >
          <X size={14} aria-hidden /> {labels.clear}
        </button>
      </div>
    );
  }
  return (
    <button
      type="button"
      disabled={busy}
      className="inline-flex items-center gap-2 rounded-md border border-border px-3 py-2 text-sm hover:border-accent disabled:opacity-50"
      onClick={() => {
        if (!navigator.geolocation) return;
        setBusy(true);
        navigator.geolocation.getCurrentPosition(
          (pos) => {
            setBusy(false);
            update((p) => {
              p.set("lat", pos.coords.latitude.toFixed(3));
              p.set("lng", pos.coords.longitude.toFixed(3));
            });
          },
          () => setBusy(false),
          { maximumAge: 600_000, timeout: 10_000 },
        );
      }}
    >
      <LocateFixed size={16} aria-hidden /> {labels.use}
    </button>
  );
}
