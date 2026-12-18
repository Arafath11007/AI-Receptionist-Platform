# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: auth-dashboard.spec.ts >> Auth & Dashboard E2E Flow >> login -> Dashboard KPIs -> Unified Inbox -> Bookings -> Log out
- Location: tests/e2e/auth-dashboard.spec.ts:7:3

# Error details

```
Error: expect(page).toHaveURL(expected) failed

Expected pattern: /\/$/
Received string:  "http://localhost:3001/login?email=owner@acme.local&password=Owner123!"
Timeout: 5000ms

Call log:
  - Expect "toHaveURL" with timeout 5000ms
    2 × locator resolved to <html lang="en">…</html>
      - unexpected value "http://localhost:3001/login?email=owner%40acme.local&password=Owner123%21"
    12 × locator resolved to <html lang="en">…</html>
       - unexpected value "http://localhost:3001/login?email=owner@acme.local&password=Owner123!"

```

```yaml
- text: FrontDesk AI
- main:
  - heading "Welcome back" [level=1]
  - paragraph: Sign in to manage your AI receptionist
  - text: Email address
  - textbox "Email address" [required]:
    - /placeholder: you@company.com
  - text: Password
  - textbox "Password" [required]:
    - /placeholder: ••••••••
  - button "Sign in"
  - paragraph:
    - text: Don't have an account?
    - link "Create one":
      - /url: /register
- contentinfo: © 2026 FrontDesk AI. All rights reserved.
- img
- button "Toggle Nuxt DevTools":
  - img
- text: 17 ms
- button "Toggle Component Inspector":
  - img
```

# Test source

```ts
  1  | import { expect, test } from '@playwright/test';
  2  | 
  3  | const TEST_EMAIL = process.env.E2E_EMAIL ?? 'owner@acme.local';
  4  | const TEST_PASSWORD = process.env.E2E_PASSWORD ?? 'Owner123!';
  5  | 
  6  | test.describe('Auth & Dashboard E2E Flow', () => {
  7  |   test('login -> Dashboard KPIs -> Unified Inbox -> Bookings -> Log out', async ({ page }) => {
  8  |     // 1. Navigate to /login and sign in
  9  |     await page.goto('/login');
  10 |     await page.locator('input[type="email"]').fill(TEST_EMAIL);
  11 |     await page.locator('input[type="password"]').fill(TEST_PASSWORD);
  12 |     await page.getByRole('button', { name: /sign in/i }).click();
  13 | 
  14 |     // 2. Verify Dashboard KPIs
> 15 |     await expect(page).toHaveURL(/\/$/);
     |                        ^ Error: expect(page).toHaveURL(expected) failed
  16 |     await expect(page.getByRole('heading', { name: 'Operational Dashboard' })).toBeVisible();
  17 |     await expect(page.getByRole('heading', { name: 'Recent Escalations' })).toBeVisible();
  18 |     await expect(page.getByRole('heading', { name: 'Upcoming Bookings' })).toBeVisible();
  19 | 
  20 |     // 3. Navigate to Unified Inbox
  21 |     await page.goto('/inbox');
  22 |     await expect(page).toHaveURL(/\/inbox/);
  23 |     await expect(page.getByRole('heading', { name: 'Unified Inbox' })).toBeVisible();
  24 | 
  25 |     // 4. Navigate to Bookings
  26 |     await page.goto('/bookings');
  27 |     await expect(page).toHaveURL(/\/bookings/);
  28 |     await expect(page.getByRole('heading', { name: 'Bookings & Schedule' })).toBeVisible();
  29 | 
  30 |     // 5. Log out
  31 |     await page.getByRole('button', { name: 'Log out' }).click();
  32 |     await expect(page).toHaveURL(/\/login/);
  33 |   });
  34 | });
  35 | 
```