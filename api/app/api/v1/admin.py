from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.api.deps import AppSettings, DbSession, require_roles
from app.core.config import Settings
from app.models.user import User, UserRole
from app.schemas.admin import AdminUserItem, AdminUsersListResponse, AdminUserUpdateRequest
from app.services.audit import record_audit

router = APIRouter(prefix="/admin", tags=["administração"])

AdmUser = Annotated[User, Depends(require_roles(UserRole.ADM))]


def _to_admin_user_item(user: User, settings: Settings) -> AdminUserItem:
    return AdminUserItem.model_validate(user).model_copy(
        update={"is_protected_owner": settings.is_owner_email(user.email)}
    )


@router.get("/users", response_model=AdminUsersListResponse)
async def list_users(
    db: DbSession,
    settings: AppSettings,
    _admin: AdmUser,
) -> AdminUsersListResponse:
    result = await db.execute(select(User).order_by(User.created_at.desc()))
    users = list(result.scalars().all())
    return AdminUsersListResponse(
        total=len(users),
        items=[_to_admin_user_item(item, settings) for item in users],
    )


@router.patch("/users/{user_id}", response_model=AdminUserItem)
async def update_user(
    user_id: UUID,
    payload: AdminUserUpdateRequest,
    db: DbSession,
    settings: AppSettings,
    admin: AdmUser,
) -> AdminUserItem:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuário não encontrado.",
        )

    if user.id == admin.id:
        if payload.is_active is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Não é permitido desativar a própria conta administrativa.",
            )
        if payload.role is not None and payload.role != UserRole.ADM:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Não é permitido remover o próprio perfil ADM.",
            )

    if settings.is_owner_email(user.email):
        if (payload.role is not None and payload.role != UserRole.ADM) or (
            payload.is_active is False
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    "Esta conta é proprietária protegida da plataforma e não pode ser "
                    "rebaixada nem desativada."
                ),
            )

    changes: dict[str, object] = {}
    if payload.role is not None and payload.role != user.role:
        changes["role"] = {"from": user.role.value, "to": payload.role.value}
        user.role = payload.role
    if payload.is_active is not None and payload.is_active != user.is_active:
        changes["is_active"] = {"from": user.is_active, "to": payload.is_active}
        user.is_active = payload.is_active

    if changes:
        await record_audit(
            db,
            actor_id=admin.id,
            action="admin.user_update",
            target=str(user.id),
            metadata=changes,
        )
        await db.commit()
        await db.refresh(user)

    return _to_admin_user_item(user, settings)
