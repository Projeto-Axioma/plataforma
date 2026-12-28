"""Pasta do Drive que recebe os documentos de matrícula. Só a coordenação (ADM) vincula."""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AppSettings, DbSession, require_roles
from app.core.config import Settings
from app.models.edition import Edition
from app.models.user import User, UserRole
from app.schemas.selection import DocumentsDriveLinkRequest, DocumentsDriveResponse
from app.services.audit import record_audit
from app.services.enrollment_files import (
    check_folder,
    count_waiting_files,
    schedule_waiting_files,
    send_waiting_files,
)
from app.services.selection_helpers import get_current_edition

router = APIRouter(prefix="/admin/enrollments/drive", tags=["matrícula"])

AdmUser = Annotated[User, Depends(require_roles(UserRole.ADM))]

# Para a resposta não demorar demais. O que sobrar vai em outro clique.
_PUSH_MAX_SECONDS = 20.0


async def _response(
    db: AsyncSession,
    edition: Edition,
    settings: Settings,
    *,
    sharing_checked: bool | None = None,
) -> DocumentsDriveResponse:
    sa_info = settings.load_service_account_info()
    folder_id = edition.documents_drive_folder_id
    return DocumentsDriveResponse(
        edition_code=edition.code,
        configured=sa_info is not None,
        service_account_email=str(sa_info["client_email"]) if sa_info else None,
        url=f"https://drive.google.com/drive/folders/{folder_id}" if folder_id else None,
        sharing_checked=sharing_checked,
        waiting_count=await count_waiting_files(db, edition.id),
    )


@router.get("", response_model=DocumentsDriveResponse)
async def get_documents_folder(
    db: DbSession, _admin: AdmUser, settings: AppSettings
) -> DocumentsDriveResponse:
    return await _response(db, await get_current_edition(db), settings)


@router.patch("", response_model=DocumentsDriveResponse)
async def link_documents_folder(
    payload: DocumentsDriveLinkRequest,
    db: DbSession,
    admin: AdmUser,
    settings: AppSettings,
    background_tasks: BackgroundTasks,
) -> DocumentsDriveResponse:
    """Confere a pasta, grava o vínculo e agenda o envio do que já espera no banco."""
    sharing_checked = (
        await check_folder(payload.folder_id, settings) if payload.folder_id else None
    )
    edition = await get_current_edition(db)
    edition.documents_drive_folder_id = payload.folder_id
    await record_audit(
        db,
        actor_id=admin.id,
        action="enrollment.drive_linked" if payload.folder_id else "enrollment.drive_unlinked",
        target=str(edition.id),
        metadata={"edition_code": edition.code, "folder_id": payload.folder_id},
    )
    await db.commit()
    schedule_waiting_files(background_tasks, db, edition, settings, actor_id=admin.id)
    return await _response(db, edition, settings, sharing_checked=sharing_checked)


@router.post("/push", response_model=DocumentsDriveResponse)
async def push_waiting_documents(
    db: DbSession, admin: AdmUser, settings: AppSettings
) -> DocumentsDriveResponse:
    edition = await get_current_edition(db)
    sent = await send_waiting_files(db, edition, settings, max_seconds=_PUSH_MAX_SECONDS)
    await record_audit(
        db,
        actor_id=admin.id,
        channel="sync",
        action="enrollment.documents_sent",
        target=str(edition.id),
        metadata={"edition_code": edition.code, "documents_count": sent},
    )
    await db.commit()
    return await _response(db, edition, settings)
