from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import DbSession
from app.models.edition import Edition
from app.schemas.admin import EditionPublic

router = APIRouter(prefix="/editions", tags=["edições"])


@router.get("", response_model=list[EditionPublic])
async def list_editions(db: DbSession) -> list[EditionPublic]:
    result = await db.execute(select(Edition).order_by(Edition.code.desc()))
    return [EditionPublic.model_validate(item) for item in result.scalars().all()]
