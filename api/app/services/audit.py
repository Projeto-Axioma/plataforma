from contextvars import ContextVar, Token
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog

_audit_channel: ContextVar[str] = ContextVar("axioma_audit_channel", default="web")


def get_audit_channel() -> str:
    return _audit_channel.get()


def set_audit_channel(channel: str) -> None:
    _audit_channel.set(channel)


def reset_audit_channel(channel: str = "web") -> Token[str]:
    return _audit_channel.set(channel)


def restore_audit_channel(token: Token[str]) -> None:
    _audit_channel.reset(token)


async def record_audit(
    db: AsyncSession,
    *,
    actor_id: UUID | None,
    action: str,
    target: str | None = None,
    metadata: dict[str, Any] | None = None,
    channel: str | None = None,
) -> None:
    """Registra evento na trilha de auditoria dentro da transação atual."""
    entry = AuditLog(
        actor_id=actor_id,
        channel=channel if channel is not None else get_audit_channel(),
        action=action,
        target=target,
        metadata_json=metadata or {},
    )
    db.add(entry)
