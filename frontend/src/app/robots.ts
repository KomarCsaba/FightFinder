import type { MetadataRoute } from "next";

export default function robots(): MetadataRoute.Robots {
  const site = (process.env.SITE_URL ?? "http://localhost:3000").replace(/\/$/, "");
  const personal = ["account", "owner", "admin", "notifications", "login"];
  return {
    rules: [
      {
        userAgent: "*",
        allow: "/",
        disallow: ["/api/", "/embed/", ...personal.flatMap((p) => [`/hu/${p}`, `/en/${p}`])],
      },
    ],
    sitemap: `${site}/sitemap.xml`,
  };
}
