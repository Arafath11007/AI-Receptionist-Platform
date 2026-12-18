# RC1 Master Task Board

**Last Updated:** 2026-12-17

| Task ID | Description | Assigned Agent | Priority | Dependencies | Files Affected | Status | Test Evidence | Completion Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **RC1-01** | Ruff lint cleanup across backend | `backend-developer` | High | None | `backend/app/*`, `backend/tests/*` | **VERIFIED** | `ruff check .` → 0 errors | All checks passed |
| **RC1-02** | Backend unit & security test suite | `backend-developer` | Critical | RC1-01 | `backend/tests/unit/*` | **VERIFIED** | `pytest tests/unit -v` → 63 passed | Includes 19 AI acceptance + 6 security tests |
| **RC1-03** | PostgreSQL integration test suite | `Tester` | Critical | Docker Postgres | `backend/tests/integration/test_api_postgres.py` | **VERIFIED** | `RUN_INTEGRATION_TESTS=1 pytest tests/integration -v` → 1 passed | Verified against live Postgres 16 |
| **RC1-04** | Frontend typecheck & production build | `front-end-developer` | Critical | None | `frontend/*` | **VERIFIED** | `npx nuxi typecheck && npm run build` → 0 errors | Typecheck & Nitro build passed |
| **RC1-05** | Playwright E2E test execution | `Tester` | Critical | Running backend + frontend | `frontend/tests/e2e/auth-dashboard.spec.ts`, `docs/E2E_TEST_REPORT.md` | **IN PROGRESS** | `npx playwright test` | Re-running with seeded `owner@acme.local` |
| **RC1-06** | Redis `jti` revocation, rate limiting, PII logging | `backend-developer` | Critical | Redis 7 | `app/core/revocation.py`, `rate_limit.py`, `logging.py`, `webhooks.py` | **VERIFIED** | `test_security_hardening.py` → 6 passed | Webhook rate limit attached |
| **RC1-07** | Real AI (Gemini) live smoke test | `Tester` | High | `GEMINI_API_KEY` | `docs/AI_PROVIDER_SMOKE_TEST.md` | **BLOCKED** | 19/19 fallback/guardrail tests pass | Blocked on live `GEMINI_API_KEY` |
| **RC1-08** | Live Channel (WhatsApp, SMS, Email) smoke tests | `backend-developer` / `Tester` | High | Provider sandbox creds | `docs/INTEGRATION_TEST_REPORT.md` | **BLOCKED** | Unit-tested with mocks | Blocked on live provider credentials |
| **RC1-09** | Google Calendar live OAuth2 smoke test | `Tester` | High | Google OAuth2 creds | `docs/GOOGLE_CALENDAR_TEST_REPORT.md` | **BLOCKED** | Unit-tested (`test_connectors.py`) | Blocked on Google OAuth2 credentials |
| **RC1-10** | Staging Docker + Caddy TLS + Backup/Restore scripts | `Strategist` / `backend-developer` | Critical | None | `docker-compose.staging.yml`, `Caddyfile`, `scripts/backup.sh`, `scripts/restore.sh` | **CODE COMPLETE** | Configs & scripts created | Staging host provisioning pending |
