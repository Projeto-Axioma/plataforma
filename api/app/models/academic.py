import enum
from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    false,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.selection import _str_enum


class SessionStatus(enum.StrEnum):
    ABERTA = "aberta"
    ENCERRADA = "encerrada"


class AttendanceStatus(enum.StrEnum):
    PRESENTE = "presente"
    FALTA = "falta"
    JUSTIFICADA = "justificada"


class AttendanceMethod(enum.StrEnum):
    MANUAL = "manual"
    QR = "qr"


class AssessmentKind(enum.StrEnum):
    TESTE = "teste"
    APRESENTACAO = "apresentacao"
    LISTA = "lista"
    PROVA = "prova"
    EXTRA = "extra"


class MaterialCategory(enum.StrEnum):
    NOTA_AULA = "nota_aula"
    EXERCICIO = "exercicio"
    PROVA = "prova"
    GABARITO = "gabarito"
    REFERENCIA = "referencia"


class ClassSession(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "class_sessions"

    course_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    session_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    topic: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[SessionStatus] = mapped_column(
        _str_enum(SessionStatus, length=24),
        nullable=False,
        default=SessionStatus.ABERTA,
    )
    qr_token_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True
    )
    qr_short_code: Mapped[str | None] = mapped_column(String(12), nullable=True)
    qr_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_by_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    records: Mapped[list["AttendanceRecord"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
    )


class AttendanceRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint(
            "session_id", "student_user_id", name="uq_attendance_session_student"
        ),
    )

    session_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("class_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[AttendanceStatus] = mapped_column(
        _str_enum(AttendanceStatus, length=24),
        nullable=False,
    )
    method: Mapped[AttendanceMethod] = mapped_column(
        _str_enum(AttendanceMethod, length=24),
        nullable=False,
        default=AttendanceMethod.MANUAL,
    )
    note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    recorded_by_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    session: Mapped[ClassSession] = relationship(back_populates="records")


class Assessment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "assessments"

    course_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    kind: Mapped[AssessmentKind] = mapped_column(
        _str_enum(AssessmentKind, length=24),
        nullable=False,
    )
    weight: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    max_score: Mapped[float] = mapped_column(Float, nullable=False, default=10.0)
    question_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    answer_key_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    answer_key_released: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    # Atividade online que preenche esta coluna; nulo quando as notas são lançadas à mão.
    activity_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("activities.id", ondelete="SET NULL"), nullable=True, unique=True
    )

    grades: Mapped[list["Grade"]] = relationship(
        back_populates="assessment",
        cascade="all, delete-orphan",
    )


class Grade(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "grades"
    __table_args__ = (
        UniqueConstraint(
            "assessment_id", "student_user_id", name="uq_grades_assessment_student"
        ),
    )

    assessment_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("assessments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    score: Mapped[float] = mapped_column(Float, nullable=False)
    question_scores_json: Mapped[dict[str, Any]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
        default=dict,
    )
    feedback: Mapped[str | None] = mapped_column(String(400), nullable=True)
    # A nota acompanha a atividade online. Vira falso quando alguém a lança ou ajusta à mão.
    from_activity: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    updated_by_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    assessment: Mapped[Assessment] = relationship(back_populates="grades")


class CourseMaterial(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "course_materials"

    course_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    category: Mapped[MaterialCategory] = mapped_column(
        _str_enum(MaterialCategory, length=24),
        nullable=False,
    )
    github_path: Mapped[str | None] = mapped_column(String(300), nullable=True)
    external_url: Mapped[str] = mapped_column(String(500), nullable=False)
    is_released: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    released_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_by_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
