import { dropOff, expect, loginShop, server, status, test } from "./app";

test("the app opens again without internet", async ({ page, context }) => {
  test.skip(server, "Only the built app keeps a copy of itself");
  await loginShop(page);
  await page.evaluate(() => navigator.serviceWorker.ready);
  await context.setOffline(true);
  await page.goto("/shop/collectors"); // a page that was not opened before
  await expect(page.getByText("Rokeya").first()).toBeVisible();
  await page.goto("/shop");
  await expect(page.getByRole("link", { name: /New drop-off/ }).first()).toBeVisible();
});

test("a lost connection does not stop the app when its data is on this computer", async ({ page }) => {
  await loginShop(page); // AT-13: the demo with Wi-Fi off
  await page.evaluate(() => {
    Object.defineProperty(navigator, "onLine", { get: () => false });
    window.dispatchEvent(new Event("offline"));
  });
  await page.getByRole("link", { name: /Collectors/ }).first().click();
  await expect(page.getByText(/01712-••4521/).first()).toBeVisible();
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "onLine", { get: () => false });
    window.addEventListener("load", () => window.dispatchEvent(new Event("offline")));
  });
  await dropOff(page, "01712-344529", "mat-2.jpg");
  await expect(status(page)).toHaveAttribute("data-status", "paid");
});
