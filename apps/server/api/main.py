from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routers import auth, catalog, health, member_avatars, mini, uploads, wechat_webhook
from api.routers import agent_chat
from api.routers.admin import (
    analyze as admin_analyze,
    auth as admin_auth,
    broadcasts as admin_broadcasts,
    catalog as admin_catalog,
    chats as admin_chats,
    cursor_agent_chat as admin_cursor_agent_chat,
    dashboard,
    settings as admin_settings,
    stats as admin_stats,
    system as admin_system,
    users as admin_users,
    wechat_kit as admin_wechat_kit,
)
from shared.config import get_settings
from shared.db.session import get_session_factory
from shared.services.admin_auth_service import AdminAuthService
from shared.services.settings_service import SettingsService

log = logging.getLogger("api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    db = get_session_factory()()
    try:
        SettingsService(db).ensure_seed()
        AdminAuthService(db).ensure_bootstrap()
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = get_settings()
    app = FastAPI(
        title="团效助手 API",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(wechat_webhook.router)
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(mini.router, prefix="/api/v1")
    app.include_router(member_avatars.router, prefix="/api/v1")
    app.include_router(catalog.router, prefix="/api/v1")
    app.include_router(agent_chat.router, prefix="/api/v1")
    app.include_router(uploads.router, prefix="/api/v1")
    from api.routers import shop

    app.include_router(shop.router, prefix="/api/v1")
    app.include_router(admin_auth.router, prefix="/api/v1/admin")
    app.include_router(admin_settings.router, prefix="/api/v1/admin")
    app.include_router(admin_users.router, prefix="/api/v1/admin")
    app.include_router(dashboard.router, prefix="/api/v1/admin")
    app.include_router(admin_chats.router, prefix="/api/v1/admin")
    app.include_router(admin_analyze.router, prefix="/api/v1/admin")
    app.include_router(admin_catalog.router, prefix="/api/v1/admin")
    app.include_router(admin_broadcasts.router, prefix="/api/v1/admin")
    app.include_router(admin_stats.router, prefix="/api/v1/admin")
    app.include_router(admin_system.router, prefix="/api/v1/admin")
    app.include_router(admin_cursor_agent_chat.router, prefix="/api/v1/admin")
    app.include_router(admin_wechat_kit.router, prefix="/api/v1/admin")
    return app


app = create_app()
