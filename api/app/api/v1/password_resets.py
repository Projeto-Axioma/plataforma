"""Senhas esquecidas: os pedidos à espera e a geração do link, só para ADM."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.api.deps import DbSession, require_roles
from app.core.security import ensure_utc
from app.models.user import User, UserRole
from app.schemas.admin import (
    PasswordResetLinkRequest,
    PasswordResetLinkResponse,
    WaitingPasswordReset,
)
from app.services.audit import record_audit
from app.services.password_reset import has_local_password, issue_code, waiting_requests

router = APIRouter(prefix="/admin/password-resets", tags=["administração"])

AdmUser = Annotated[User, Depends(require_roles(UserRole.ADM))]


@router.get("", response_model=list[WaitingPasswordReset])
async def list_waiting_password_resets(
    db: DbSession, _admin: AdmUser
) -> list[WaitingPasswordReset]:
    return [
        WaitingPasswordReset(
            email=user.email, full_name=user.full_name, requested_at=ensure_utc(requested_at)
        )
        for user, requested_at in await waiting_requests(db)
    ]


@router.post("", response_model=PasswordResetLinkResponse)
async def issue_password_reset_link(
    payload: PasswordResetLinkRequest, db: DbSession, admin: AdmUser
) -> PasswordResetLinkResponse:
    """O código sai nesta resposta e em nenhuma outra. O painel monta o link com ele."""
    user = await db.scalar(select(User).where(User.email == payload.email))
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Não há conta com este e-mail.")
    if not has_local_password(user):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Esta conta entra pelo Google e não tem senha no site.",
        )
    if not user.is_active:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Esta conta está desativada. Reative-a antes de gerar o link.",
        )

    code, expires_at = await issue_code(db, user)
    await record_audit(
        db, actor_id=admin.id, action="auth.password_reset_link_issued", target=str(user.id)
    )
    await db.commit()
    return PasswordResetLinkResponse(
        email=user.email, full_name=user.full_name, code=code, expires_at=expires_at
    )
