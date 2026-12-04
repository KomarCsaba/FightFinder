import { useLocale, useTranslations } from "next-intl";
import { Bus, Footprints, MapPin } from "lucide-react";
import { Link } from "@/i18n/routing";
import { type AppLocale, formatHuf, hhmm, sportName } from "@/lib/format";
import type { Occurrence } from "@/lib/types";
import { AddToPlanButton } from "./add-to-plan";
import { CancelledBadge, Pill, VerificationBadge } from "./badges";

export function ClassCard({ item, showDate = false }: { item: Occurrence; showDate?: boolean }) {
  const locale = useLocale() as AppLocale;
  const t = useTranslations();
  const cancelled = item.status === "cancelled";
  const district = item.location.district;
  return (
    <article
      className={`relative flex gap-4 overflow-hidden rounded-lg border border-border bg-surface p-4 pl-5 ${cancelled ? "opacity-60" : ""}`}
    >
      <span aria-hidden className="absolute inset-y-0 left-0 w-1.5" style={{ background: item.sport.color }} />
      <div className="w-16 shrink-0">
        {showDate && <div className="text-xs text-muted">{item.date.slice(5).replace("-", ".")}</div>}
        <div className={`font-display text-xl font-bold ${cancelled ? "line-through" : ""}`}>{hhmm(item.start_time)}</div>
        <div className="text-xs text-muted">{hhmm(item.end_time)}</div>
      </div>
      <div className="min-w-0 flex-1 space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="font-display text-lg font-semibold leading-tight">{sportName(item.sport, locale)}</h3>
          {cancelled && <CancelledBadge />}
          {item.status === "modified" && (
            <Pill tone="accent">
              {t("status.modified")}
              {item.original_start_time && ` · ${t("class.movedFrom", { time: hhmm(item.original_start_time) })}`}
            </Pill>
          )}
        </div>
        <p className="truncate text-sm">
          {item.title} ·{" "}
          <Link href={`/gyms/${item.gym.slug}`} className="underline-offset-2 hover:underline">
            {item.gym.name}
          </Link>
        </p>
        <p className="flex flex-wrap items-center gap-x-2 text-xs text-muted">
          <span>{t(`levels.${item.level}`)}</span>
          {district && (
            <span className="inline-flex items-center gap-0.5">
              <MapPin size={12} aria-hidden />
              {locale === "hu" ? district.name_hu : district.name_en}
            </span>
          )}
          {item.languages.includes("en") && <span>EN</span>}
          {item.coach_name && <span>{t("class.coach")}: {item.coach_name}</span>}
        </p>
        <div className="flex flex-wrap items-center gap-2 pt-1">
          {item.trial === "free" && <Pill tone="accent">{t("class.trialFree")}</Pill>}
          {item.trial === "paid" && <Pill>{t("class.trialPaid")}</Pill>}
          {item.booking_required && <Pill>{t("class.booking")}</Pill>}
          {item.drop_in_price_huf && (
            <Pill>
              {t("class.dropIn")} {formatHuf(item.drop_in_price_huf, locale)}
            </Pill>
          )}
          {item.travel && (
            <Pill>
              {item.travel.mode === "walk" ? <Footprints size={12} aria-hidden /> : <Bus size={12} aria-hidden />}
              {t("class.travel", { minutes: item.travel.minutes })}
              <span className="sr-only">
                {t(item.travel.mode === "walk" ? "class.walk" : "class.transit")}
              </span>
              {item.travel.provider === "heuristic" && <span className="opacity-60">({t("class.estimate")})</span>}
            </Pill>
          )}
          <VerificationBadge status={item.verification_status} compact />
          {!cancelled && (
            <span className="ml-auto">
              <AddToPlanButton templateId={item.template_id} />
            </span>
          )}
        </div>
      </div>
    </article>
  );
}
