import { Link } from "@/i18n/routing";

export default function NotFound() {
  return (
    <div className="space-y-4 py-16 text-center">
      <h1 className="font-display text-6xl font-bold">404</h1>
      <Link href="/" className="text-accent">
        FightFinder →
      </Link>
    </div>
  );
}
