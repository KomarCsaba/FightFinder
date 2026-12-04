import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Link } from "@/i18n/routing";
import { api } from "@/lib/api";
import { type AppLocale, localized, sportName } from "@/lib/format";

type Props = { params: Promise<{ locale: AppLocale }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { locale } = await params;
  return { title: (await getTranslations({ locale, namespace: "sports" }))("title") };
}

export default async function SportsPage({ params }: Props) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("sports");
  const categories = await api.sports();
  return (
    <div className="space-y-8">
      <h1 className="font-display text-4xl font-bold uppercase">{t("title")}</h1>
      {categories.map((c) => (
        <section key={c.slug} className="space-y-3">
          <h2 className="font-display text-2xl font-bold uppercase">{locale === "hu" ? c.name_hu : c.name_en}</h2>
          <ul className="grid gap-3 md:grid-cols-3">
            {c.sports.map((s) => (
              <li key={s.slug}>
                <Link
                  href={`/sports/${s.slug}`}
                  className="block h-full rounded-lg border border-border border-l-4 bg-surface p-4 hover:border-accent"
                  style={{ borderLeftColor: s.color }}
                >
                  <span className="font-display text-xl font-semibold">{sportName(s, locale)}</span>
                  <p className="mt-1 line-clamp-2 text-sm text-muted">{localized(s, "description", locale)}</p>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
