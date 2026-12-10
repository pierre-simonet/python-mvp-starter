import { expect, type Page, test } from "@playwright/test";

/** Every spec opens its own tab: adding a module never breaks another module's spec. */
async function openCategories(page: Page): Promise<void> {
  await page.goto("/");
  await page.getByRole("tab", { name: "Categories" }).click();
}

test("creates a category from the UI and finds it in the list", async ({ page }) => {
  const name = `E2E ${Date.now()}`;

  await openCategories(page);
  await page.getByLabel("Name").fill(name);
  await page.getByRole("button", { name: "Create category" }).click();

  await expect(page.getByRole("cell", { name })).toBeVisible();
  await expect(page.getByText(`Category "${name}" created.`)).toBeVisible();
});

test("reports a browser-side failure to the API logs", async ({ page }) => {
  // A response that breaks the contract fails in the browser, not in the API.
  await page.route("**/api/categories", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ items: [{ id: "x", name: "Rent", kind: "other", createdAt: "?" }] }),
    }),
  );
  const reported = page.waitForResponse(
    (response) => response.url().endsWith("/api/client-errors") && response.status() === 204,
  );

  await openCategories(page);

  const response = await reported;
  expect(response.request().postDataJSON()).toMatchObject({ source: "query", path: "/" });
  await expect(page.getByText("Could not load the categories")).toBeVisible();
});

test("reports the API as unavailable without breaking the page", async ({ page }) => {
  await page.route("**/api/categories", (route) =>
    route.fulfill({ status: 503, contentType: "application/json", body: "{}" }),
  );

  await openCategories(page);

  await expect(page.getByText("Could not load the categories")).toBeVisible();
});
