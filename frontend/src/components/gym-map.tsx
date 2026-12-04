"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { LocateFixed, MapPin } from "lucide-react";
import type { Map as MlMap, Marker } from "maplibre-gl";
import { Link } from "@/i18n/routing";
import type { MapPoint, SportRef } from "@/lib/types";
import { type AppLocale, sportName } from "@/lib/format";
import "maplibre-gl/dist/maplibre-gl.css";

type Ml = typeof import("maplibre-gl");
const loadMl = () => import("maplibre-gl").then((m) => ((m as unknown as { default?: Ml }).default ?? m) as Ml);

const BUDAPEST: [number, number] = [19.0402, 47.4979];

function escapeHtml(s: string) {
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
}

export function GymMap({ points, styleUrl }: { points: MapPoint[]; styleUrl: string }) {
  const t = useTranslations("map");
  const locale = useLocale() as AppLocale;
  const el = useRef<HTMLDivElement>(null);
  const map = useRef<MlMap | null>(null);
  const markers = useRef<Marker[]>([]);
  const [sport, setSport] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  const [locating, setLocating] = useState(false);

  const sports = useMemo(() => {
    const m = new Map<string, SportRef>();
    points.forEach((p) => p.sports.forEach((s) => m.set(s.slug, s)));
    return [...m.values()].sort((a, b) => sportName(a, locale).localeCompare(sportName(b, locale), locale));
  }, [points, locale]);

  const visible = useMemo(
    () => (sport ? points.filter((p) => p.sports.some((s) => s.slug === sport)) : points),
    [points, sport],
  );

  // Create the map once; maplibre is loaded lazily so other pages don't pay for it.
  useEffect(() => {
    let cancelled = false;
    loadMl()
      .then((maplibregl) => {
        if (cancelled || !el.current) return;
        const m = new maplibregl.Map({
          container: el.current,
          style: styleUrl,
          center: BUDAPEST,
          zoom: 11,
          attributionControl: { compact: true },
          cooperativeGestures: true,
        });
        m.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
        m.on("error", (e) => {
          // Tile/style failures: markers still work; tell the user the base map is missing.
          if (String(e.error?.message ?? "").match(/style|Failed to fetch|NetworkError/i)) setFailed(true);
        });
        map.current = m;
        setMarkersFor(maplibregl, m);
      })
      .catch(() => setFailed(true));
    return () => {
      cancelled = true;
      map.current?.remove();
      map.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [styleUrl]);

  function setMarkersFor(maplibregl: Ml, m: MlMap) {
    markers.current.forEach((mk) => mk.remove());
    markers.current = visible.map((p) => {
      const color = (sport && p.sports.find((s) => s.slug === sport)?.color) || p.sports[0]?.color || "#ff4d24";
      const dot = document.createElement("button");
      dot.type = "button";
      dot.className = "ff-marker";
      dot.style.background = color;
      dot.setAttribute("aria-label", `${p.gym_name} – ${p.address}`);
      const html = `<div class="ff-popup"><strong>${escapeHtml(p.gym_name)}</strong>
        <div>${escapeHtml(p.location_name)} · ${escapeHtml(p.address)}</div>
        <div>${p.sports.map((s) => escapeHtml(sportName(s, locale))).join(", ")}</div>
        <a href="/${locale}/gyms/${encodeURIComponent(p.gym_slug)}">${escapeHtml(t("open"))} →</a></div>`;
      return new maplibregl.Marker({ element: dot })
        .setLngLat([p.longitude, p.latitude])
        .setPopup(new maplibregl.Popup({ offset: 14, closeButton: false }).setHTML(html))
        .addTo(m);
    });
    if (visible.length > 1) {
      const lngs = visible.map((p) => p.longitude);
      const lats = visible.map((p) => p.latitude);
      m.fitBounds(
        [
          [Math.min(...lngs), Math.min(...lats)],
          [Math.max(...lngs), Math.max(...lats)],
        ],
        { padding: 60, maxZoom: 14, duration: 0 },
      );
    }
  }

  useEffect(() => {
    if (!map.current) return;
    loadMl().then((maplibregl) => map.current && setMarkersFor(maplibregl, map.current));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [visible]);

  const locate = () => {
    if (!navigator.geolocation) return;
    setLocating(true);
    // Position is used only to move the map in this browser; it is never sent anywhere.
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLocating(false);
        map.current?.flyTo({ center: [pos.coords.longitude, pos.coords.latitude], zoom: 13 });
      },
      () => setLocating(false),
      { maximumAge: 300_000, timeout: 10_000 },
    );
  };

  const chip = (active: boolean) =>
    `rounded-full border px-3 py-1 text-sm ${active ? "border-accent bg-accent-strong text-white" : "border-border bg-surface text-muted hover:text-fg"}`;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2" role="group" aria-label={t("filter")}>
        <button className={chip(sport === null)} aria-pressed={sport === null} onClick={() => setSport(null)}>
          {t("all")}
        </button>
        {sports.map((s) => (
          <button key={s.slug} className={chip(sport === s.slug)} aria-pressed={sport === s.slug} onClick={() => setSport(s.slug)}>
            {sportName(s, locale)}
          </button>
        ))}
        <button onClick={locate} disabled={locating} className="ml-auto inline-flex items-center gap-1 rounded-md border border-border px-3 py-1 text-sm disabled:opacity-50">
          <LocateFixed size={14} aria-hidden /> {t("nearMe")}
        </button>
      </div>
      <div className="relative">
        <div ref={el} className="h-[60vh] min-h-80 overflow-hidden rounded-lg border border-border bg-surface-2" aria-label={t("title")} role="region" />
        {failed && (
          <p className="absolute inset-x-0 top-2 mx-auto w-fit rounded bg-bg/90 px-3 py-1 text-xs text-muted">{t("tilesFailed")}</p>
        )}
      </div>
      <p className="text-sm text-muted">{t("count", { count: visible.length })}</p>
      {/* Same content as a list: works without the map and for screen readers. */}
      <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {visible.map((p) => (
          <li key={p.location_id} className="rounded-md border border-border bg-surface p-3 text-sm">
            <Link href={`/gyms/${p.gym_slug}`} className="font-semibold hover:text-accent">
              {p.gym_name}
            </Link>
            <div className="flex items-start gap-1 text-muted">
              <MapPin size={14} aria-hidden className="mt-0.5 shrink-0" />
              {p.location_name} · {p.address}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
