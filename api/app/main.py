import logging
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import health
from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.db.session import AsyncSessionLocal
from app.services.audit import reset_audit_channel, restore_audit_channel
from app.services.seed import ensure_initial_data

logger = logging.getLogger("axioma.app")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    try:
        async with AsyncSessionLocal() as session:
            await ensure_initial_data(session, settings)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Seed inicial adiado na inicialização: %s", exc)
    yield


def create_app(settings_override: Settings | None = None) -> FastAPI:
    settings = settings_override or get_settings()

    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
    )

    if settings_override is not None:
        application.dependency_overrides[get_settings] = lambda: settings_override

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def _bind_audit_channel(request: Request, call_next):
        token = reset_audit_channel("web")
        try:
            return await call_next(request)
        finally:
            restore_audit_channel(token)

    application.include_router(health.router)
    application.include_router(api_router)

    @application.get("/")
    async def root(
        active_settings: Annotated[Settings, Depends(get_settings)],
    ) -> dict[str, str]:
        return {
            "service": active_settings.app_name,
            "env": active_settings.app_env,
            "docs": "/docs",
        }

    return application


app = create_app()
