import { expect, test } from "@playwright/test";

// The tests run on the mock API, which has no admin endpoints: the dashboard
// says that it needs the backend. Tests with a staff account ran
// against the real backend (see the pull request).

test("the dashboard asks for the backend in mock mode", async ({ page }) => {
  await page.goto("/admin");
  await expect(page.getByRole("heading", { name: "Staff dashboard" })).toBeVisible();
  await expect(page.getByText("./dev.sh")).toBeVisible();
  await expect(page.getByRole("link", { name: "Back to chat" })).toHaveAttribute("href", "/");
});

test("the dashboard is in Arabic, right to left", async ({ page }) => {
  await page.goto("/admin");
  await page.getByRole("button", { name: "العربية" }).click();
  await expect(page.getByRole("heading", { name: "لوحة الموظفين" })).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
});

test("students do not see the dashboard link", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("link", { name: "Staff dashboard" })).toHaveCount(0);
});
