"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { useAuth } from "@/lib/auth/provider";
import { apiFetch, HttpError, useApi } from "@/lib/auth/client-api";
import { ErrorNote } from "@/components/require-auth";
import type { GymSummary } from "@/lib/types";

type Config = {
  parser: string;
  selector?: string;
  render_js?: boolean;
  wait_for?: string;
  sheet?: string;
  default_location?: string;
  ocr_lang?: string;
};
type Source = {
  id: number;
  gym_id: number;
  gym_name: string | null;
  kind: string;
  url: string | null;
  adapter: string | null;
  config: Config | null;
  notes: string | null;
  usage_permitted: boolean;
  is_active: boolean;
  last_status: string | null;
  last_success_at: string | null;
  last_report: { parsed?: number; valid?: number; created?: number; updated?: number; queued_for_review?: number; errors?: string[] } | null;
};
type Preview = {
  parsed: number;
  valid: number;
  trust?: string;
  errors: string[];
  items: { sport_slug: string; title: string; weekday: number; start_time: string; end_time: string; level: string; coach_name: string | null; location_slug: string | null }[];
};
type Options = { adapters: string[]; parsers: string[] };

const input = "w-full rounded-md border border-border bg-surface px-2 py-1.5 text-sm";
const btn = "rounded-md border border-border px-3 py-1 text-sm disabled:opacity-50";

function readBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result).split(",", 2)[1] ?? "");
    r.onerror = () => reject(r.error);
    r.readAsDataURL(file);
  });
}

export function Sources() {
  const t = useTranslations("sources");
  const { data, reload } = useApi<Source[]>("/admin/sources");
  const options = useApi<Options>("/admin/source-adapters");
  const [creating, setCreating] = useState(false);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="max-w-2xl text-sm text-muted">{t("intro")}</p>
        <button className={btn} onClick={() => setCreating((v) => !v)}>
          {creating ? t("cancel") : t("new")}
        </button>
      </div>
      {creating && options.data && (
        <NewSource
          options={options.data}
          onDone={async () => {
            setCreating(false);
            await reload();
          }}
        />
      )}
      {data?.length === 0 && <p className="text-muted">{t("empty")}</p>}
      {data?.map((s) => <SourceCard key={s.id} source={s} options={options.data} onChange={reload} />)}
    </div>
  );
}

function ConfigFields({ value, onChange, parsers }: { value: Config; onChange: (c: Config) => void; parsers: string[] }) {
  const t = useTranslations("sources");
  const set = (patch: Partial<Config>) => onChange({ ...value, ...patch });
  const isHtml = value.parser.startsWith("html");
  return (
    <div className="grid gap-2 sm:grid-cols-2">
      <label className="text-sm">
        <span className="text-muted">{t("format")}</span>
        <select className={input} value={value.parser} onChange={(e) => set({ parser: e.target.value })}>
          {parsers.map((p) => (
            <option key={p} value={p}>
              {t(`parsers.${p}`)}
            </option>
          ))}
        </select>
      </label>
      <label className="text-sm">
        <span className="text-muted">{t("defaultLocation")}</span>
        <input className={input} value={value.default_location ?? ""} onChange={(e) => set({ default_location: e.target.value || undefined })} placeholder="gym-location-slug" />
      </label>
      {isHtml && (
        <>
          <label className="text-sm">
            <span className="text-muted">{t("selector")}</span>
            <input className={input} value={value.selector ?? ""} onChange={(e) => set({ selector: e.target.value || undefined })} placeholder="table.timetable" />
          </label>
          <label className="flex items-end gap-2 text-sm">
            <input type="checkbox" checked={!!value.render_js} onChange={(e) => set({ render_js: e.target.checked || undefined })} />
            <span>{t("renderJs")}</span>
          </label>
        </>
      )}
      {value.parser === "xlsx" && (
        <label className="text-sm">
          <span className="text-muted">{t("sheet")}</span>
          <input className={input} value={value.sheet ?? ""} onChange={(e) => set({ sheet: e.target.value || undefined })} />
        </label>
      )}
    </div>
  );
}

