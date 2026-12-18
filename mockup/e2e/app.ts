import { expect, test as base, type Page } from "@playwright/test";

/** With a server there is more to test: the PDF and the questions about the guideline. */
export const server = Boolean(process.env.BASE_URL);

/** Every test also fails when the page reports an error. */
export const test = base.extend<{ noErrors: void }>({
  noErrors: [
    async ({ page }, use) => {
      const errors: string[] = [];
      page.on("pageerror", (e) => errors.push(e.message));
      await use();
      expect(errors).toEqual([]);
    },
    { auto: true },
  ],
});

export { expect };

export async function loginShop(page: Page, phone?: string) {
  await page.goto("/login?as=shopkeeper");
  if (phone) await page.locator("#phone").fill(phone);
  else await page.getByRole("button", { name: /Jamal Store/ }).click();
  // The server sends at most 3 codes per minute to one phone. Then we wait, as a person has to.
  await expect(async () => {
    await page.getByRole("button", { name: "Send code" }).click();
    await expect(page.getByRole("status").getByText(/login code/)).toBeVisible({ timeout: 4000 });
  }).toPass({ intervals: [15_000], timeout: 75_000 });
  await enterCode(page);
}

/** The code comes as an SMS on the screen. A tap fills it in. */
export async function enterCode(page: Page) {
  await page.getByRole("status").getByText(/login code/).click();
  await page.getByRole("button", { name: "Verify and log in" }).click();
  await page.waitForURL("**/shop");
}

export async function loginStaff(page: Page, role: "admin" | "brand", email?: string, password?: string) {
  await page.goto(`/login?as=${role}`);
  if (email && password) {
    await page.locator("#email").fill(email);
    await page.locator("#password").fill(password);
  } else await page.getByRole("button", { name: new RegExp(`${role}@`) }).click();
  await page.locator("form button[type=submit]").click();
  await page.waitForURL(`**/${role}`);
}

export const logout = (page: Page) => page.getByRole("button", { name: "Log out" }).first().click();

/** Sends one of the demo piles and waits for the result. */
export async function dropOff(page: Page, collector: string, pile: string) {
  await page.goto("/shop/new");
  await page.locator("#phone").fill(collector);
  await page.keyboard.press("Escape");
  const name = page.locator("#cname"); // only for a collector who is new
  await expect(name.or(page.getByTestId("known-collector"))).toBeVisible();
  if (await name.isVisible()) await name.fill("Test Collector");
  await page.getByTestId(`demo-${pile}`).click();
  await expect(page.locator("#kg")).not.toHaveValue("");
  await page.getByRole("button", { name: "Check and pay" }).click();
  await result(page);
}

/** The steps of the agent, and then the page of the drop-off. */
export async function result(page: Page) {
  await page.waitForURL("**/shop/processing/**");
  await page.waitForURL("**/shop/dropoffs/**", { timeout: 45_000 });
}

export const status = (page: Page) => page.getByTestId("result");
