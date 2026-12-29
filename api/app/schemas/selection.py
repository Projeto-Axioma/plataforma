import re
from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import EmailStr, Field, field_validator, model_validator

from app.core.security import ensure_utc
from app.models.selection import (
    ApplicationStatus,
    CourseModality,
    DocumentReviewStatus,
    EnrollmentDocType,
    ExamAttemptStatus,
    GradeLevel,
    SchoolType,
)
from app.models.user import UserRole
from app.schemas.admin import EditionPublic
from app.schemas.common import StrictORMResponse, StrictSchema
from app.schemas.operations import SPREADSHEET_ID_RE, SPREADSHEET_URL_RE

REQUIRED_OPTION_KEYS = ("A", "B", "C", "D", "E")

# O código entra no caminho das chamadas ao Google. O de um drive compartilhado tem 19
# caracteres; o de uma pasta, 33.
_DRIVE_FOLDER_URL_RE = re.compile(r"/folders/([A-Za-z0-9_-]+)")
_DRIVE_FOLDER_ID_RE = re.compile(r"[A-Za-z0-9_-]{15,100}")

# Regulamento do Projeto Axioma: idade mínima na data da inscrição (seção 1).
MIN_APPLICANT_AGE = 12
MAX_APPLICANT_AGE = 35
REGULATION_VERSION = "2027/1 (v1.1)"


def _clean_optional_str(value: object) -> object:
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    return value


def _validate_options_dict(value: dict[str, str]) -> dict[str, str]:
    normalized: dict[str, str] = {}
    for key in REQUIRED_OPTION_KEYS:
        raw = value.get(key) or value.get(key.lower())
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError(f"A alternativa {key} deve estar preenchida.")
        normalized[key] = raw.strip()
    if set(value.keys()) - set(REQUIRED_OPTION_KEYS) - {k.lower() for k in REQUIRED_OPTION_KEYS}:
        raise ValueError("Use apenas as alternativas A, B, C, D e E.")
    return normalized


class CoursePublic(StrictORMResponse):
    id: UUID
    edition_id: UUID
    slug: str
    name: str
    modality: CourseModality
    capacity: int
    is_active: bool


class SelectionEditionPublic(EditionPublic):
    """Edição vista pelas telas de seleção: acrescenta a janela da prova e o resultado."""

    exam_starts_at: datetime | None = None
    exam_ends_at: datetime | None = None
    results_published: bool = False
    # Haverá prova em cada modalidade (seção 3.3)? Nulo enquanto as inscrições estão
    # abertas; a decisão é gravada pelo servidor quando o ADM as encerra.
    minicurso_exam_required: bool | None = None
    extensivo_exam_required: bool | None = None

    @field_validator("exam_starts_at", "exam_ends_at")
    @classmethod
    def as_utc(cls, value: datetime | None) -> datetime | None:
        # O SQLite devolve sem fuso; a API responde sempre em UTC explícito.
        return ensure_utc(value) if value is not None else None


class SelectionCurrentResponse(StrictSchema):
    edition: SelectionEditionPublic
    courses: list[CoursePublic]
    published_questions_count: int
    total_exam_points: float