function NewSource({ options, onDone }: { options: Options; onDone: () => Promise<void> }) {
  const t = useTranslations("sources");
  const { token } = useAuth();
  const gyms = useApi<GymSummary[]>("/gyms");
  const [gymId, setGymId] = useState("");
  const [url, setUrl] = useState("");
  const [adapter, setAdapter] = useState("");
  const [config, setConfig] = useState<Config>({ parser: "html_grid" });
  const [notes, setNotes] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const gym = gyms.data?.find((g) => String(g.id) === gymId);

  return (
    <form
      className="space-y-3 rounded-lg border border-border bg-surface p-4"
      onSubmit={async (e) => {
        e.preventDefault();
        try {
          await apiFetch(token, "/admin/sources", {
            method: "POST",
            body: JSON.stringify({
              gym_id: Number(gymId),
              url: url || null,
              adapter: adapter || null,
              config: adapter ? null : config,
              notes: notes || null,
            }),
          });
          await onDone();
        } catch (e) {
          setErr(e instanceof HttpError ? e.detail : String(e));
        }
      }}
    >
      {err && <ErrorNote detail={err} />}
      <div className="grid gap-2 sm:grid-cols-2">
        <label className="text-sm">
          <span className="text-muted">{t("gym")}</span>
          <select required className={input} value={gymId} onChange={(e) => setGymId(e.target.value)}>
            <option value="" />
            {gyms.data?.map((g) => (
              <option key={g.id} value={g.id}>
                {g.name}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm">
          <span className="text-muted">URL</span>
          <input type="url" className={input} value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://" />
        </label>
        {options.adapters.length > 0 && (
          <label className="text-sm">
            <span className="text-muted">{t("codeAdapter")}</span>
            <select className={input} value={adapter} onChange={(e) => setAdapter(e.target.value)}>
              <option value="">{t("noCodeAdapter")}</option>
              {options.adapters.map((a) => (
                <option key={a}>{a}</option>
              ))}
            </select>
          </label>
        )}
      </div>
      {!adapter && <ConfigFields value={config} onChange={setConfig} parsers={options.parsers} />}
      {gym && (
        <p className="text-xs text-muted">
          {t("locations")}: {gym.locations.map((l) => l.slug).join(", ")}
        </p>
      )}
      <label className="block text-sm">
        <span className="text-muted">{t("notes")}</span>
        <textarea className={input} rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder={t("notesPlaceholder")} />
      </label>
      <button className="rounded-md bg-accent-strong px-4 py-2 text-sm font-semibold text-white">{t("create")}</button>
    </form>
  );
}

function SourceCard({ source: s, options, onChange }: { source: Source; options: Options | null; onChange: () => Promise<void> }) {
  const t = useTranslations("sources");
  const { token } = useAuth();
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [config, setConfig] = useState<Config>(s.config ?? { parser: "html_grid" });
  const [notes, setNotes] = useState(s.notes ?? "");
  const [preview, setPreview] = useState<Preview | null>(null);
  const [runResult, setRunResult] = useState<string | null>(null);
  const configChanged = JSON.stringify(config) !== JSON.stringify(s.config ?? { parser: "html_grid" });

  const call = async <T,>(path: string, init: RequestInit): Promise<T | undefined> => {
    setBusy(true);
    setErr(null);
    try {
      return await apiFetch<T>(token, path, init);
    } catch (e) {
      setErr(e instanceof HttpError ? e.detail : String(e));
    } finally {
      setBusy(false);
    }
  };
  const patch = async (body: Record<string, unknown>) => {
    if (await call(`/admin/sources/${s.id}`, { method: "PATCH", body: JSON.stringify(body) })) await onChange();
  };
  const doPreview = async (file?: File) => {
    const body: Record<string, unknown> = { config: s.adapter && !configChanged ? null : config };
    if (file) body.content_base64 = await readBase64(file);
    const p = await call<Preview>(`/admin/sources/${s.id}/preview`, { method: "POST", body: JSON.stringify(body) });
    if (p) setPreview(p);
  };

  const failing = s.last_status === "error" || s.last_status === "suspicious";
  return (
    <article className="space-y-3 rounded-lg border border-border bg-surface p-4 text-sm">
      <header className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h3 className="font-semibold">
            #{s.id} {s.gym_name} · <span className="text-muted">{s.adapter ?? t(`parsers.${s.config?.parser ?? "none"}`)}</span>
          </h3>
          {s.url && (
            <a href={s.url} target="_blank" rel="noreferrer noopener" className="break-all text-xs text-muted underline">
              {s.url}
            </a>
          )}
        </div>
        <div className="flex items-center gap-2">
          <span className={`rounded px-2 py-0.5 text-xs ${s.usage_permitted ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-400" : "bg-amber-500/15 text-amber-700 dark:text-amber-400"}`}>
            {s.usage_permitted ? t("permitted") : t("notPermitted")}
          </span>
          {s.last_status && <span className={`text-xs ${failing ? "text-rose-700 dark:text-rose-400" : "text-muted"}`}>{s.last_status}</span>}
        </div>
      </header>
      {err && <ErrorNote detail={err} />}
      {s.last_report && (
        <p className="text-xs text-muted">
          {t("lastReport", {
            parsed: s.last_report.parsed ?? 0,
            valid: s.last_report.valid ?? 0,
            created: s.last_report.created ?? 0,
            updated: s.last_report.updated ?? 0,
            queued: s.last_report.queued_for_review ?? 0,
          })}
          {s.last_report.errors?.[0] && <span className="block text-rose-700 dark:text-rose-400">{s.last_report.errors[0]}</span>}
        </p>
      )}
      {!s.adapter && options && (
        <details>
          <summary className="cursor-pointer text-muted">{t("configure")}</summary>
          <div className="mt-2 space-y-2">
            <ConfigFields value={config} onChange={setConfig} parsers={options.parsers} />
            <button className={btn} disabled={!configChanged || busy} onClick={() => patch({ config })}>
              {t("saveConfig")}
            </button>
          </div>
        </details>
      )}
      <label className="block">
        <span className="text-muted">{t("notes")}</span>
        <textarea className={input} rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder={t("notesPlaceholder")} />
      </label>
      <div className="flex flex-wrap items-center gap-2">
        {notes !== (s.notes ?? "") && (
          <button className={btn} disabled={busy} onClick={() => patch({ notes })}>
            {t("saveNotes")}
          </button>
        )}
        <label className={`${btn} cursor-pointer`}>
          {t("previewFile")}
          <input type="file" className="sr-only" accept=".pdf,.png,.jpg,.jpeg,.webp,.xlsx,.csv,.html,.htm,.txt" onChange={(e) => e.target.files?.[0] && doPreview(e.target.files[0])} />
        </label>
        <button className={btn} disabled={busy || !s.usage_permitted || !s.url} onClick={() => doPreview()}>
          {t("previewUrl")}
        </button>
        {s.usage_permitted ? (
          <button className={btn} disabled={busy} onClick={() => patch({ usage_permitted: false })}>
            {t("revoke")}
          </button>
        ) : (
          <button className={btn} disabled={busy || !notes.trim()} onClick={() => patch({ usage_permitted: true, notes })} title={t("permitHint")}>
            {t("permit")}
          </button>
        )}
        <button
          className={btn}
          disabled={busy || !s.usage_permitted || !s.url}
          onClick={async () => {
            const r = await call<{ status: string; created: number; updated: number; queued_for_review: number }>(`/admin/sources/${s.id}/run`, { method: "POST" });
            if (r) {
              setRunResult(`${r.status}: +${r.created} / ~${r.updated} / ?${r.queued_for_review}`);
              await onChange();
            }
          }}
        >
          {t("runNow")}
        </button>
        {runResult && <span className="text-xs text-muted">{runResult}</span>}
      </div>
      {preview && <PreviewTable preview={preview} />}
    </article>
  );
}

function PreviewTable({ preview }: { preview: Preview }) {
  const t = useTranslations();
  return (
    <div className="space-y-2">
      <p className="text-xs text-muted">
        {t("sources.previewSummary", { parsed: preview.parsed, valid: preview.valid })}
        {preview.trust === "uncertain" && <span className="ml-2 text-amber-700 dark:text-amber-400">{t("sources.ocrNote")}</span>}
      </p>
      {preview.errors.length > 0 && (
        <ul className="max-h-32 list-disc overflow-auto pl-5 text-xs text-rose-700 dark:text-rose-400">
          {preview.errors.map((e, i) => (
            <li key={i}>{e}</li>
          ))}
        </ul>
      )}
      {preview.items.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <tbody>
              {preview.items.map((c, i) => (
                <tr key={i} className="border-t border-border">
                  <td className="p-1">{t(`weekdays.short.${c.weekday}`)}</td>
                  <td className="p-1">
                    {c.start_time}–{c.end_time}
                  </td>
                  <td className="p-1">{c.sport_slug}</td>
                  <td className="p-1">{c.title}</td>
                  <td className="p-1">{t(`levels.${c.level}`)}</td>
                  <td className="p-1">{c.coach_name ?? ""}</td>
                  <td className="p-1 text-muted">{c.location_slug ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
