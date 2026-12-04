import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "FightFinder – Budapest",
    short_name: "FightFinder",
    description: "Budapesti küzdősport-edzések egy helyen · Budapest combat sports classes in one place",
    start_url: "/hu?source=pwa",
    scope: "/",
    display: "standalone",
    background_color: "#0b0d10",
    theme_color: "#0b0d10",
    lang: "hu",
    categories: ["sports", "health", "lifestyle"],
    icons: [
      { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png" },
      { src: "/icons/maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
    shortcuts: [
      { name: "Edzéskereső", url: "/hu/training" },
      { name: "Órarend", url: "/hu/schedule" },
    ],
  };
}