class ApplicationCreateRequest(StrictSchema):
    modality: CourseModality
    is_returning_student: bool = False
    first_choice_course_id: UUID | None = None
    second_choice_course_id: UUID | None = None
    # Cursos longos: deseja cursar a 1ª e a 2ª opção ao mesmo tempo (seção 3.2).
    wants_both_courses: bool = False
    school_name: str = Field(min_length=2, max_length=180)
    school_type: SchoolType
    grade_level: GradeLevel
    birth_date: date
    # Onde o candidato mora.
    city: str = Field(min_length=2, max_length=80)
    neighborhood: str = Field(min_length=2, max_length=120)
    # Pode ir às aulas aos sábados? A resposta "não" é aceita e fica para a equipe ver.
    available_saturdays: bool
    partner_institution: str | None = Field(default=None, max_length=180)
    achievements: str | None = Field(default=None, max_length=2000)
    guardian_name: str | None = Field(default=None, max_length=180)
    guardian_email: EmailStr | None = None
    previous_edition_note: str | None = Field(default=None, max_length=240)
    # "Li e concordo com o Regulamento e a Chamada": obrigatória para todos.
    accepts_regulation: bool = False
    # Menor de 18 anos: o responsável legal está ciente e de acordo com a inscrição.
    guardian_consent: bool = False

    @field_validator("school_name", mode="before")
    @classmethod
    def strip_school_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("city", "neighborhood", mode="before")
    @classmethod
    def collapse_place_spaces(cls, value: object) -> object:
        return " ".join(value.split()) if isinstance(value, str) else value

    @field_validator(
        "guardian_name",
        "previous_edition_note",
        "partner_institution",
        "achievements",
        mode="before",
    )
    @classmethod
    def clean_optional_texts(cls, value: object) -> object:
        return _clean_optional_str(value)

    @field_validator("guardian_email", mode="before")
    @classmethod
    def normalize_guardian_email(cls, value: object) -> object:
        cleaned = _clean_optional_str(value)
        return cleaned.lower() if isinstance(cleaned, str) else cleaned

    def age_today(self) -> int:
        today = date.today()
        return (
            today.year
            - self.birth_date.year
            - ((today.month, today.day) < (self.birth_date.month, self.birth_date.day))
        )

    def is_minor(self) -> bool:
        return self.age_today() < 18

    @model_validator(mode="after")
    def validate_business_rules(self) -> "ApplicationCreateRequest":
        if self.birth_date > date.today():
            raise ValueError("Data de nascimento não pode estar no futuro.")

        age = self.age_today()
        if age < MIN_APPLICANT_AGE:
            raise ValueError(
                f"A idade mínima para a inscrição é de {MIN_APPLICANT_AGE} anos "
                "na data da inscrição."
            )
        if age > MAX_APPLICANT_AGE:
            raise ValueError("Informe uma data de nascimento compatível com o projeto.")

        if not self.accepts_regulation:
            raise ValueError(
                "Para se inscrever, declare que leu e concorda com o Regulamento e a Chamada."
            )

        if age < 18:
            if not self.guardian_name or len(self.guardian_name) < 2:
                raise ValueError(
                    "Candidatos menores de 18 anos devem informar o nome completo do responsável."
                )
            if not self.guardian_email:
                raise ValueError(
                    "Candidatos menores de 18 anos devem informar o e-mail do responsável."
                )
            if not self.guardian_consent:
                raise ValueError(
                    "Candidatos menores de 18 anos devem declarar que o responsável legal "
                    "está ciente e de acordo com a inscrição."
                )

        if self.wants_both_courses and self.modality != CourseModality.EXTENSIVO:
            raise ValueError(
                "A opção de cursar dois cursos simultaneamente vale só para os cursos longos."
            )

        if self.modality == CourseModality.EXTENSIVO:
            if self.first_choice_course_id is None or self.second_choice_course_id is None:
                raise ValueError(
                    "Nos cursos extensivos, selecione obrigatoriamente 1ª e 2ª opção."
                )
            if self.first_choice_course_id == self.second_choice_course_id:
                raise ValueError(
                    "A 1ª e a 2ª opção do curso longo devem ser diferentes."
                )

        return self


class ApplicationResponse(StrictORMResponse):
    """Inscrição vista pelo próprio candidato.

    `exam_score` e `ranking_position` vêm nulos até o ADM publicar o resultado da edição.
    A anotação interna da equipe (`admin_notes`) nunca vem aqui: só na resposta
    administrativa.
    """

    id: UUID
    edition_id: UUID
    user_id: UUID
    modality: CourseModality
    is_returning_student: bool
    first_choice_course_id: UUID | None
    second_choice_course_id: UUID | None
    assigned_course_id: UUID | None
    wants_both_courses: bool = False
    assigned_second_course_id: UUID | None = None
    first_choice_name: str | None = None
    second_choice_name: str | None = None
    assigned_course_name: str | None = None
    assigned_second_course_name: str | None = None
    school_name: str
    school_type: SchoolType
    grade_level: GradeLevel
    birth_date: date
    # Nulos nas inscrições anteriores à migração 0013.
    city: str | None = None
    neighborhood: str | None = None
    available_saturdays: bool | None = None
    partner_institution: str | None = None
    achievements: str | None = None
    guardian_name: str | None
    guardian_email: EmailStr | None
    previous_edition_note: str | None
    status: ApplicationStatus
    exam_score: float | None
    ranking_position: int | None
    regulation_accepted_at: datetime | None = None
    guardian_consent_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ApplicationMeResponse(StrictSchema):
    application: ApplicationResponse | None = None


