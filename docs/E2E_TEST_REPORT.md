# E2E Test Report (Phase 1 - Playwright)

## 1. Playwright & Chromium Installation Status
- **Playwright**: Installed and operational (`npx playwright test` executed successfully).
- **Chromium**: Installed and operational (launched `[chromium]` project via `Desktop Chrome` device profile).

## 2. Test Execution Results
- **Command**: `cd /home/c817/Documents/Works/Personal/AIReceptionistPlatform/frontend && npx playwright test`
- **Configuration**: `frontend/playwright.config.ts` (`testDir: './tests/e2e'`, `baseURL: process.env.E2E_BASE_URL || 'http://localhost:3001'`, `trace: 'on-first-retry'`, `reporter: [['list'], ['html', { open: 'never' }]]`)
- **Summary**: **0 passed, 1 failed** (1 test total, duration: `9.6s`)
- **Failure Details**:
  - **Test**: `[chromium] › tests/e2e/auth-dashboard.spec.ts:7:3 › Auth & Dashboard E2E Flow › login -> Dashboard KPIs -> Unified Inbox -> Bookings -> Log out`
  - **Error**: `Error: expect(page).toHaveURL(expected) failed`
    - **Expected pattern**: `/\/$/`
    - **Received string**: `"http://localhost:3001/login?email=owner@acme.local&password=Owner123!"`
    - **Timeout**: `5000ms`
  - **Call log**:
    - `Expect "toHaveURL" with timeout 5000ms`
    - `2 × locator resolved to <html lang="en">…</html> - unexpected value "http://localhost:3001/login?email=owner%40acme.local&password=Owner123%21"`
    - `12 × locator resolved to <html lang="en">…</html> - unexpected value "http://localhost:3001/login?email=owner@acme.local&password=Owner123!"`
  - **Location**: `tests/e2e/auth-dashboard.spec.ts:15:24`
  - **Analysis**: With both the backend (`uvicorn` on port 8001) and frontend (`nuxt dev` on port 3001) running, the login form submitted as a standard GET query (`http://localhost:3001/login?email=owner@acme.local&password=Owner123!`) instead of redirecting to `/`, causing `expect(page).toHaveURL(/\/$/)` to time out after 5000ms.

## 3. Coverage of `tests/e2e/auth-dashboard.spec.ts`
The spec file covers a single end-to-end user journey (`Auth & Dashboard E2E Flow`):
1. **Login (`/login`)**: Navigates to `/login`, fills `input[type="email"]` and `input[type="password"]` (using `E2E_EMAIL` / `E2E_PASSWORD` or defaults `owner@example.com` / `StrongPassword123!`), and clicks the `Sign in` button.
2. **Dashboard KPIs (`/`)**: Verifies redirect to `/` and visibility of headings `Operational Dashboard`, `Recent Escalations`, and `Upcoming Bookings`.
3. **Unified Inbox (`/inbox`)**: Navigates to `/inbox`, verifies URL `/\/inbox/`, and checks visibility of heading `Unified Inbox`.
4. **Bookings (`/bookings`)**: Navigates to `/bookings`, verifies URL `/\/bookings/`, and checks visibility of heading `Bookings & Schedule`.
5. **Log out**: Clicks the `Log out` button and verifies redirect back to `/login`.
