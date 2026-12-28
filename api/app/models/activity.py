import enum
from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    false,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.academic import AssessmentKind
from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.selection import ExamAttemptStatus, _str_enum


class ActivityGrading(enum.StrEnum):
    """Como a atividade vira nota."""

    ACERTOS = "acertos"
    # Cada questão respondida vale os pontos dela, certa ou errada.
    RESPONDIDAS = "respondidas"
    # Só para treinar: não entra na planilha de notas.
    SEM_NOTA = "sem_nota"


class FeedbackMoment(enum.StrEnum):
    """Quando o aluno vê a nota e a correção."""

    AO_ENTREGAR = "ao_entregar"
    APOS_PRAZO = "apos_prazo"
    QUANDO_LIBERAR = "quando_liberar"


class QuestionKind(enum.StrEnum):
    MULTIPLA_ESCOLHA = "multipla_escolha"
    NUMERICA = "numerica"
    # Texto livre: a equipe dá os pontos.
    ABERTA = "aberta"


class Activity(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Lista, teste ou prova que a turma responde pelo site.

    É opcional: o professor que não usa lança as notas à mão. Se vale nota, a atividade
    preenche uma coluna da planilha de notas (`assessments.activity_id`).
    """

    __tablename__ = "activities"

    course_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    kind: Mapped[AssessmentKind] = mapped_column(
        _str_enum(AssessmentKind, length=24), nullable=False
    )
    instructions: Mapped[str] = mapped_column(Text, nullable=False, default="")

    grading: Mapped[ActivityGrading] = mapped_column(
        _str_enum(ActivityGrading, length=24), nullable=False
    )
    weight: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    max_score: Mapped[float] = mapped_column(Float, nullable=False, default=10.0)
    # Depois do prazo, quem não entregou fica com zero (em vez de ficar sem nota).
    missing_counts_zero: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )

    opens_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    time_limit_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    feedback: Mapped[FeedbackMoment] = mapped_column(
        _str_enum(FeedbackMoment, length=24), nullable=False
    )
    feedback_released_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Nulo em rascunho: só a equipe vê.
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # O prazo acabou e as entregas e os zeros já foram para a planilha de notas.
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class ActivityQuestion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "activity_questions"

    activity_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("activities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[QuestionKind] = mapped_column(_str_enum(QuestionKind, length=24), nullable=False)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    # Só em múltipla escolha: o texto de cada alternativa, da A em diante.
    options: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"), nullable=False, default=list
    )
    # A letra certa ou o número, como o professor escreveu ("7/3"). Nulo em questão aberta.
    correct_answer: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # Só em numérica: diferença aceita entre a resposta e o gabarito.
    tolerance: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    # Resolução, que o aluno lê junto com a correção.
    explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    points: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    # Questão anulada dá os pontos a todos.
    is_annulled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )


class ActivityAttempt(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "activity_attempts"
    __table_args__ = (
        UniqueConstraint(
            "activity_id", "student_user_id", "number", name="uq_activity_attempts_number"
        ),
    )

    activity_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("activities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_user_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # "Enviada" enquanto houver questão aberta sem pontos; depois, "corrigida".
    status: Mapped[ExamAttemptStatus] = mapped_column(
        _str_enum(ExamAttemptStatus, length=24),
        nullable=False,
        default=ExamAttemptStatus.EM_ANDAMENTO,
    )
    # Soma dos pontos das questões; nulo até a correção terminar.
    points: Mapped[float | None] = mapped_column(Float, nullable=True)


class ActivityAnswer(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "activity_answers"
    __table_args__ = (
        UniqueConstraint("attempt_id", "question_id", name="uq_activity_answers_question"),
    )

    attempt_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("activity_attempts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("activity_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # A letra, o número ou o texto, como o aluno escreveu.
    value: Mapped[str] = mapped_column(Text, nullable=False)
    # Só em questão aberta: pontos dados pela equipe.
    given_points: Mapped[float | None] = mapped_column(Float, nullable=True)
    comment: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
