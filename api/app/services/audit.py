from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog


async def record_audit(
    db: AsyncSession,
    *,
    actor_id: UUID | None,
    action: str,
    target: str | None = None,
    metadata: dict[str, Any] | None = None,
    channel: str = "web",
) -> None:
    """Registra evento na trilha de auditoria dentro da transação atual."""
    entry = AuditLog(
        actor_id=actor_id,
        channel=channel,
        action=action,
        target=target,
        metadata_json=metadata or {},
    )
    db.add(entry)
