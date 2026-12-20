"""Registro de uso e detecção de anomalia das chaves de API (`axm_`).

A cada requisição autenticada por chave, `track_api_key_use`:

1. atualiza o último uso (momento, IP, user-agent) e o contador da chave;
2. agrega o uso por origem em `api_key_usage` (é o que o ADM vê no painel);
3. compara a origem com o histórico da chave e registra alertas em `audit_logs`
   (`api_keys.anomaly`) quando há IP novo, rede nova, uso após muito tempo parada
   ou origens demais;
4. conforme `API_KEY_ANOMALY_ACTION`, só alerta (padrão) ou revoga a chave.

Nada aqui pode derrubar uma requisição legítima: qualquer falha de banco no registro
é contida em um SAVEPOINT e apenas registrada em log.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.client_info import UNKNOWN_IP, network_prefix
from app.core.config import Settings
from app.core.rate_limit import anomaly_throttle
from app.core.security import ensure_utc
from app.models.api_key import API_KEY_USAGE_OVERFLOW_IP, ApiKey, ApiKeyUsage
from app.services.audit import record_audit

logger = logging.getLogger("axioma.api_keys")

ANOMALY_NEW_IP = "ip_novo"
ANOMALY_NEW_NETWORK = "rede_nova"
ANOMALY_DORMANT = "uso_apos_inatividade"
ANOMALY_MANY_ORIGINS = "origens_demais"
ANOMALY_RATE_LIMITED = "pico_de_chamadas"
ANOMALY_REVOKED_KEY_USED = "chave_revogada_em_uso"

# Anomalias que, com API_KEY_ANOMALY_ACTION=revoke, revogam a chave na hora.
_REVOKING_ANOMALIES = frozenset({ANOMALY_NEW_NETWORK, ANOMALY_DORMANT, ANOMALY_MANY_ORIGINS})

AUTO_REVOKE_REASON = "anomalia_detectada"
LEAK_REPORT_REASON = "vazamento_reportado"


@dataclass(slots=True)
class UsageOutcome:
    anomalies: list[str] = field(default_factory=list)
    revoked: bool = False


async def _upsert_usage(
    db: AsyncSession,
    *,
    api_key_id: UUID,
    ip: str,
    network: str,
    user_agent: str,
    now: datetime,
) -> None:
    updated = await db.execute(
        update(ApiKeyUsage)
        .where(ApiKeyUsage.api_key_id == api_key_id, ApiKeyUsage.ip == ip)
        .values(
            request_count=ApiKeyUsage.request_count + 1,
            last_seen_at=now,
            user_agent=user_agent,
        )
        .execution_options(synchronize_session=False)
    )
    if updated.rowcount:
        return
    try:
        async with db.begin_nested():
            db.add(
                ApiKeyUsage(
                    api_key_id=api_key_id,
                    ip=ip,
                    network=network,
                    user_agent=user_agent,
                    request_count=1,
                    first_seen_at=now,
                    last_seen_at=now,
                )
            )
            await db.flush()
    except IntegrityError:
        # Duas requisições simultâneas da mesma origem: a outra criou a linha primeiro.
        await db.execute(
            update(ApiKeyUsage)
            .where(ApiKeyUsage.api_key_id == api_key_id, ApiKeyUsage.ip == ip)
            .values(request_count=ApiKeyUsage.request_count + 1, last_seen_at=now)
            .execution_options(synchronize_session=False)
        )


async def record_api_key_anomaly(
    db: AsyncSession,
    *,
    api_key_id: UUID,
    key_prefix: str,
    owner_id: UUID | None,
    kinds: list[str],
    ip: str,
    user_agent: str,
    now: datetime,
    action_taken: str,
) -> None:
    """Grava o alerta na trilha de auditoria e marca a chave para o painel do ADM."""
    await db.execute(
        update(ApiKey)
        .where(ApiKey.id == api_key_id)
        .values(
            anomaly_count=ApiKey.anomaly_count + 1,
            last_anomaly_at=now,
            last_anomaly_kind=",".join(kinds)[:80],
        )
        .execution_options(synchronize_session=False)
    )
    await record_audit(
        db,
        actor_id=owner_id,
        action="api_keys.anomaly",
        target=key_prefix,
        metadata={
            "key_id": str(api_key_id),
            "kinds": kinds,
            "ip": ip,
            "user_agent": user_agent[:120],
            "action_taken": action_taken,
        },
        channel="mcp",
    )
    # Grava já, dentro do SAVEPOINT de quem chamou, para que uma falha aqui seja contida.
    await db.flush()


async def track_api_key_use(
    db: AsyncSession,
    *,
    api_key: ApiKey,
    ip: str,
    user_agent: str,
    settings: Settings,
    now: datetime,
) -> UsageOutcome:
    """Registra o uso e devolve as anomalias encontradas. Não faz commit."""
    outcome = UsageOutcome()
    # Lidos antes do SAVEPOINT: se ele for desfeito, os atributos da chave não podem
    # ficar expirados (uma releitura implícita falharia na sessão assíncrona).
    key_id = api_key.id
    key_prefix = api_key.key_prefix
    owner_id = api_key.user_id
    previous_use = api_key.last_used_at
    try:
        async with db.begin_nested():
            network = network_prefix(ip)
            known = (
                await db.execute(
                    select(ApiKeyUsage.ip, ApiKeyUsage.network).where(
                        ApiKeyUsage.api_key_id == key_id
                    )
                )
            ).all()
            known_ips = {row.ip for row in known}
            known_networks = {row.network for row in known}
            # A primeira origem registrada vira a referência da chave. Chaves usadas
            # antes de este registro existir não geram alerta no primeiro uso.
            has_history = bool(known_ips)

            tracked_ip = ip
            if ip not in known_ips:
                tracked_origins = len(known_ips - {API_KEY_USAGE_OVERFLOW_IP})
                if tracked_origins >= settings.api_key_max_tracked_origins:
                    tracked_ip = API_KEY_USAGE_OVERFLOW_IP
                    outcome.anomalies.append(ANOMALY_MANY_ORIGINS)
                elif has_history and ip != UNKNOWN_IP:
                    outcome.anomalies.append(
                        ANOMALY_NEW_IP if network in known_networks else ANOMALY_NEW_NETWORK
                    )

            if previous_use is not None and now - ensure_utc(previous_use) >= timedelta(
                days=settings.api_key_dormant_days
            ):
                outcome.anomalies.append(ANOMALY_DORMANT)

            await db.execute(
                update(ApiKey)
                .where(ApiKey.id == key_id)
                .values(
                    last_used_at=now,
                    last_used_ip=ip[:45],
                    last_used_user_agent=user_agent,
                    use_count=ApiKey.use_count + 1,
                )
                .execution_options(synchronize_session=False)
            )
            await _upsert_usage(
                db,
                api_key_id=key_id,
                ip=tracked_ip,
                network=network if tracked_ip == ip else "",
                user_agent=user_agent,
                now=now,
            )

            if outcome.anomalies:
                should_revoke = settings.api_key_anomaly_action == "revoke" and bool(
                    _REVOKING_ANOMALIES.intersection(outcome.anomalies)
                )
                # Um alerta por chave, tipo e origem a cada hora, para não inundar a trilha.
                throttle_key = f"{key_id}:{','.join(sorted(outcome.anomalies))}:{tracked_ip}"
                first_in_window = anomaly_throttle.hit(
                    throttle_key, limit=1, window_seconds=3600
                ).allowed
                if should_revoke or first_in_window:
                    await record_api_key_anomaly(
                        db,
                        api_key_id=key_id,
                        key_prefix=key_prefix,
                        owner_id=owner_id,
                        kinds=outcome.anomalies,
                        ip=ip,
                        user_agent=user_agent,
                        now=now,
                        action_taken="revogada" if should_revoke else "alerta",
                    )
                if should_revoke:
                    await db.execute(
                        update(ApiKey)
                        .where(ApiKey.id == key_id, ApiKey.is_revoked.is_(False))
                        .values(
                            is_revoked=True,
                            revoked_at=now,
                            revoked_reason=AUTO_REVOKE_REASON,
                        )
                        .execution_options(synchronize_session=False)
                    )
                    outcome.revoked = True
    except SQLAlchemyError:
        logger.exception("Falha ao registrar o uso da chave de API %s.", key_prefix)
        return UsageOutcome()
    return outcome


async def note_rate_limited(
    db: AsyncSession,
    *,
    api_key: ApiKey,
    ip: str,
    user_agent: str,
    now: datetime,
) -> None:
    """Registra (no máximo uma vez por hora e por chave) que o limite foi estourado."""
    key_id = api_key.id
    if not anomaly_throttle.hit(
        f"{key_id}:{ANOMALY_RATE_LIMITED}", limit=1, window_seconds=3600
    ).allowed:
        return
    try:
        async with db.begin_nested():
            await record_api_key_anomaly(
                db,
                api_key_id=key_id,
                key_prefix=api_key.key_prefix,
                owner_id=api_key.user_id,
                kinds=[ANOMALY_RATE_LIMITED],
                ip=ip,
                user_agent=user_agent,
                now=now,
                action_taken="bloqueio_temporario",
            )
        await db.commit()
    except SQLAlchemyError:
        logger.exception("Falha ao registrar o pico de chamadas da chave %s.", api_key.key_prefix)


async def note_revoked_key_used(
    db: AsyncSession,
    *,
    api_key: ApiKey,
    ip: str,
    user_agent: str,
    now: datetime,
) -> None:
    """Alguém tentou usar uma chave já revogada: forte indício de que ela vazou."""
    key_id = api_key.id
    if not anomaly_throttle.hit(
        f"{key_id}:{ANOMALY_REVOKED_KEY_USED}:{ip}", limit=1, window_seconds=3600
    ).allowed:
        return
    try:
        async with db.begin_nested():
            await record_api_key_anomaly(
                db,
                api_key_id=key_id,
                key_prefix=api_key.key_prefix,
                owner_id=api_key.user_id,
                kinds=[ANOMALY_REVOKED_KEY_USED],
                ip=ip,
                user_agent=user_agent,
                now=now,
                action_taken="negada",
            )
        await db.commit()
    except SQLAlchemyError:
        logger.exception(
            "Falha ao registrar a tentativa de uso da chave revogada %s.", api_key.key_prefix
        )


async def count_tracked_origins(db: AsyncSession, api_key_ids: list[UUID]) -> dict[UUID, int]:
    if not api_key_ids:
        return {}
    rows = (
        await db.execute(
            select(ApiKeyUsage.api_key_id, func.count())
            .where(ApiKeyUsage.api_key_id.in_(api_key_ids))
            .group_by(ApiKeyUsage.api_key_id)
        )
    ).all()
    return {row[0]: int(row[1]) for row in rows}
