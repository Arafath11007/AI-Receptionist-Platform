import { expect, test } from '@playwright/test';

const TEST_EMAIL = process.env.E2E_EMAIL ?? 'owner@example.com';
const TEST_PASSWORD = process.env.E2E_PASSWORD ?? 'StrongPassword123!';

test.describe('Auth & Dashboard E2E Flow', () => {
  test('login -> Dashboard KPIs -> Unified Inbox -> Bookings -> Log out', async ({ page }) => {
    // 1. Navigate to /login and sign in
    await page.goto('/login');
    await page.locator('input[type="email"]').fill(TEST_EMAIL);
    await page.locator('input[type="password"]').fill(TEST_PASSWORD);
    await page.getByRole('button', { name: /sign in/i }).click();

    // 2. Verify Dashboard KPIs
    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByRole('heading', { name: 'Operational Dashboard' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Recent Escalations' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Upcoming Bookings' })).toBeVisible();

    // 3. Navigate to Unified Inbox
    await page.goto('/inbox');
    await expect(page).toHaveURL(/\/inbox/);
    await expect(page.getByRole('heading', { name: 'Unified Inbox' })).toBeVisible();

    // 4. Navigate to Bookings
    await page.goto('/bookings');
    await expect(page).toHaveURL(/\/bookings/);
    await expect(page.getByRole('heading', { name: 'Bookings & Schedule' })).toBeVisible();

    // 5. Log out
    await page.getByRole('button', { name: 'Log out' }).click();
    await expect(page).toHaveURL(/\/login/);
  });
});
