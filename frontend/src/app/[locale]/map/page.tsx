import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { api } from "@/lib/api";
import type { AppLocale } from "@/lib/format";
import { GymMap } from "@/components/gym-map";

type Props = { params: Promise<{ locale: AppLocale }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "map" });
  return { title: t("title"), description: t("intro") };
}

export default async function MapPage({ params }: Props) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("map");
  const points = await api.mapPoints();
  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-display text-4xl font-bold uppercase">{t("title")}</h1>
        <p className="text-sm text-muted">{t("intro")}</p>
      </div>
      <GymMap points={points} styleUrl={process.env.MAP_STYLE_URL ?? "https://tiles.openfreemap.org/styles/liberty"} />
    </div>
  );
}
