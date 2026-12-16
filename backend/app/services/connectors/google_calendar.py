import logging
from datetime import datetime
from uuid import UUID

import httpx

from app.services.connectors.base import BaseConnector, ConnectorError

logger = logging.getLogger(__name__)


class GoogleCalendarConnector(BaseConnector):
    """Google Calendar v3 REST API connector."""

    BASE_URL = "https://www.googleapis.com/calendar/v3"

    def __init__(
        self,
        access_token: str,
        calendar_id: str = "primary",
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.access_token = access_token
        self.calendar_id = calendar_id
        self._client = client

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }

    async def _request(self, method: str, url: str, json: dict | None = None) -> httpx.Response:
        try:
            if self._client is not None:
                response = await self._client.request(
                    method, url, headers=self._headers(), json=json
                )
            else:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.request(method, url, headers=self._headers(), json=json)
            response.raise_for_status()
            return response
        except httpx.HTTPError as exc:
            logger.error("Google Calendar %s %s failed: %s", method, url, exc)
            raise ConnectorError(f"Google Calendar API request failed: {exc}") from exc

    async def check_availability(
        self,
        resource_id: UUID,
        start_at: datetime,
        end_at: datetime,
    ) -> bool:
        """Check calendar availability via Google Calendar freeBusy API."""
        url = f"{self.BASE_URL}/freeBusy"
        payload = {
            "timeMin": start_at.isoformat(),
            "timeMax": end_at.isoformat(),
            "items": [{"id": self.calendar_id}],
        }
        response = await self._request("POST", url, json=payload)
        data = response.json()
        busy_slots = (
            data.get("calendars", {})
            .get(self.calendar_id, {})
            .get("busy", [])
        )
        return len(busy_slots) == 0

    async def create_event(
        self,
        booking_id: UUID,
        resource_id: UUID,
        start_at: datetime,
        end_at: datetime,
        summary: str,
    ) -> str:
        """Create an event in Google Calendar and return its event ID."""
        url = f"{self.BASE_URL}/calendars/{self.calendar_id}/events"
        payload = {
            "summary": summary,
            "start": {"dateTime": start_at.isoformat()},
            "end": {"dateTime": end_at.isoformat()},
            "extendedProperties": {
                "private": {
                    "booking_id": str(booking_id),
                    "resource_id": str(resource_id),
                }
            },
        }
        response = await self._request("POST", url, json=payload)
        data = response.json()
        event_id = str(data.get("id") or "")
        if not event_id:
            raise ConnectorError("Google Calendar did not return an event ID")
        return event_id

    async def cancel_event(self, external_event_id: str) -> None:
        """Delete/cancel an event in Google Calendar."""
        url = f"{self.BASE_URL}/calendars/{self.calendar_id}/events/{external_event_id}"
        await self._request("DELETE", url)
