import { useTranslations } from "next-intl";
import { AlertTriangle, BadgeCheck, CircleHelp, RefreshCw } from "lucide-react";
import type { VerificationStatus } from "@/lib/types";

const STYLES: Record<VerificationStatus, { cls: string; Icon: typeof BadgeCheck }> = {
  owner_confirmed: { cls: "text-emerald-700 dark:text-emerald-400", Icon: BadgeCheck },
  source_verified: { cls: "text-sky-400", Icon: BadgeCheck },
  needs_refresh: { cls: "text-amber-700 dark:text-amber-400", Icon: RefreshCw },
  uncertain: { cls: "text-rose-700 dark:text-rose-400", Icon: CircleHelp },
};

export function VerificationBadge({ status, compact = false }: { status: VerificationStatus; compact?: boolean }) {
  const t = useTranslations("status");
  const { cls, Icon } = STYLES[status];
  return (
    <span className={`inline-flex items-center gap-1 text-xs ${cls}`} title={t(status)}>
      <Icon size={14} aria-hidden />
      {compact ? <span className="sr-only">{t(status)}</span> : t(status)}
    </span>
  );
}

export function Pill({ children, tone = "default" }: { children: React.ReactNode; tone?: "default" | "accent" | "warn" }) {
  const tones = {
    default: "bg-surface-2 text-muted",
    accent: "bg-accent/15 text-accent",
    warn: "bg-rose-500/15 text-rose-700 dark:text-rose-400",
  };
  return <span className={`inline-flex items-center gap-1 rounded px-2 py-0.5 text-xs ${tones[tone]}`}>{children}</span>;
}

export function CancelledBadge() {
  const t = useTranslations("status");
  return (
    <Pill tone="warn">
      <AlertTriangle size={12} aria-hidden /> {t("cancelled")}
    </Pill>
  );
}
