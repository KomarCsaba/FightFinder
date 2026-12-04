import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { api } from "@/lib/api";
import type { AppLocale } from "@/lib/format";
import { sportName } from "@/lib/format";
import { PlannerForm } from "./planner-form";

type Props = { params: Promise<{ locale: AppLocale }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { locale } = await params;
  return { title: (await getTranslations({ locale, namespace: "planner" }))("title") };
}

export default async function PlannerPage({ params }: Props) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("planner");
  const categories = await api.sports();
  const sports = categories
    .flatMap((c) => c.sports)
    .filter((s) => !s.parent_slug)
    .map((s) => ({ slug: s.slug, name: sportName(s, locale), color: s.color }));
  return (
    <div className="space-y-6">
      <header className="space-y-2">
        <h1 className="font-display text-4xl font-bold uppercase">{t("title")}</h1>
        <p className="max-w-2xl text-muted">{t("intro")}</p>
      </header>
      <PlannerForm sports={sports} />
    </div>
  );
}
