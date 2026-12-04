import { Suspense } from "react";
import { getTranslations } from "next-intl/server";
import { CalendarDays, Dumbbell, Search, Sparkles } from "lucide-react";
import { Link } from "@/i18n/routing";
import { AuthNav } from "./auth-nav";
import { LocaleSwitcher } from "./locale-switcher";

export async function SiteHeader() {
  const t = await getTranslations("nav");
  const links = [
    { href: "/training", label: t("training") },
    { href: "/schedule", label: t("schedule") },
    { href: "/gyms", label: t("gyms") },
    { href: "/map", label: t("map") },
    { href: "/sports", label: t("sports") },
    { href: "/planner", label: t("planner") },
  ] as const;
  return (
    <header className="sticky top-0 z-30 border-b border-border bg-bg/90 backdrop-blur">
      <div className="mx-auto flex h-14 max-w-6xl items-center gap-6 px-4">
        <Link href="/" className="font-display text-2xl font-bold tracking-wide">
          FIGHT<span className="text-accent">FINDER</span>
        </Link>
        <nav aria-label="Main" className="hidden gap-5 text-sm text-muted md:flex">
          {links.map((l) => (
            <Link key={l.href} href={l.href} className="hover:text-fg">
              {l.label}
            </Link>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-4">
          <AuthNav />
          <Suspense>
            <LocaleSwitcher label={t("language")} />
          </Suspense>
        </div>
      </div>
    </header>
  );
}

export async function MobileNav() {
  const t = await getTranslations("nav");
  const items = [
    { href: "/training", label: t("search"), Icon: Search },
    { href: "/schedule", label: t("schedule"), Icon: CalendarDays },
    { href: "/gyms", label: t("gyms"), Icon: Dumbbell },
    { href: "/planner", label: t("planner"), Icon: Sparkles },
  ] as const;
  return (
    <nav
      aria-label="Mobile"
      className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-4 border-t border-border bg-surface md:hidden"
    >
      {items.map(({ href, label, Icon }) => (
        <Link key={href} href={href} className="flex flex-col items-center gap-1 py-2 text-xs text-muted">
          <Icon size={20} aria-hidden />
          {label}
        </Link>
      ))}
    </nav>
  );
}
