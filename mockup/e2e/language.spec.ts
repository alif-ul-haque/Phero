import { expect, logout, test } from "./app";

test("a new visitor gets Bangla, the choice is kept, and the consoles stay in English", async ({ browser }) => {
  const page = await (await browser.newContext({ storageState: { cookies: [], origins: [] } })).newPage(); // UI-03
  await page.goto("/login?as=shopkeeper");
  await expect(page.locator("html")).toHaveAttribute("lang", "bn");
  await expect(page.getByRole("button", { name: "English" })).toBeVisible();

  await page.goto("/login?as=admin");
  await page.getByRole("button", { name: /admin@/ }).click();
  await page.locator("form button[type=submit]").click();
  await page.waitForURL("**/admin");
  await page.goto("/admin/ledger");
  await expect(page.getByTestId("batch-detail")).toBeVisible();
  expect(await page.locator("main").innerText()).not.toMatch(/[\u0980-\u09ff]/);

  await logout(page);
  await page.goto("/login?as=shopkeeper");
  await page.getByRole("button", { name: "English" }).click();
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  await page.context().close();
});
