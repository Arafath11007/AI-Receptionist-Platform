import httpx

from app.main import app


async def test_health_check_returns_ok() -> None:
    """GET /api/v1/health returns 200 with service metadata."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "ai-receptionist-api",
        "version": "0.1.0",
    }


async def test_unknown_route_returns_standard_error_envelope() -> None:
    """Unknown routes return the standardized error envelope."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/api/v1/nonexistent")

    assert response.status_code == 404
    body = response.json()
    assert "error" in body
    assert body["error"]["code"] == "HTTP_404"
    assert isinstance(body["error"]["request_id"], str)
    assert body["error"]["request_id"].startswith("req_")
