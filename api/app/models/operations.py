"""Modelos operacionais: quadro de tarefas da equipe e horas de extensão."""

import enum
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    Column,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Numeric,
    String,
    Table,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.edition import Edition
from app.models.user import User


class TaskCategory(enum.StrEnum):
    AULAS_EMENTAS = "aulas_ementas"
    AVALIACOES = "avaliacoes"
    CAPTACAO_DIVULGACAO = "captacao_divulgacao"
    ADMINISTRATIVO_CIE = "administrativo_cie"
    TECH_PLATAFORMA = "tech_plataforma"
    ACOMPANHAMENTO = "acompanhamento"


class TaskStatus(enum.StrEnum):
    A_FAZER = "a_fazer"
    EM_ANDAMENTO = "em_andamento"
    REVISAO = "revisao"
    CONCLUIDO = "concluido"


class TaskPriority(enum.StrEnum):
    BAIXA = "baixa"
    MEDIA = "media"
    ALTA = "alta"


class ExtensionActivityCategory(enum.StrEnum):
    AULA = "aula"
    MONITORIA = "monitoria"
    PREPARACAO = "preparacao"
    REUNIAO = "reuniao"
    ADMINISTRATIVO = "administrativo"
    DIVULGACAO = "divulgacao"
    TECH = "tech"
    ACOMPANHAMENTO = "acompanhamento"


def _string_enum(enum_cls: type[enum.StrEnum]) -> Enum:
    return Enum(
        enum_cls,
        values_callable=lambda cls: [member.value for member in cls],
        native_enum=False,
        length=32,
        create_constraint=True,
    )


task_assignees = Table(
    "task_assignees",
    Base.metadata,
    Column("task_id", Uuid, ForeignKey("tasks.id", ondelete="CASCADE"), primary_key=True),
    Column("user_id", Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
)


class TeamTask(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "tasks"

    edition_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("editions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    category: Mapped[TaskCategory] = mapped_column(
        _string_enum(TaskCategory), nullable=False, index=True
    )
    status: Mapped[TaskStatus] = mapped_column(
        _string_enum(TaskStatus),
        nullable=False,
        default=TaskStatus.A_FAZER,
        index=True,
    )
    priority: Mapped[TaskPriority] = mapped_column(
        _string_enum(TaskPriority), nullable=False, default=TaskPriority.MEDIA
    )
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    external_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    assignees: Mapped[list[User]] = relationship(
        User, secondary=task_assignees, lazy="selectin"
    )
    created_by: Mapped[User | None] = relationship(User, foreign_keys=[created_by_id])
    edition: Mapped[Edition] = relationship(Edition)
    hour_logs: Mapped[list["ExtensionHourLog"]] = relationship(
        back_populates="task", passive_deletes=True
    )


class ExtensionHourLog(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "extension_hours"

    edition_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("editions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    member_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    task_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True, index=True
    )
    category: Mapped[ExtensionActivityCategory] = mapped_column(
        _string_enum(ExtensionActivityCategory), nullable=False, index=True
    )
    hours: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    activity_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    recorded_by_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    member: Mapped[User] = relationship(User, foreign_keys=[member_id])
    recorded_by: Mapped[User | None] = relationship(User, foreign_keys=[recorded_by_id])
    task: Mapped[TeamTask | None] = relationship(back_populates="hour_logs")
    edition: Mapped[Edition] = relationship(Edition)
