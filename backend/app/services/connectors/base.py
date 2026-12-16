from abc import ABC, abstractmethod
from datetime import datetime
from uuid import UUID


class ConnectorError(Exception):
    """Raised when an external calendar connector operation fails."""


class BaseConnector(ABC):
    """Abstract base class for external calendar/booking connectors."""

    @abstractmethod
    async def check_availability(
        self,
        resource_id: UUID,
        start_at: datetime,
        end_at: datetime,
    ) -> bool:
        """Return True if the resource is available in the external calendar."""

    @abstractmethod
    async def create_event(
        self,
        booking_id: UUID,
        resource_id: UUID,
        start_at: datetime,
        end_at: datetime,
        summary: str,
    ) -> str:
        """Create an external calendar event and return its external event ID."""

    @abstractmethod
    async def cancel_event(self, external_event_id: str) -> None:
        """Cancel an existing external calendar event."""


class MockCalendarConnector(BaseConnector):
    """In-memory mock calendar connector for testing and local development."""

    def __init__(self, should_fail: bool = False) -> None:
        self.should_fail = should_fail
        self.events: dict[str, dict[str, object]] = {}

    async def check_availability(
        self,
        resource_id: UUID,
        start_at: datetime,
        end_at: datetime,
    ) -> bool:
        if self.should_fail:
            raise ConnectorError("External calendar availability check failed")
        return True

    async def create_event(
        self,
        booking_id: UUID,
        resource_id: UUID,
        start_at: datetime,
        end_at: datetime,
        summary: str,
    ) -> str:
        if self.should_fail:
            raise ConnectorError("External calendar event creation failed")
        event_id = f"mock-evt-{booking_id}"
        self.events[event_id] = {
            "booking_id": booking_id,
            "resource_id": resource_id,
            "start_at": start_at,
            "end_at": end_at,
            "summary": summary,
            "status": "confirmed",
        }
        return event_id

    async def cancel_event(self, external_event_id: str) -> None:
        if self.should_fail:
            raise ConnectorError("External calendar event cancellation failed")
        if external_event_id in self.events:
            self.events[external_event_id]["status"] = "cancelled"
