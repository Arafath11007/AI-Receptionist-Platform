from __future__ import annotations

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status

from app.core.security import decode_token
from app.services.realtime import connection_manager

router = APIRouter(tags=["realtime"])


@router.websocket("/ws/inbox")
async def inbox_websocket(
    websocket: WebSocket,
    token: str | None = Query(default=None),
) -> None:
    """Authenticate via JWT query parameter and stream tenant inbox events."""
    if not token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    try:
        payload = decode_token(token)
    except ValueError:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    tenant_id = str(payload["tenant_id"])
    await connection_manager.connect(tenant_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        connection_manager.disconnect(tenant_id, websocket)