class AdminApplicationItemResponse(ApplicationResponse):
    admin_notes: str | None = None
    # Reingresso: True com matrícula encontrada em outra edição, False sem ela
    # ("não verificado": a equipe confere), None quando não é reingresso.
    returning_verified: bool | None = None
    user_name: str
    user_email: EmailStr
    user_role: UserRole
    approved_docs_count: int = 0
    total_docs_count: int = 0


class AdminApplicationsListResponse(StrictSchema):
    total: int
    items: list[AdminApplicationItemResponse] = Field(default_factory=list)


class SupervisorApplicationItemResponse(StrictSchema):
    """Inscrição vista por quem não é ADM (Regulamento, seção 10).

    Sem dados pessoais (data de nascimento, endereço, escola, conquistas, responsável,
    e-mail), sem anotações internas e sem informação de documentos: isso fica só com a
    coordenação (ADM).
    """

    id: UUID
    edition_id: UUID
    modality: CourseModality
    is_returning_student: bool
    returning_verified: bool | None = None
    wants_both_courses: bool = False
    first_choice_course_id: UUID | None
    second_choice_course_id: UUID | None
    assigned_course_id: UUID | None
    assigned_second_course_id: UUID | None = None
    first_choice_name: str | None = None
    second_choice_name: str | None = None
    assigned_course_name: str | None = None
    assigned_second_course_name: str | None = None
    grade_level: GradeLevel
    status: ApplicationStatus
    exam_score: float | None
    ranking_position: int | None
    user_name: str
    user_role: UserRole
    created_at: datetime
    updated_at: datetime


class SupervisorApplicationsListResponse(StrictSchema):
    total: int
    items: list[SupervisorApplicationItemResponse] = Field(default_factory=list)


class AdminEditionUpdateRequest(StrictSchema):
    status: str | None = Field(default=None, min_length=2, max_length=32)
    registration_open: bool | None = None
    exam_open: bool | None = None
    exam_duration_minutes: int | None = Field(default=None, ge=10, le=360)
    # Para apagar um limite da janela, envie o campo com `null`.
    exam_starts_at: datetime | None = None
    exam_ends_at: datetime | None = None

    @field_validator("exam_starts_at", "exam_ends_at")
    @classmethod
    def require_timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.utcoffset() is None:
            raise ValueError(
                "Informe data e hora com fuso horário (por exemplo, 2027-03-10T14:00:00-03:00)."
            )
        return value


class CourseDemandResponse(StrictSchema):
    course_id: UUID
    slug: str
    name: str
    capacity: int
    # Pedidos que o curso teria de atender sem prova: 1ª opção de todos e 2ª opção de
    # quem pediu para cursar as duas.
    demand: int


class ModalityExamRequirementResponse(StrictSchema):
    modality: CourseModality
    applicants: int
    vacancies: int
    # Com as inscrições de agora, haveria prova?
    exam_required_now: bool
    # Decisão gravada ao encerrar as inscrições (nula enquanto estão abertas).
    exam_required: bool | None
    has_attempts: bool
    courses: list[CourseDemandResponse] = Field(default_factory=list)


class ExamRequirementResponse(StrictSchema):
    registration_open: bool
    modalities: list[ModalityExamRequirementResponse]


class ResultsPublicationRequest(StrictSchema):
    published: bool = True


class AdminApplicationUpdateRequest(StrictSchema):
    status: ApplicationStatus | None = None
    assigned_course_id: UUID | None = None
    # Segundo curso longo (dupla matrícula). Para retirar, envie o campo com `null`.
    assigned_second_course_id: UUID | None = None
    admin_notes: str | None = Field(default=None, max_length=500)
    # Correção de onde o aluno mora, quando o que ele escreveu não aparece no mapa.
    city: str | None = Field(default=None, min_length=2, max_length=80)
    neighborhood: str | None = Field(default=None, min_length=2, max_length=120)

    @field_validator("admin_notes", mode="before")
    @classmethod
    def clean_admin_notes(cls, value: object) -> object:
        return _clean_optional_str(value)

    @field_validator("city", "neighborhood", mode="before")
    @classmethod
    def collapse_place_spaces(cls, value: object) -> object:
        return " ".join(value.split()) if isinstance(value, str) else value


