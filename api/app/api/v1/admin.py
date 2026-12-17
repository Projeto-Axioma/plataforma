from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.api.deps import DbSession, require_roles
from app.models.user import User, UserRole
from app.schemas.admin import AdminUsersListResponse, AdminUserUpdateRequest
from app.schemas.auth import UserPublic
from app.services.audit import record_audit

router = APIRouter(prefix="/admin", tags=["administração"])

AdmUser = Annotated[User, Depends(require_roles(UserRole.ADM))]


@router.get("/users", response_model=AdminUsersListResponse)
async def list_users(
    db: DbSession,
    _admin: AdmUser,
) -> AdminUsersListResponse:
    result = await db.execute(select(User).order_by(User.created_at.desc()))
    users = list(result.scalars().all())
    return AdminUsersListResponse(
        total=len(users),
        items=[UserPublic.model_validate(item) for item in users],
    )


@router.patch("/users/{user_id}", response_model=UserPublic)
async def update_user(
    user_id: UUID,
    payload: AdminUserUpdateRequest,
    db: DbSession,
    admin: AdmUser,
) -> UserPublic:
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

    return UserPublic.model_validate(user)
