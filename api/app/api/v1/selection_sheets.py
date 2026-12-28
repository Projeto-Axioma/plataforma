"""Planilha do Drive que espelha as inscrições. Só a coordenação (ADM) vincula e envia."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import AppSettings, DbSession, require_roles
from app.core.config import Settings
from app.models.edition import Edition
from app.models.user import User, UserRole
from app.schemas.selection import ApplicationsSheetsLinkRequest, ApplicationsSheetsResponse
from app.services.applications_sheets import (
    APPLICATIONS_TAB_NAME,
    ApplicationsPushResult,
    push_applications_to_google_sheets,
)
from app.services.audit import record_audit
from app.services.selection_helpers import get_current_edition

router = APIRouter(prefix="/admin/selection/sheets", tags=["seleção"])

AdmUser = Annotated[User, Depends(require_roles(UserRole.ADM))]


def _response(
    edition: Edition, settings: Settings, result: ApplicationsPushResult | None = None
) -> ApplicationsSheetsResponse:
    sa_info = settings.load_service_account_info()
    spreadsheet_id = edition.applications_sheets_spreadsheet_id
    return ApplicationsSheetsResponse(
        edition_code=edition.code,
        configured=sa_info is not None,
        service_account_email=str(sa_info["client_email"]) if sa_info else None,
        spreadsheet_url=(
            f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit"
            if spreadsheet_id
            else None
        ),
        tab_name=APPLICATIONS_TAB_NAME,
        last_synced_at=edition.applications_last_synced_at,
        applications_count=result.applications_count if result else None,
        sharing_checked=result.sharing_checked if result else None,
    )


@router.get("", response_model=ApplicationsSheetsResponse)
async def get_applications_sheet(
    db: DbSession, _admin: AdmUser, settings: AppSettings
) -> ApplicationsSheetsResponse:
    return _response(await get_current_edition(db), settings)


@router.patch("", response_model=ApplicationsSheetsResponse)
async def link_applications_sheet(
    payload: ApplicationsSheetsLinkRequest,
    db: DbSession,
    admin: AdmUser,
    settings: AppSettings,
) -> ApplicationsSheetsResponse:
    """Vincula a planilha já fazendo o primeiro envio; se ele falha, nada é gravado."""
    edition = await get_current_edition(db)
    edition.applications_sheets_spreadsheet_id = payload.spreadsheet_id
    edition.applications_last_synced_at = None
    result = (
        await push_applications_to_google_sheets(db, edition, settings)
        if payload.spreadsheet_id
        else None
    )
    await record_audit(
        db,
        actor_id=admin.id,
        action="selection.sheets_linked" if result else "selection.sheets_unlinked",
        target=str(edition.id),
        metadata={
            "edition_code": edition.code,
            "spreadsheet_id": payload.spreadsheet_id,
            "applications_count": result.applications_count if result else None,
        },
    )
    await db.commit()
    return _response(edition, settings, result)


@router.post("/push", response_model=ApplicationsSheetsResponse)
async def push_applications_sheet(
    db: DbSession, admin: AdmUser, settings: AppSettings
) -> ApplicationsSheetsResponse:
    edition = await get_current_edition(db)
    result = await push_applications_to_google_sheets(db, edition, settings)
    await record_audit(
        db,
        actor_id=admin.id,
        channel="sync",
        action="selection.sheets_pushed",
        target=str(edition.id),
        metadata={
            "edition_code": edition.code,
            "applications_count": result.applications_count,
        },
    )
    await db.commit()
    return _response(edition, settings, result)