class ApplicationsSheetsLinkRequest(StrictSchema):
    # Endereço ou código da planilha; `null` desfaz o vínculo.
    spreadsheet_id: str | None = Field(max_length=240)

    @field_validator("spreadsheet_id", mode="before")
    @classmethod
    def extract_spreadsheet_id(cls, value: object) -> object:
        cleaned = _clean_optional_str(value)
        if not isinstance(cleaned, str):
            return cleaned
        match = SPREADSHEET_URL_RE.search(cleaned)
        return match.group(1) if match else cleaned

    @field_validator("spreadsheet_id")
    @classmethod
    def validate_spreadsheet_id(cls, value: str | None) -> str | None:
        if value is not None and SPREADSHEET_ID_RE.fullmatch(value) is None:
            raise ValueError("Cole o endereço completo da planilha do Google.")
        return value


class DriveLinkResponse(StrictSchema):
    """Vínculo da edição com um arquivo ou uma pasta do Drive (só ADM)."""

    edition_code: str
    configured: bool
    service_account_email: str | None
    url: str | None
    # Preenchido quando o acesso foi conferido agora: `False` se o Google não deixou ver.
    sharing_checked: bool | None = None


class ApplicationsSheetsResponse(DriveLinkResponse):
    tab_name: str
    last_synced_at: datetime | None
    # Preenchido só na resposta de um envio.
    applications_count: int | None = None

    @field_validator("last_synced_at")
    @classmethod
    def synced_at_as_utc(cls, value: datetime | None) -> datetime | None:
        return ensure_utc(value) if value is not None else None


class DocumentsDriveLinkRequest(StrictSchema):
    # Endereço ou código da pasta; `null` desfaz o vínculo.
    folder_id: str | None = Field(max_length=240)

    @field_validator("folder_id", mode="before")
    @classmethod
    def extract_folder_id(cls, value: object) -> object:
        cleaned = _clean_optional_str(value)
        if not isinstance(cleaned, str):
            return cleaned
        match = _DRIVE_FOLDER_URL_RE.search(cleaned)
        return match.group(1) if match else cleaned

    @field_validator("folder_id")
    @classmethod
    def validate_folder_id(cls, value: str | None) -> str | None:
        if value is not None and _DRIVE_FOLDER_ID_RE.fullmatch(value) is None:
            raise ValueError("Cole o endereço completo da pasta do Google Drive.")
        return value


class DocumentsDriveResponse(DriveLinkResponse):
    # Arquivos que ainda esperam no banco de dados.
    waiting_count: int


class RankingRunRequest(StrictSchema):
    """Sem opções: o empate é decidido por sorteio e ninguém é convocado acima das vagas.

    A antiga opção `include_ties_at_cutoff` foi removida de propósito (Regulamento,
    seção 3.3); enviá-la é recusado, para nenhum cliente achar que ela ainda vale.
    """


class RankingRunResponse(StrictSchema):
    convocados_minicurso: int
    convocados_extensivo: int
    lista_espera: int
    course_allocations: dict[str, int]
    # Semente do sorteio de desempate de cada modalidade classificada.
    tiebreak_seeds: dict[str, str] = Field(default_factory=dict)
    # Convocados e matriculados mantidos na vaga ao reexecutar a classificação.
    seat_holders_kept: int = 0
    # Candidatos convocados nas duas opções de curso longo nesta execução.
    double_course_allocations: int = 0
    # Houve prova em cada modalidade (sem prova, todos são convocados diretamente).
    exam_required: dict[str, bool] = Field(default_factory=dict)
    # Tentativas que estavam "em andamento" e foram corrigidas antes de ranquear.
    attempts_finalized: int = 0


