import { expect, test } from "@playwright/test";

// The shell, whatever the modules: these tests survive the removal of any slice.

test("opens on the first module's tab", async ({ page }) => {
  await page.goto("/");

  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.getByRole("tab").first()).toHaveAttribute("aria-selected", "true");
});

test("reports an error nobody caught to the API logs", async ({ page }) => {
  await page.goto("/");
  const reported = page.waitForResponse(
    (response) => response.url().endsWith("/api/client-errors") && response.status() === 204,
  );

  await page.evaluate(() => {
    setTimeout(() => {
      throw new Error("e2e unhandled error");
    }, 0);
  });

  const response = await reported;
  expect(response.request().postDataJSON()).toMatchObject({
    source: "unhandled",
    message: "e2e unhandled error",
    path: "/",
  });
});
