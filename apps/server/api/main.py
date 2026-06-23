from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routers import auth, health
from api.routers.admin import dashboard, settings as admin_settings, stubs, users as admin_users
from shared.config import get_settings
from shared.db.session import get_session_factory
from shared.services.settings_service import SettingsService


@asynccontextmanager
async def lifespan(app: FastAPI):
    db = get_session_factory()()
    try:
        SettingsService(db).ensure_seed()
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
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
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(admin_settings.router, prefix="/api/v1/admin")
    app.include_router(admin_users.router, prefix="/api/v1/admin")
    app.include_router(dashboard.router, prefix="/api/v1/admin")
    app.include_router(stubs.router, prefix="/api/v1/admin")
    return app


app = create_app()
