import { dropOff, enterCode, expect, loginShop, loginStaff, logout, result, status, test } from "./app";

test("a drop-off is paid, the same pile is blocked, a wrong weight waits for the admin", async ({ page }) => {
  await loginShop(page);
  await dropOff(page, "01712-344521", "mat-1.jpg"); // AT-01
  await expect(status(page)).toHaveAttribute("data-status", "paid");
  await expect(page.getByTestId("mat-view").first()).toBeVisible();

  await dropOff(page, "01819-552310", "mat-1-again.jpg"); // AT-03, with another collector
  await expect(status(page)).toHaveAttribute("data-status", "blocked");

  await dropOff(page, "01712-344521", "mat-9.jpg"); // AT-04
  await expect(status(page)).toHaveAttribute("data-status", "held");
  const held = page.url();
  await logout(page);

  await loginStaff(page, "admin");
  await page.goto("/admin/review");
  await page.getByRole("row", { name: /5\.20/ }).first().click();
  await expect(page.getByTestId("collector-history")).toContainText(/D-\d+/); // FR-DEC-03: the pile that was paid before
  const approve = page.getByRole("button", { name: "Approve and pay" });
  await expect(approve).toBeDisabled(); // a decision needs a note
  await page.locator("#note").fill("Weighed again at the shop");
  await approve.click();
  await expect(page.getByTestId("decide")).toBeHidden();
  await logout(page);

  await loginShop(page);
  await page.goto(held);
  await expect(status(page)).toHaveAttribute("data-status", "paid");
});

test("a blurred photo is taken again", async ({ page }) => {
  await loginShop(page);
  await dropOff(page, "01923-118876", "mat-10-blurred.jpg"); // AT-06
  await expect(status(page)).toHaveAttribute("data-status", "retake_requested");
  await page.getByTestId("demo-mat-10.jpg").click();
  await result(page);
  await expect(status(page)).toHaveAttribute("data-status", "paid");
});

test("a new shop applies and works after the admin approves it", async ({ page }) => {
  const digits = String(Date.now()).slice(-8);
  const phone = `018${digits}`;
  const name = `Test Store ${digits}`;
  await page.goto("/signup");
  await page.getByLabel("Shop name").fill(name);
  await page.getByLabel("Owner's name").fill("Test Owner");
  await page.getByLabel(/Mobile number/).fill(phone);
  await page.getByLabel("Address or landmark").fill("Road 1");
  for (const box of await page.getByRole("checkbox").all()) await box.check();
  await page.getByRole("button", { name: "Send application" }).click();
  await enterCode(page);
  await expect(page.getByText("Application received")).toBeVisible();
  await logout(page);

  await loginStaff(page, "admin");
  await page.goto("/admin/shops");
  const card = page.locator("div", { hasText: name }).filter({ has: page.getByRole("button", { name: "Approve" }) }).last();
  await card.getByRole("button", { name: "Approve" }).click();
  await expect(page.getByRole("row", { name })).toBeVisible();
  await logout(page);

  await loginShop(page, phone);
  await expect(page.getByRole("link", { name: /New drop-off/ }).first()).toBeVisible();
  await expect(page.getByText("Application received")).toBeHidden();
});

test("the shop app works in Bangla on a phone, without sideways scrolling", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await loginShop(page);
  await page.getByRole("button", { name: "বাংলা" }).click();
  for (const path of ["/shop", "/shop/new", "/shop/collectors", "/shop/earnings"]) {
    await page.goto(path);
    await expect(page.getByRole("link", { name: "হোম" })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  }
});

test("the passport shows 30 or 90 days", async ({ page }) => {
  await loginShop(page);
  await page.goto("/shop/collectors");
  await page.getByRole("link", { name: /Rokeya/ }).click();
  await expect(page.getByText("Last 30 days")).toBeVisible();
  await page.getByRole("button", { name: "Prepare to share" }).click();
  await expect(page.getByTestId("stamp")).toBeVisible();
  await page.getByTestId("days-90").click(); // FR-PASS-01
  await expect(page.getByText("Last 90 days")).toBeVisible();
  await expect(page.getByText(/\/90$/)).toBeVisible();
  await expect(page.getByTestId("stamp")).toBeHidden(); // the check was for the other record
});
