"""Estado global de segurança: época das sessões e modo de emergência da API."""

from datetime import datetime

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, utc_now

SECURITY_STATE_ID = 1


class SecurityState(Base):
    """Tabela de uma linha só (`id = 1`), alterada pelo script `scripts/kill_switch.py`.

    - `session_epoch`: toda sessão carrega a época em que foi emitida; ao incrementar
      a época, todas as sessões anteriores deixam de valer na requisição seguinte.
    - `maintenance_mode`: `off`, `read_only` (recusa escrita) ou `maintenance` (recusa tudo).
    """

    __tablename__ = "security_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    session_epoch: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    maintenance_mode: Mapped[str] = mapped_column(
        String(16), nullable=False, default="off", server_default="off"
    )
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    updated_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )
