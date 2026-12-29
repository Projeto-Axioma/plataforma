import enum
from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    false,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


def _str_enum(enum_cls: type[enum.StrEnum], *, length: int = 32) -> Enum:
    return Enum(
        enum_cls,
        name=enum_cls.__name__.lower(),
        values_callable=lambda cls: [member.value for member in cls],
        native_enum=False,
        length=length,
        create_constraint=True,
    )


class CourseModality(enum.StrEnum):
    MINICURSO = "minicurso"
    EXTENSIVO = "extensivo"


class SchoolType(enum.StrEnum):
    PUBLICA = "publica"
    PRIVADA = "privada"


class GradeLevel(enum.StrEnum):
    EF_8 = "8_ef"
    EF_9 = "9_ef"
    EM_1 = "1_em"
    EM_2 = "2_em"
    EM_3 = "3_em"


class ApplicationStatus(enum.StrEnum):
    INSCRITO = "inscrito"
    CONVOCADO = "convocado"
    LISTA_ESPERA = "lista_espera"
    NAO_SELECIONADO = "nao_selecionado"
    MATRICULADO = "matriculado"
    DESISTENTE = "desistente"


class ExamAttemptStatus(enum.StrEnum):
    EM_ANDAMENTO = "em_andamento"
    ENVIADA = "enviada"
    CORRIGIDA = "corrigida"


class EnrollmentDocType(enum.StrEnum):
    IDENTIDADE = "identidade"
    COMPROVANTE_ESCOLAR = "comprovante_escolar"
    TERMO_ACEITE = "termo_aceite"


class DocumentReviewStatus(enum.StrEnum):
    PENDENTE = "pendente"
    APROVADO = "aprovado"
    PENDENCIA_CORRECAO = "pendencia_correcao"
    RECUSADO = "recusado"


class Course(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "courses"
    __table_args__ = (
        UniqueConstraint("edition_id", "slug", name="uq_courses_edition_slug"),
    )

    edition_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("editions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    modality: Mapped[CourseModality] = mapped_column(
        _str_enum(CourseModality, length=24),
        nullable=False,
    )
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    github_path: Mapped[str | None] = mapped_column(String(240), nullable=True)
    sheets_spreadsheet_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    sheets_tab_name: Mapped[str | None] = mapped_column(
        String(80), nullable=True, default="Axioma"
    )
    last_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class Application(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("edition_id", "user_id", name="uq_applications_edition_user"),
    )

    edition_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("editions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    modality: Mapped[CourseModality] = mapped_column(
        _str_enum(CourseModality, length=24),
        nullable=False,
    )
    is_returning_student: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    # Reingresso conferido no servidor: True quando há matrícula em outra edição, False
    # quando não há (a equipe confere à mão) e None para quem não pediu reingresso.
    returning_verified: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    first_choice_course_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("courses.id", ondelete="SET NULL"),
        nullable=True,
    )
    second_choice_course_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("courses.id", ondelete="SET NULL"),
        nullable=True,
    )
    assigned_course_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("courses.id", ondelete="SET NULL"),
        nullable=True,
    )
    # "Cursar as duas opções simultaneamente" (Regulamento, seção 3.2): depende da
    # compatibilidade de horários dos cursos longos, sem garantia de que exista.
    wants_both_courses: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    # Segundo curso longo, para quem ganhou vaga nas duas opções (seção 3.4, item 3)
    # ou para o reingressante convocado em dois cursos longos (seção 3.7).
    assigned_second_course_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("courses.id", ondelete="SET NULL"),
        nullable=True,
    )
    school_name: Mapped[str] = mapped_column(String(180), nullable=False)
    school_type: Mapped[SchoolType] = mapped_column(
        _str_enum(SchoolType, length=24),
        nullable=False,
    )
    grade_level: Mapped[GradeLevel] = mapped_column(
        _str_enum(GradeLevel, length=16),
        nullable=False,
    )
    birth_date: Mapped[date] = mapped_column(Date, nullable=False)
    # Onde o candidato mora, para saber de onde vêm os alunos (só em totais), e as
    # perguntas que vieram do formulário de 2026: disponibilidade, indicação de parceiro
    # e conquistas. Inscrições anteriores à migração 0013 ficam com nulo.
    city: Mapped[str | None] = mapped_column(String(80), nullable=True)
    neighborhood: Mapped[str | None] = mapped_column(String(120), nullable=True)
    available_saturdays: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    partner_institution: Mapped[str | None] = mapped_column(String(180), nullable=True)
    achievements: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    guardian_name: Mapped[str | None] = mapped_column(String(180), nullable=True)
    guardian_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    previous_edition_note: Mapped[str | None] = mapped_column(String(240), nullable=True)
    status: Mapped[ApplicationStatus] = mapped_column(
        _str_enum(ApplicationStatus, length=32),
        nullable=False,
        default=ApplicationStatus.INSCRITO,
        index=True,
    )
    exam_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    ranking_position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    admin_notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # Declarações da inscrição (Regulamento, seções 3.2 e 7): o momento em que o candidato
    # declarou ter lido e concordado com o Regulamento e a Chamada e, se menor de 18 anos,
    # em que declarou que o responsável legal está ciente e de acordo. Inscrições
    # anteriores à migração 0011 ficam com nulo.
    regulation_accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    guardian_consent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Nota média no certificado é opcional e depende de pedido do aluno (Regulamento,
    # seção 5): inscrições novas nascem sem ela. Registros antigos não mudam.
    include_cr_in_certificate: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )

    exam_attempt: Mapped["ExamAttempt | None"] = relationship(
        back_populates="application",
        cascade="all, delete-orphan",
        uselist=False,
    )
    documents: Mapped[list["EnrollmentDocument"]] = relationship(
        back_populates="application",
        cascade="all, delete-orphan",
    )


