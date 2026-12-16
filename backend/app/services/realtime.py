from __future__ import annotations

from collections import defaultdict
from typing import Any
from uuid import UUID

from fastapi import WebSocket


class ConnectionManager:
    """Manages active WebSocket connections grouped by tenant ID."""

    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, tenant_id: UUID | str, websocket: WebSocket) -> None:
        """Accept a WebSocket connection and register it under the given tenant."""
        await websocket.accept()
        self._connections[str(tenant_id)].add(websocket)

    def disconnect(self, tenant_id: UUID | str, websocket: WebSocket) -> None:
        """Remove a WebSocket connection from the tenant's active pool."""
        key = str(tenant_id)
        sockets = self._connections.get(key)
        if not sockets:
            return
        sockets.discard(websocket)
        if not sockets:
            self._connections.pop(key, None)

    async def broadcast_to_tenant(self, tenant_id: UUID | str, event: dict[str, Any]) -> None:
        """Send a JSON event to all active WebSocket connections for a tenant."""
        key = str(tenant_id)
        sockets = list(self._connections.get(key, ()))
        for websocket in sockets:
            try:
                await websocket.send_json(event)
            except Exception:
                self.disconnect(key, websocket)


connection_manager = ConnectionManager()
