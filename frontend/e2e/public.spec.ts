import { expect, test } from "@playwright/test";
import { expectAccessible } from "./helpers";

test("home page leads to search", async ({ page }) => {
  await page.goto("/hu");
  await expect(page.locator("h1")).toBeVisible();
  await expectAccessible(page);
});

test("training search filters by sport", async ({ page }) => {
  await page.goto("/hu/training?sports=boxing");
  await expect(page.getByText("Ökölvívás").first()).toBeVisible();
  await expect(page.getByText("Minta Boxing Club").first()).toBeVisible();
  await expectAccessible(page);
});

test("weekly schedule renders", async ({ page }) => {
  await page.goto("/hu/schedule");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expectAccessible(page);
});

test("gym page shows timetable and prices", async ({ page }) => {
  await page.goto("/hu/gyms/minta-boxing-club");
  await expect(page.getByRole("heading", { name: "Minta Boxing Club" })).toBeVisible();
  await expect(page.getByText("Ft").first()).toBeVisible();
  await expectAccessible(page);
});

test("map page lists locations even without map tiles", async ({ page }) => {
  await page.goto("/hu/map");
  await expect(page.getByRole("link", { name: "Minta Dojo" })).toBeVisible();
  await page.getByRole("button", { name: "Judo" }).click();
  await expect(page.getByRole("link", { name: "Minta Boxing Club" })).toHaveCount(0);
  await expectAccessible(page);
});

test("sport and district landing pages", async ({ page }) => {
  await page.goto("/hu/sports/boxing");
  await page.getByRole("link", { name: /VIII\. kerület/ }).click();
  await expect(page).toHaveURL(/\/hu\/budapest\/boxing\/8-kerulet$/);
  await expect(page.getByRole("heading", { level: 1 })).toContainText("VIII. kerület");
  await expect(page).toHaveTitle(/VIII\. kerület/);
  await expectAccessible(page);
  const res = await page.goto("/hu/budapest/boxing/22-kerulet");
  expect(res?.status()).toBe(404);
});

test("english locale", async ({ page }) => {
  await page.goto("/en/training?sports=boxing");
  await expect(page.getByText("Boxing").first()).toBeVisible();
  await expectAccessible(page);
});

test("sitemap, robots and manifest", async ({ request }) => {
  const sitemap = await (await request.get("/sitemap.xml")).text();
  expect(sitemap).toContain("/hu/budapest/boxing/8-kerulet");
  expect(sitemap).toContain('hreflang="en"');
  expect(await (await request.get("/robots.txt")).text()).toContain("Disallow: /hu/account");
  expect((await request.get("/manifest.webmanifest")).ok()).toBe(true);
});

test("embed widget can be framed, other pages cannot", async ({ request }) => {
  const embed = await request.get("/embed/minta-boxing-club?lang=en");
  expect(embed.headers()["content-security-policy"]).toBe("frame-ancestors *");
  expect(await embed.text()).toContain("Minta Boxing Club");
  const home = await request.get("/hu");
  expect(home.headers()["x-frame-options"]).toBe("SAMEORIGIN");
});
