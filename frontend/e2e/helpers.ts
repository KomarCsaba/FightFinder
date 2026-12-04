import { createHmac, createHash } from "node:crypto";
import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";
import { JWT_SECRET } from "../playwright.config";

const b64u = (b: Buffer | string) => Buffer.from(b).toString("base64url");

/** HS256 access token shaped like Supabase's, for the e2e API's test secret. */
export function token(email: string): string {
  const sub = createHash("sha256").update(email).digest("hex").slice(0, 32);
  const uuid = `${sub.slice(0, 8)}-${sub.slice(8, 12)}-${sub.slice(12, 16)}-${sub.slice(16, 20)}-${sub.slice(20, 32)}`;
  const header = b64u(JSON.stringify({ alg: "HS256", typ: "JWT" }));
  const payload = b64u(
    JSON.stringify({ sub: uuid, email, aud: "authenticated", role: "authenticated", exp: Math.floor(Date.now() / 1000) + 3600 }),
  );
  const sig = createHmac("sha256", JWT_SECRET).update(`${header}.${payload}`).digest("base64url");
  return `${header}.${payload}.${sig}`;
}

export async function signIn(page: Page, email: string) {
  await page.addInitScript((t) => localStorage.setItem("ff-dev-token", t), token(email));
}

export const API = "http://localhost:8100/api/v1";
export const auth = (email: string) => ({ Authorization: `Bearer ${token(email)}` });

/** No serious or critical WCAG 2.1 A/AA violations. The map canvas is excluded. */
export async function expectAccessible(page: Page) {
  // @axe-core/playwright types may pin a different playwright-core version.
  type AxePage = ConstructorParameters<typeof AxeBuilder>[0]["page"];
  const results = await new AxeBuilder({ page: page as unknown as AxePage })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .exclude(".maplibregl-canvas")
    .exclude("nextjs-portal")
    .analyze();
  const bad = results.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  expect(
    bad.map((v) => `${v.id}: ${v.help} (${v.nodes.map((n) => n.target.join(" ")).slice(0, 3).join(", ")})`),
  ).toEqual([]);
}
