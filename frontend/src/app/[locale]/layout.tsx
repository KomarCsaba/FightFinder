import type { Metadata, Viewport } from "next";
import { notFound } from "next/navigation";
import { NextIntlClientProvider, hasLocale } from "next-intl";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { routing } from "@/i18n/routing";
import { MobileNav, SiteHeader } from "@/components/site-header";
import { AuthProvider } from "@/lib/auth/provider";
import { PwaRegister } from "@/components/pwa-register";
import "../globals.css";

// Pages render per request (the API need not be reachable at build time); API responses
// are still cached via fetch `revalidate` in src/lib/api.ts.
export const dynamic = "force-dynamic";

export const viewport: Viewport = { themeColor: "#0b0d10" };

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "meta" });
  return {
    title: { default: t("title"), template: "%s · FightFinder" },
    description: t("description"),
    metadataBase: new URL(process.env.SITE_URL ?? "http://localhost:3000"),
    alternates: { languages: { hu: "/hu", en: "/en" } },
    applicationName: "FightFinder",
    appleWebApp: { capable: true, title: "FightFinder", statusBarStyle: "black-translucent" },
    icons: { apple: "/icons/apple-touch-icon.png" },
    openGraph: { siteName: "FightFinder", locale: locale === "hu" ? "hu_HU" : "en_GB" },
  };
}

export default async function LocaleLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!hasLocale(routing.locales, locale)) notFound();
  setRequestLocale(locale);
  const t = await getTranslations("footer");
  return (
    <html lang={locale}>
      <body className="min-h-dvh antialiased">
        <NextIntlClientProvider>
          <AuthProvider>
          <SiteHeader />
          <main className="mx-auto max-w-6xl px-4 pt-6 pb-24 md:pb-12">{children}</main>
          <footer className="border-t border-border py-8 text-sm text-muted">
            <div className="mx-auto max-w-6xl space-y-1 px-4 pb-16 md:pb-0">
              <p className="font-display text-lg font-bold text-fg">
                FIGHT<span className="text-accent">FINDER</span>
              </p>
              <p>{t("tagline")}</p>
              <p>{t("data")}</p>
            </div>
          </footer>
          <MobileNav />
          </AuthProvider>
          <PwaRegister />
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
