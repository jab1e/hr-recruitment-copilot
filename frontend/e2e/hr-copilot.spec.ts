import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs";

async function login(page: Page, email: string, password: string) {
  await page.goto("/");
  await page.locator('input[type="email"]').fill(email);
  await page.locator('input[type="password"]').fill(password);
  await page.getByRole("button", { name: "Masuk" }).click();
}

test.describe("HR Recruitment Copilot E2E", () => {
  test("HR Admin login dan navigasi RBAC desktop", async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await login(page, "hr@kantor.local", "hradmin123");

    await expect(page.getByText("HR Admin").first()).toBeVisible();
    await expect(page.getByRole("link", { name: "Surat HR" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Onboarding" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Kepatuhan" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Pengaturan" })).toBeVisible();

    await page.getByRole("link", { name: "Karyawan" }).click();
    await expect(page).toHaveURL(/\/employees$/);

    await page.getByRole("link", { name: "Cuti" }).click();
    await expect(page).toHaveURL(/\/leaves$/);

    await page.getByRole("link", { name: "Kepatuhan" }).click();
    await expect(page).toHaveURL(/\/compliance$/);
  });

  test("Toggle Dark Mode persisten setelah reload", async ({ page }) => {
    await login(page, "hr@kantor.local", "hradmin123");
    await expect(page.getByText("HR Admin").first()).toBeVisible();

    const toggle = page.locator('button[aria-label="Ganti Tema"]');
    await toggle.click();
    await expect(page.locator("html")).toHaveClass(/dark/);

    await page.reload();
    await expect(page.locator("html")).toHaveClass(/dark/);

    await page.locator('button[aria-label="Ganti Tema"]').click();
    await expect(page.locator("html")).not.toHaveClass(/dark/);
  });

  test("Mobile drawer navigasi membuka dan menutup otomatis", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await login(page, "hr@kantor.local", "hradmin123");

    const menuButton = page.locator('button[aria-label="Buka Menu Navigasi"]');
    await expect(menuButton).toBeVisible();
    await expect(menuButton).toHaveAttribute("aria-expanded", "false");

    await menuButton.click();
    await expect(menuButton).toHaveAttribute("aria-expanded", "true");
    const mobileNav = page.locator('nav[aria-label="Menu Navigasi Mobile"]');
    await expect(mobileNav).toBeVisible();

    await mobileNav.getByRole("link", { name: "Karyawan" }).click();
    await expect(page).toHaveURL(/\/employees$/);
    await expect(menuButton).toHaveAttribute("aria-expanded", "false");
  });

  test("Filter dashboard dan ekspor Excel/PDF berfungsi", async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await login(page, "hr@kantor.local", "hradmin123");
    await expect(page.getByText("HR Admin").first()).toBeVisible();

    const dateInput = page.locator('input[type="date"]').first();
    await expect(dateInput).toBeVisible();
    await dateInput.fill("2026-01-01");
    await expect(page.getByRole("button", { name: "Reset" })).toBeVisible();
    await page.getByRole("button", { name: "Reset" }).click();
    await expect(dateInput).toHaveValue("");

    const [xlsxDownload] = await Promise.all([
      page.waitForEvent("download"),
      page.getByRole("button", { name: "Ekspor Excel" }).click(),
    ]);
    expect(xlsxDownload.suggestedFilename().toLowerCase()).toMatch(/\.xlsx$/);
    const xlsxPath = await xlsxDownload.path();
    expect(xlsxPath && fs.statSync(xlsxPath).size).toBeGreaterThan(0);

    const [pdfDownload] = await Promise.all([
      page.waitForEvent("download"),
      page.getByRole("button", { name: "Ekspor PDF" }).click(),
    ]);
    expect(pdfDownload.suggestedFilename().toLowerCase()).toMatch(/\.pdf$/);
    const pdfPath = await pdfDownload.path();
    expect(pdfPath && fs.statSync(pdfPath).size).toBeGreaterThan(0);
  });

  test("Hiring Manager login dan isolasi menu HR Admin", async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await login(page, "hm@kantor.local", "hm123456");

    await expect(page.getByText("Hiring Manager").first()).toBeVisible();
    await expect(page.getByRole("link", { name: "Lowongan" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Karyawan" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Cuti" })).toBeVisible();

    await expect(page.getByRole("link", { name: "Surat HR" })).toHaveCount(0);
    await expect(page.getByRole("link", { name: "Onboarding" })).toHaveCount(0);
    await expect(page.getByRole("link", { name: "Kepatuhan" })).toHaveCount(0);
    await expect(page.getByRole("link", { name: "Pengaturan" })).toHaveCount(0);
  });
});
