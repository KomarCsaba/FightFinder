import "../globals.css";

// Separate root layout: no site header, footer, auth or service worker inside iframes.
export default function EmbedLayout({ children }: { children: React.ReactNode }) {
  return children;
}
