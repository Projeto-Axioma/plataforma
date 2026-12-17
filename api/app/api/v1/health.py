from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import AppSettings, DbSession

router = APIRouter(tags=["saúde"])


@router.get("/health")
async def healthcheck(db: DbSession, settings: AppSettings) -> dict[str, str]:
    await db.execute(text("SELECT 1"))
    return {
        "status": "ok",
        "database": "ok",
        "env": settings.app_env,
    }
