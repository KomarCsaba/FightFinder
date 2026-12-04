import { permanentRedirect } from "next/navigation";

// The sport page already covers "<sport> in Budapest"; one URL per topic avoids duplicates.
export default async function BudapestSport({ params }: { params: Promise<{ locale: string; sport: string }> }) {
  const { locale, sport } = await params;
  permanentRedirect(`/${locale}/sports/${encodeURIComponent(sport)}`);
}
