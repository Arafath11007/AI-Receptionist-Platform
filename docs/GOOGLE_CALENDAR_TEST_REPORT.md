# Google Calendar Connector Test Report

## 1. Unit Test Coverage (`backend/tests/unit/test_connectors.py`)
- **Command**: `cd backend && .venv/bin/pytest tests/unit/test_connectors.py -v`
- **Result**: **6 passed in 0.10s** (all tests in `test_connectors.py` passed).
- **`GoogleCalendarConnector` Test**: `test_google_calendar_connector_error_handling` (`PASSED`)
  - Uses `httpx.MockTransport` returning HTTP `503 Service Unavailable` (`{"error": "Service Unavailable"}`).
  - Instantiates `GoogleCalendarConnector(access_token="bad-token", client=client)`.
  - Verifies that `ConnectorError` is raised for all three calendar operations:
    1. `await connector.check_availability(uuid4(), now, now)`
    2. `await connector.create_event(uuid4(), uuid4(), now, now, "Consultation")`
    3. `await connector.cancel_event("evt-123")`

## 2. `pending_sync` Fallback Behavior
- **Location**: `backend/app/api/v1/bookings.py` (`create_booking`, lines 291–306)
- **Behavior**:
  - When `connector.create_event(...)` succeeds, `booking.external_event_id` is set to the returned `external_id` and `booking.status` is set to `"confirmed"`.
  - When `connector.create_event(...)` raises `ConnectorError` (e.g., due to Google Calendar API unavailability, expired/invalid OAuth2 token, or network failure), the exception is caught and `booking.status` falls back to `"pending_sync"` before committing to the database.
  - `pending_sync` bookings are also tracked in `backend/app/api/v1/analytics.py` (`pending_sync_bookings` count).

## 3. Live OAuth2 Integration Status: `BLOCKED`
- **Status**: **BLOCKED** — Live Google Calendar OAuth2 API calls cannot be executed in this environment because no Google OAuth2 client credentials or refresh/access tokens are configured.
- **Setup Instructions to Unblock**:
  1. In Google Cloud Console, create or select a project and enable the **Google Calendar API**.
  2. Configure an **OAuth 2.0 Client ID** (Web application) and obtain a valid **access token** / **refresh token** with the `https://www.googleapis.com/auth/calendar` scope.
  3. Configure the backend environment variables (e.g., in `backend/.env`) with your Google OAuth2 credentials and calendar connector settings so `get_calendar_connector` resolves a live `GoogleCalendarConnector` instead of a mock/unconfigured token.
  4. Re-run calendar booking creation and cancellation flows against a test calendar to verify end-to-end event creation, availability checks, and cancellation.
