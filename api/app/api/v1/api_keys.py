from datetime import timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select

from app.api.deps import AppSettings, DbSession, require_roles
from app.core.client_info import get_client_ip, get_user_agent
from app.core.rate_limit import SlidingWindowLimiter
from app.core.security import (
    API_KEY_PREFIX,
    api_key_hash_matches,
    ensure_utc,
    generate_api_key,
    hash_api_key,
)
from app.models.api_key import ApiKey, ApiKeyScope, ApiKeyUsage
from app.models.audit import AuditLog
from app.models.base import utc_now
from app.models.user import User, UserRole
from app.schemas.api_key import (
    ApiKeyAlertItem,
    ApiKeyCreateRequest,
    ApiKeyCreateResponse,
    ApiKeyLeakReportRequest,
    ApiKeyLeakReportResponse,
    ApiKeyListResponse,
    ApiKeyOriginItem,
    ApiKeyPublic,
    ApiKeyRevokeAllRequest,
    ApiKeyRevokeAllResponse,
    ApiKeyUsageResponse,
)
from app.services.api_key_guard import LEAK_REPORT_REASON, count_tracked_origins
from app.services.audit import record_audit
from app.services.incident import revoke_api_keys

router = APIRouter(prefix="/api-keys", tags=["chaves de api"])

StaffKeyUsers = Annotated[
    User,
    Depends(require_roles(UserRole.ADM, UserRole.SUPERVISOR, UserRole.MEMBRO)),
]

MAX_ACTIVE_KEYS_PER_USER = 10

# A rota de aviso de vazamento não exige login; o teto global evita que vire um meio
# de sobrecarregar o banco.
_leak_report_limiter = SlidingWindowLimiter(max_keys=8)
_LEAK_REPORTS_PER_MINUTE = 60


def _serialize_key(
    key: ApiKey,
    owner: User | None,
    *,
    origin_count: int = 0,
) -> ApiKeyPublic:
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
        last_used_ip=key.last_used_ip,
        last_used_user_agent=key.last_used_user_agent,
        use_count=key.use_count or 0,
        origin_count=origin_count,
        anomaly_count=key.anomaly_count or 0,
        last_anomaly_at=key.last_anomaly_at,
        last_anomaly_kind=key.last_anomaly_kind,
        revoked_reason=key.revoked_reason,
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

    origins_by_key = await count_tracked_origins(db, [k.id for k in keys])
    return ApiKeyListResponse(
        items=[
            _serialize_key(
                k,
                owners_map.get(k.user_id),
                origin_count=origins_by_key.get(k.id, 0),
            )
            for k in keys
        ],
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


@router.post("/revoke-all", response_model=ApiKeyRevokeAllResponse)
async def revoke_all_api_keys(
    payload: ApiKeyRevokeAllRequest,
    db: DbSession,
    actor: StaffKeyUsers,
) -> ApiKeyRevokeAllResponse:
    """Revogação em massa: as próprias chaves, as de um usuário ou todas (ADM)."""
    wants_others = payload.all_users or (
        payload.user_id is not None and payload.user_id != actor.id
    )
    if wants_others and actor.role != UserRole.ADM:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas a administração (ADM) pode revogar chaves de outras pessoas.",
        )
    if payload.all_users and payload.user_id is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Informe `user_id` ou `all_users`, não os dois.",
        )

    target_user_id = None if payload.all_users else (payload.user_id or actor.id)
    revoked_count = await revoke_api_keys(
        db,
        user_id=target_user_id,
        reason="revogacao_em_massa",
        actor_id=actor.id,
        actor_label=actor.email,
    )
    await db.commit()
    return ApiKeyRevokeAllResponse(revoked_count=revoked_count)


