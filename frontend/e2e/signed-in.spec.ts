import { expect, test } from "@playwright/test";
import { API, auth, expectAccessible, signIn } from "./helpers";

test.describe.configure({ mode: "serial" });

const ATHLETE = "athlete@e2e.test";
const OWNER = "owner@e2e.test";
const ADMIN = "admin@e2e.test";

test("athlete saves a class to a plan", async ({ page }) => {
  await signIn(page, ATHLETE);
  await page.goto("/hu/training?sports=boxing");
  const saved = page.waitForResponse((r) => r.url().includes("/me/plans/") && r.request().method() === "POST");
  await page.getByRole("button", { name: /Terv/ }).first().click();
  expect((await saved).status()).toBe(201);
  await page.goto("/hu/account");
  await expect(page.getByText(/1 edzés/)).toBeVisible();
  await expect(page.getByText(/calendar\/.+\.ics/)).toBeVisible();
  await expectAccessible(page);
});

test("owner cancels a class and the athlete is notified", async ({ page, request }) => {
  // claim + approval through the API (UI covered elsewhere)
  await request.get(`${API}/me`, { headers: auth(ADMIN) });
  const gym = await (await request.get(`${API}/gyms/minta-boxing-club`)).json();
  const claim = await request.post(`${API}/gym-claims`, {
    headers: auth(OWNER),
    data: { gym_id: gym.id, message: "Vezetőedző vagyok a teremben." },
  });
  expect(claim.status()).toBe(201);
  const approve = await request.post(`${API}/admin/claims/${(await claim.json()).id}/approve`, { headers: auth(ADMIN) });
  expect(approve.status()).toBe(204);

  // the athlete's saved class
  const plans = await (await request.get(`${API}/me/plans`, { headers: auth(ATHLETE) })).json();
  const item = plans[0].items[0];

  await signIn(page, OWNER);
  await page.goto(`/hu/owner/${gym.id}`);
  await expect(page.getByRole("heading", { name: "Minta Boxing Club" })).toBeVisible();
  await expectAccessible(page);

  const d = new Date();
  do d.setDate(d.getDate() + 1);
  while ((d.getDay() + 6) % 7 !== item.weekday);
  const date = d.toISOString().slice(0, 10);
  const res = await request.post(`${API}/owner/classes/${item.template_id}/exceptions`, {
    headers: auth(OWNER),
    data: { date, kind: "cancelled", reason: "verseny" },
  });
  expect(res.status()).toBe(201);

  await signIn(page, ATHLETE);
  await page.goto("/hu/notifications");
  await expect(page.getByRole("button", { name: /Elmarad: / })).toBeVisible();
  await expect(page.getByRole("link", { name: /1 olvasatlan/ })).toBeVisible();
  await expectAccessible(page);
  await page.getByRole("button", { name: "Mind olvasott" }).click();
  await expect(page.getByRole("link", { name: /1 olvasatlan/ })).toHaveCount(0);
});

test("admin sees the moderation dashboard", async ({ page }) => {
  await signIn(page, ADMIN);
  await page.goto("/hu/admin");
  await expect(page.getByRole("heading", { name: "Adminisztráció" })).toBeVisible();
  await page.getByRole("tab", { name: "Adatforrások" }).click();
  await expect(page.getByRole("button", { name: "Új forrás" })).toBeVisible();
  await expectAccessible(page);
});