class CandidateExamQuestionResponse(StrictORMResponse):
    id: UUID
    order_index: int
    statement: str
    options_json: dict[str, str]
    points: float
    is_annulled: bool


class AdminExamQuestionResponse(CandidateExamQuestionResponse):
    edition_id: UUID
    correct_option: str
    is_published: bool
    created_at: datetime


class AdminExamQuestionUpdateResponse(AdminExamQuestionResponse):
    regraded_attempts: int = 0


class ExamQuestionCreateRequest(StrictSchema):
    order_index: int = Field(ge=1, le=200)
    statement: str = Field(min_length=5, max_length=4000)
    options_json: dict[str, str]
    correct_option: Literal["A", "B", "C", "D", "E"]
    points: float = Field(default=1.0, gt=0.0, le=100.0)
    # Padrão seguro: a questão nasce como rascunho e só entra na prova quando publicada.
    is_published: bool = False

    @field_validator("statement", mode="before")
    @classmethod
    def strip_statement(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("options_json")
    @classmethod
    def validate_options(cls, value: dict[str, str]) -> dict[str, str]:
        return _validate_options_dict(value)


class ExamQuestionUpdateRequest(StrictSchema):
    order_index: int | None = Field(default=None, ge=1, le=200)
    statement: str | None = Field(default=None, min_length=5, max_length=4000)
    options_json: dict[str, str] | None = None
    correct_option: Literal["A", "B", "C", "D", "E"] | None = None
    points: float | None = Field(default=None, gt=0.0, le=100.0)
    is_annulled: bool | None = None
    is_published: bool | None = None

    @field_validator("statement", mode="before")
    @classmethod
    def strip_statement(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("options_json")
    @classmethod
    def validate_options(cls, value: dict[str, str] | None) -> dict[str, str] | None:
        if value is None:
            return None
        return _validate_options_dict(value)


class ExamAnswerPublic(StrictORMResponse):
    question_id: UUID
    selected_option: str
    updated_at: datetime


class ExamAttemptPublic(StrictORMResponse):
    """Tentativa vista pelo candidato; `score` vem nulo até o resultado ser publicado."""

    id: UUID
    application_id: UUID
    edition_id: UUID
    started_at: datetime
    expires_at: datetime
    submitted_at: datetime | None
    status: ExamAttemptStatus
    score: float | None


class ExamAttemptStateResponse(StrictSchema):
    attempt: ExamAttemptPublic | None = None
    questions: list[CandidateExamQuestionResponse] = Field(default_factory=list)
    answers: list[ExamAnswerPublic] = Field(default_factory=list)
    max_score: float = 0.0
    remaining_seconds: int = 0
    results_published: bool = False


class SaveExamAnswerRequest(StrictSchema):
    selected_option: Literal["A", "B", "C", "D", "E"]


class EnrollmentDocumentResponse(StrictORMResponse):
    id: UUID
    application_id: UUID
    doc_type: EnrollmentDocType
    original_filename: str
    content_type: str
    size_bytes: int
    review_status: DocumentReviewStatus
    review_note: str | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class EnrollmentMeResponse(StrictSchema):
    application: ApplicationResponse | None = None
    required_doc_types: list[EnrollmentDocType]
    documents: list[EnrollmentDocumentResponse]


class AdminEnrollmentItemResponse(StrictSchema):
    application: AdminApplicationItemResponse
    documents: list[EnrollmentDocumentResponse]
    ready_to_confirm: bool


class AdminEnrollmentsListResponse(StrictSchema):
    total: int
    items: list[AdminEnrollmentItemResponse] = Field(default_factory=list)


class ReviewDocumentRequest(StrictSchema):
    review_status: Literal["aprovado", "pendencia_correcao", "recusado"]
    review_note: str | None = Field(default=None, max_length=400)

    @field_validator("review_note", mode="before")
    @classmethod
    def clean_note(cls, value: object) -> object:
        return _clean_optional_str(value)

    @model_validator(mode="after")
    def require_note_on_rejection(self) -> "ReviewDocumentRequest":
        if self.review_status in ("pendencia_correcao", "recusado") and not self.review_note:
            raise ValueError(
                "Informe o motivo ou instrução de correção ao sinalizar pendência ou recusa."
            )
        return self