@router.post("/report-leak", response_model=ApiKeyLeakReportResponse)
async def report_leaked_api_key(
    payload: ApiKeyLeakReportRequest,
    request: Request,
    db: DbSession,
    settings: AppSettings,
) -> ApiKeyLeakReportResponse:
    """Revoga na hora uma chave que apareceu onde não devia.

    Não exige login: quem tem a chave em mãos já poderia usá-la, então revogá-la só
    reduz o dano. É a rota que um varredor de segredos (CI próprio ou o programa de
    parceiros do GitHub) chama ao encontrar uma chave `axm_` exposta. A resposta é a
    mesma para chave válida, inválida ou já revogada.
    """
    rate = _leak_report_limiter.hit(
        "global", limit=_LEAK_REPORTS_PER_MINUTE, window_seconds=60
    )
    if not rate.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Muitas notificações em sequência. Tente novamente em instantes.",
            headers={"Retry-After": str(rate.retry_after_seconds)},
        )

    raw_key = payload.key.strip()
    received = ApiKeyLeakReportResponse(status="recebido")
    if not raw_key.startswith(API_KEY_PREFIX):
        return received

    key_hash = hash_api_key(raw_key)
    api_key = (
        await db.execute(select(ApiKey).where(ApiKey.key_hash == key_hash))
    ).scalar_one_or_none()
    if api_key is None or not api_key_hash_matches(api_key.key_hash, key_hash):
        return received

    if not api_key.is_revoked:
        api_key.is_revoked = True
        api_key.revoked_at = utc_now()
        api_key.revoked_reason = LEAK_REPORT_REASON
        await record_audit(
            db,
            actor_id=api_key.user_id,
            action="api_keys.leak_reported",
            target=api_key.key_prefix,
            metadata={
                "key_id": str(api_key.id),
                "ip": get_client_ip(request, settings),
                "user_agent": get_user_agent(request)[:120],
            },
            channel="scanner",
        )
        await db.commit()
    return received


@router.get("/{key_id}/usage", response_model=ApiKeyUsageResponse)
async def get_api_key_usage(
    key_id: UUID,
    db: DbSession,
    actor: StaffKeyUsers,
) -> ApiKeyUsageResponse:
    """Onde a chave foi usada (origens agregadas por IP) e os alertas que ela gerou."""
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
            detail="Você só pode consultar o uso das suas próprias chaves de API.",
        )

    origins = list(
        (
            await db.execute(
                select(ApiKeyUsage)
                .where(ApiKeyUsage.api_key_id == api_key.id)
                .order_by(ApiKeyUsage.last_seen_at.desc())
                .limit(200)
            )
        )
        .scalars()
        .all()
    )
    audit_rows = list(
        (
            await db.execute(
                select(AuditLog)
                .where(
                    AuditLog.action == "api_keys.anomaly",
                    AuditLog.target == api_key.key_prefix,
                )
                .order_by(AuditLog.created_at.desc())
                .limit(100)
            )
        )
        .scalars()
        .all()
    )
    alerts = [
        ApiKeyAlertItem(
            created_at=row.created_at,
            kinds=[str(kind) for kind in (row.metadata_json or {}).get("kinds", [])],
            ip=str((row.metadata_json or {}).get("ip", "")),
            user_agent=str((row.metadata_json or {}).get("user_agent", "")),
            action_taken=str((row.metadata_json or {}).get("action_taken", "")),
        )
        for row in audit_rows
        if (row.metadata_json or {}).get("key_id") == str(api_key.id)
    ]

    owner = (
        await db.execute(select(User).where(User.id == api_key.user_id))
    ).scalar_one_or_none()
    return ApiKeyUsageResponse(
        api_key=_serialize_key(api_key, owner, origin_count=len(origins)),
        origins=[
            ApiKeyOriginItem(
                ip=item.ip,
                network=item.network,
                user_agent=item.user_agent,
                request_count=item.request_count,
                first_seen_at=item.first_seen_at,
                last_seen_at=item.last_seen_at,
            )
            for item in origins
        ],
        alerts=alerts,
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
        api_key.revoked_reason = "manual"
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
    origins_by_key = await count_tracked_origins(db, [api_key.id])
    return _serialize_key(api_key, owner, origin_count=origins_by_key.get(api_key.id, 0))
