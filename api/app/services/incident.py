"""Operações de resposta a incidente: revogar chaves, invalidar sessões e modo de emergência.

Usadas pelo script `scripts/kill_switch.py` e pelas rotas de revogação em massa. Todas
são idempotentes: repetir a chamada não causa erro nem efeito colateral além do desejado.
Nenhuma função faz commit; quem chama decide a transação.
"""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.api_key import ApiKey
from app.models.base import utc_now
from app.models.security import SECURITY_STATE_ID, SecurityState
from app.models.user import User
from app.services.audit import record_audit

MAINTENANCE_MODES = ("off", "read_only", "maintenance")
KILL_SWITCH_CHANNEL = "kill_switch"


@dataclass(frozen=True, slots=True)
class SecurityStatus:
    session_epoch: int
    maintenance_mode: str
    reason: str | None
    updated_by: str | None
    active_api_keys: int
    revoked_api_keys: int
    users_total: int

    def as_dict(self) -> dict[str, Any]:
        return {
            "session_epoch": self.session_epoch,
            "maintenance_mode": self.maintenance_mode,
            "reason": self.reason,
            "updated_by": self.updated_by,
            "active_api_keys": self.active_api_keys,
            "revoked_api_keys": self.revoked_api_keys,
            "users_total": self.users_total,
        }


async def get_security_state(db: AsyncSession) -> SecurityState | None:
    # populate_existing: as alterações deste módulo usam UPDATE direto, então a linha em
    # cache na sessão precisa ser relida para refletir o valor atual do banco.
    return (
        await db.execute(
            select(SecurityState)
            .where(SecurityState.id == SECURITY_STATE_ID)
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()


async def get_session_epoch(db: AsyncSession) -> int:
    """Época global das sessões; 0 enquanto o kill switch nunca foi acionado."""
    epoch = (
        await db.execute(
            select(SecurityState.session_epoch).where(SecurityState.id == SECURITY_STATE_ID)
        )
    ).scalar_one_or_none()
    return int(epoch or 0)


async def ensure_security_state(db: AsyncSession) -> SecurityState:
    state = await get_security_state(db)
    if state is not None:
        return state
    try:
        async with db.begin_nested():
            state = SecurityState(id=SECURITY_STATE_ID, session_epoch=0, maintenance_mode="off")
            db.add(state)
            await db.flush()
    except IntegrityError:
        # Outro processo criou a linha ao mesmo tempo.
        state = await get_security_state(db)
        if state is None:  # pragma: no cover - só ocorreria com o banco inconsistente
            raise
    return state


async def read_security_status(db: AsyncSession) -> SecurityStatus:
    state = await get_security_state(db)
    active = (
        await db.execute(
            select(func.count()).select_from(ApiKey).where(ApiKey.is_revoked.is_(False))
        )
    ).scalar_one()
    revoked = (
        await db.execute(
            select(func.count()).select_from(ApiKey).where(ApiKey.is_revoked.is_(True))
        )
    ).scalar_one()
    users_total = (await db.execute(select(func.count()).select_from(User))).scalar_one()
    return SecurityStatus(
        session_epoch=state.session_epoch if state else 0,
        maintenance_mode=state.maintenance_mode if state else "off",
        reason=state.reason if state else None,
        updated_by=state.updated_by if state else None,
        active_api_keys=int(active),
        revoked_api_keys=int(revoked),
        users_total=int(users_total),
    )


async def revoke_api_keys(
    db: AsyncSession,
    *,
    user_id: UUID | None = None,
    reason: str,
    actor_id: UUID | None = None,
    actor_label: str = KILL_SWITCH_CHANNEL,
    channel: str | None = None,
) -> int:
    """Revoga todas as chaves ainda ativas (ou só as de `user_id`). Devolve quantas."""
    conditions = [ApiKey.is_revoked.is_(False)]
    if user_id is not None:
        conditions.append(ApiKey.user_id == user_id)
    result = await db.execute(
        update(ApiKey)
        .where(*conditions)
        .values(
            is_revoked=True,
            revoked_at=utc_now(),
            revoked_by_id=actor_id,
            revoked_reason=reason[:80],
        )
        .execution_options(synchronize_session=False)
    )
    revoked = int(result.rowcount or 0)
    await record_audit(
        db,
        actor_id=actor_id,
        action="api_keys.mass_revoked",
        target=str(user_id) if user_id is not None else "todas",
        metadata={"revoked_count": revoked, "reason": reason, "by": actor_label},
        channel=channel,
    )
    return revoked


async def invalidate_sessions(
    db: AsyncSession,
    *,
    user_id: UUID | None = None,
    reason: str,
    actor_id: UUID | None = None,
    actor_label: str = KILL_SWITCH_CHANNEL,
    channel: str | None = None,
) -> int:
    """Invalida as sessões já emitidas (todas, ou só as de `user_id`).

    Devolve a nova época global, ou a nova versão de sessão do usuário.
    """
    if user_id is not None:
        await db.execute(
            update(User)
            .where(User.id == user_id)
            .values(session_version=User.session_version + 1)
            .execution_options(synchronize_session=False)
        )
        new_value = int(
            (
                await db.execute(select(User.session_version).where(User.id == user_id))
            ).scalar_one_or_none()
            or 0
        )
        target = str(user_id)
    else:
        await ensure_security_state(db)
        await db.execute(
            update(SecurityState)
            .where(SecurityState.id == SECURITY_STATE_ID)
            .values(
                session_epoch=SecurityState.session_epoch + 1,
                reason=reason[:255],
                updated_by=actor_label[:120],
                updated_at=utc_now(),
            )
            .execution_options(synchronize_session=False)
        )
        new_value = await get_session_epoch(db)
        target = "todas"
    await record_audit(
        db,
        actor_id=actor_id,
        action="auth.sessions_invalidated",
        target=target,
        metadata={"new_value": new_value, "reason": reason, "by": actor_label},
        channel=channel,
    )
    return new_value


async def set_maintenance_mode(
    db: AsyncSession,
    mode: str,
    *,
    reason: str,
    actor_id: UUID | None = None,
    actor_label: str = KILL_SWITCH_CHANNEL,
    channel: str | None = None,
) -> tuple[str, str]:
    """Define o modo de emergência. Devolve `(modo_anterior, modo_novo)`."""
    if mode not in MAINTENANCE_MODES:
        raise ValueError(f"Modo inválido: {mode!r}. Use um de {MAINTENANCE_MODES}.")
    state = await ensure_security_state(db)
    previous = state.maintenance_mode
    if previous != mode:
        await db.execute(
            update(SecurityState)
            .where(SecurityState.id == SECURITY_STATE_ID)
            .values(
                maintenance_mode=mode,
                reason=reason[:255],
                updated_by=actor_label[:120],
                updated_at=utc_now(),
            )
            .execution_options(synchronize_session=False)
        )
        await record_audit(
            db,
            actor_id=actor_id,
            action="security.maintenance_mode",
            target=mode,
            metadata={"from": previous, "to": mode, "reason": reason, "by": actor_label},
            channel=channel,
        )
    return previous, mode
