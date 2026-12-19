from datetime import timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select

from app.api.deps import DbSession, require_roles
from app.core.security import ensure_utc, generate_api_key
from app.models.api_key import ApiKey, ApiKeyScope
from app.models.base import utc_now
from app.models.user import User, UserRole
from app.schemas.api_key import (
    ApiKeyCreateRequest,
    ApiKeyCreateResponse,
    ApiKeyListResponse,
    ApiKeyPublic,
)
from app.services.audit import record_audit

router = APIRouter(prefix="/api-keys", tags=["chaves de api"])

StaffKeyUsers = Annotated[
    User,
    Depends(require_roles(UserRole.ADM, UserRole.SUPERVISOR, UserRole.MEMBRO)),
]

MAX_ACTIVE_KEYS_PER_USER = 10


def _serialize_key(key: ApiKey, owner: User | None) -> ApiKeyPublic:
    return ApiKeyPublic(
        id=key.id,
        user_id=key.user_id,
        owner_name=owner.full_name if owner else "Usuário removido",
        owner_email=owner.email if owner else "",
        owner_role=owner.role.value if owner else UserRole.MEMBRO.value,
        name=key.name,
        key_prefix=key.key_prefix,
        scope=key.scope,
        is_revoked=key.is_revoked,
        revoked_at=key.revoked_at,
        expires_at=key.expires_at,
        last_used_at=key.last_used_at,
        created_at=key.created_at,
    )


@router.get("", response_model=ApiKeyListResponse)
async def list_api_keys(
    db: DbSession,
    actor: StaffKeyUsers,
    all_users: Annotated[bool, Query()] = False,
) -> ApiKeyListResponse:
    if all_users and actor.role != UserRole.ADM:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas a administração (ADM) pode listar chaves de toda a equipe.",
        )

    stmt = select(ApiKey).order_by(ApiKey.created_at.desc())
    if not (all_users and actor.role == UserRole.ADM):
        stmt = stmt.where(ApiKey.user_id == actor.id)

    keys = list((await db.execute(stmt)).scalars().all())
    owner_ids = sorted({k.user_id for k in keys})
    owners_map: dict[UUID, User] = {}
    if owner_ids:
        owners_map = {
            u.id: u
            for u in (await db.execute(select(User).where(User.id.in_(owner_ids))))
            .scalars()
            .all()
        }

    return ApiKeyListResponse(
        items=[_serialize_key(k, owners_map.get(k.user_id)) for k in keys],
        can_manage_all=actor.role == UserRole.ADM,
    )


@router.post("", response_model=ApiKeyCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    payload: ApiKeyCreateRequest,
    db: DbSession,
    actor: StaffKeyUsers,
) -> ApiKeyCreateResponse:
    if actor.role == UserRole.SUPERVISOR and payload.scope == ApiKeyScope.READ_WRITE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Supervisores podem emitir apenas chaves no escopo somente leitura.",
        )

    now = utc_now()
    existing_non_revoked = list(
        (
            await db.execute(
                select(ApiKey).where(
                    ApiKey.user_id == actor.id,
                    ApiKey.is_revoked.is_(False),
                )
            )
        )
        .scalars()
        .all()
    )
    active_count = sum(
        1
        for k in existing_non_revoked
        if k.expires_at is None or ensure_utc(k.expires_at) > now
    )
    if active_count >= MAX_ACTIVE_KEYS_PER_USER:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Limite de {MAX_ACTIVE_KEYS_PER_USER} chaves ativas atingido. "
                "Revogue uma chave existente antes de emitir outra."
            ),
        )

    raw_key, key_prefix, key_hash = generate_api_key()
    expires_at = (
        now + timedelta(days=payload.expires_in_days)
        if payload.expires_in_days is not None
        else None
    )
    api_key = ApiKey(
        user_id=actor.id,
        name=payload.name,
        key_prefix=key_prefix,
        key_hash=key_hash,
        scope=payload.scope,
        is_revoked=False,
        expires_at=expires_at,
    )
    db.add(api_key)
    await db.flush()

    await record_audit(
        db,
        actor_id=actor.id,
        action="api_keys.created",
        target=key_prefix,
        metadata={
            "key_id": str(api_key.id),
            "name": api_key.name,
            "scope": api_key.scope.value,
            "expires_in_days": payload.expires_in_days,
        },
    )
    await db.commit()
    await db.refresh(api_key)

    return ApiKeyCreateResponse(
        api_key=_serialize_key(api_key, actor),
        plain_key=raw_key,
    )


@router.post("/{key_id}/revoke", response_model=ApiKeyPublic)
async def revoke_api_key(
    key_id: UUID,
    db: DbSession,
    actor: StaffKeyUsers,
) -> ApiKeyPublic:
    api_key = (
        await db.execute(select(ApiKey).where(ApiKey.id == key_id))
    ).scalar_one_or_none()
    if api_key is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chave de API não encontrada.",
        )
    if api_key.user_id != actor.id and actor.role != UserRole.ADM:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você só pode revogar as suas próprias chaves de API.",
        )

    if not api_key.is_revoked:
        api_key.is_revoked = True
        api_key.revoked_at = utc_now()
        api_key.revoked_by_id = actor.id
        await record_audit(
            db,
            actor_id=actor.id,
            action="api_keys.revoked",
            target=api_key.key_prefix,
            metadata={
                "key_id": str(api_key.id),
                "owner_user_id": str(api_key.user_id),
            },
        )
        await db.commit()
        await db.refresh(api_key)

    owner = (
        await db.execute(select(User).where(User.id == api_key.user_id))
    ).scalar_one_or_none()
    return _serialize_key(api_key, owner)
