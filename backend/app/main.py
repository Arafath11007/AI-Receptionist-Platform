from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.admin import router as admin_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.auth import router as auth_router
from app.api.v1.billing import router as billing_router
from app.api.v1.bookings import router as bookings_router
from app.api.v1.health import router as health_router
from app.api.v1.inbox import router as inbox_router
from app.api.v1.integrations import router as integrations_router
from app.api.v1.knowledge import router as knowledge_router
from app.api.v1.roles import router as roles_router
from app.api.v1.tenants import router as tenants_router
from app.api.v1.webhooks import router as webhooks_router
from app.api.v1.ws import router as ws_router
from app.core.config import get_settings
from app.core.errors import register_error_handlers


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    application = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        debug=settings.DEBUG,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_error_handlers(application)

    api_v1_router = APIRouter(prefix=settings.API_V1_PREFIX)
    api_v1_router.include_router(health_router)
    api_v1_router.include_router(auth_router)
    api_v1_router.include_router(tenants_router)
    api_v1_router.include_router(inbox_router)
    api_v1_router.include_router(integrations_router)
    api_v1_router.include_router(knowledge_router)
    api_v1_router.include_router(bookings_router)
    api_v1_router.include_router(webhooks_router)
    api_v1_router.include_router(analytics_router)
    api_v1_router.include_router(admin_router)
    api_v1_router.include_router(roles_router)
    api_v1_router.include_router(billing_router)
    api_v1_router.include_router(ws_router)
    application.include_router(api_v1_router)

    return application


app = create_app()
