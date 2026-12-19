import { expect, loginStaff, server, test } from "./app";

test("the brand sees its numbers and downloads them", async ({ page }) => {
  await loginStaff(page, "brand");
  await expect(page.getByText("Collection vs target, by EPR category")).toBeVisible();
  const csv = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export CSV" }).click();
  expect((await csv).suggestedFilename()).toBe("phero-epr-report.csv");
  await page.goto("/brand/report");
  await expect(page.getByRole("heading", { name: "Collection and recycling report" })).toBeVisible();
  if (!server) return;
  const pdf = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download PDF" }).click();
  expect((await pdf).suggestedFilename()).toBe("phero-epr-report.pdf");
});

test("an auditor opens the link without an account, until it is revoked", async ({ page, context }) => {
  await loginStaff(page, "brand");
  await page.goto("/brand/share");
  await page.getByRole("button", { name: "Create link" }).click();
  const url = await page.getByTestId("share-url").first().textContent();
  // Without a server the link works only in the browser that made it.
  const auditor = server ? await (await context.browser()!.newContext()).newPage() : await context.newPage();
  await auditor.goto(url!);
  await auditor.getByRole("button", { name: "Verify hash chain" }).click();
  await expect(auditor.getByText(/Chain intact/)).toBeVisible();
  await expect(auditor.getByText(/01\d{3}-?\d{6}/)).toHaveCount(0); // no phone numbers
  await page.getByRole("button", { name: "Revoke" }).first().click();
  await expect(page.getByText("Revoked").first()).toBeVisible();
  await auditor.reload();
  await expect(auditor.getByText("This link is not valid")).toBeVisible();
});

test("questions are answered with the clauses of the guideline", async ({ page }) => {
  test.skip(!server, "The answers come from the server");
  await loginStaff(page, "brand");
  await page.getByRole("button", { name: /city-corporation/ }).click();
  await expect(page.getByTestId("answer").first()).toContainText("EPR-10");
  await page.getByTestId("answer").first().getByRole("link", { name: /EPR-10/ }).first().click(); // UI-08
  await expect(page.getByRole("link", { name: "Open the gazette (PDF)" }).first()).toBeVisible();
  await page.getByLabel("Your question").fill("আমরা কত কেজি সংগ্রহ করেছি?");
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("answer").nth(1)).toContainText(/[০-৯]/);
});
