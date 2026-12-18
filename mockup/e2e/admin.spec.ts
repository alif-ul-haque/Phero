import { expect, loginStaff, logout, test } from "./app";

test("the van route is planned, collected and delivered", async ({ page }) => {
  await loginStaff(page, "admin"); // AT-14
  await page.goto("/admin/pickups");
  await page.getByTestId("plan-route").click();
  const stops = page.getByTestId("stop");
  await expect(stops.first()).toBeVisible();
  const count = await stops.count();
  expect(count).toBeGreaterThan(0);
  for (let i = 0; i < count; i++) {
    await stops.nth(i).getByTestId("collect").click();
    await stops.nth(i).getByTestId("deliver").click();
    if (i < count - 1) await expect(stops.nth(i).getByText("Delivered", { exact: true })).toBeVisible();
  }
  await expect(page.getByText("Finished routes")).toBeVisible();
  await expect(page.getByText(/^0 of \d+ bins are due/)).toBeVisible(); // the bins are empty again
});

test("the ledger has no broken link", async ({ page }) => {
  await loginStaff(page, "admin");
  await page.goto("/admin/ledger");
  await page.getByRole("button", { name: "Verify hash chain" }).click();
  await expect(page.getByTestId("verify-result")).toContainText("Chain intact"); // AT-10
});

test("a new brand can log in with its first password", async ({ page }) => {
  const id = Date.now();
  const email = `t${id}@brand.example`;
  await loginStaff(page, "admin");
  await page.goto("/admin/brands");
  await page.locator("#company").fill(`Test Foods ${id}`);
  await page.locator("#contact").fill("Test Contact");
  await page.locator("#bemail").fill(email);
  await page.getByRole("button", { name: "Create account" }).click();
  const password = await page.getByTestId("new-password").textContent();
  await logout(page);
  await loginStaff(page, "brand", email, password!);
  await expect(page.getByText("Account created by the Phero team")).toBeVisible();
});

test("a page of another role is not shown", async ({ page }) => {
  await page.goto("/admin/review");
  await page.waitForURL("**/login**");
  await loginStaff(page, "brand");
  await page.goto("/admin/review");
  await page.waitForURL("**/brand");
});