class ExamQuestion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "exam_questions"

    edition_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("editions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    options_json: Mapped[dict[str, Any]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
    )
    correct_option: Mapped[str] = mapped_column(String(1), nullable=False)
    points: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    is_annulled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Padrão seguro: a questão nasce rascunho, inclusive se criada fora da API.
    is_published: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )


class ExamAttempt(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "exam_attempts"

    application_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    edition_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("editions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[ExamAttemptStatus] = mapped_column(
        _str_enum(ExamAttemptStatus, length=24),
        nullable=False,
        default=ExamAttemptStatus.EM_ANDAMENTO,
    )
    score: Mapped[float | None] = mapped_column(Float, nullable=True)

    application: Mapped[Application] = relationship(back_populates="exam_attempt")
    answers: Mapped[list["ExamAnswer"]] = relationship(
        back_populates="attempt",
        cascade="all, delete-orphan",
    )


class ExamAnswer(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "exam_answers"
    __table_args__ = (
        UniqueConstraint(
            "attempt_id", "question_id", name="uq_exam_answers_attempt_question"
        ),
    )

    attempt_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("exam_attempts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("exam_questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    selected_option: Mapped[str] = mapped_column(String(1), nullable=False)
    is_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    points_awarded: Mapped[float | None] = mapped_column(Float, nullable=True)

    attempt: Mapped[ExamAttempt] = relationship(back_populates="answers")


class EnrollmentDocument(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "enrollment_documents"
    __table_args__ = (
        UniqueConstraint(
            "application_id", "doc_type", name="uq_enrollment_docs_app_type"
        ),
    )

    application_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    doc_type: Mapped[EnrollmentDocType] = mapped_column(
        _str_enum(EnrollmentDocType, length=32),
        nullable=False,
    )
    # Id do arquivo no Drive. Vazio enquanto ele só está em `enrollment_document_files`.
    drive_file_id: Mapped[str] = mapped_column(
        "storage_key", String(120), nullable=False, default=""
    )
    original_filename: Mapped[str] = mapped_column(String(180), nullable=False)
    content_type: Mapped[str] = mapped_column(String(80), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    review_status: Mapped[DocumentReviewStatus] = mapped_column(
        _str_enum(DocumentReviewStatus, length=32),
        nullable=False,
        default=DocumentReviewStatus.PENDENTE,
    )
    review_note: Mapped[str | None] = mapped_column(String(400), nullable=True)
    reviewed_by_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    application: Mapped[Application] = relationship(back_populates="documents")


class EnrollmentDocumentFile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Arquivo que ainda não foi para o Drive; a linha some quando o Drive confirma.

    Um envio novo do mesmo documento troca a linha, e não o conteúdo dela: assim, quem
    estava enviando a versão anterior não dá a nova por enviada.
    """

    __tablename__ = "enrollment_document_files"

    document_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("enrollment_documents.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
