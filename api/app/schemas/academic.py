import re
from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import EmailStr, Field, field_validator, model_validator

from app.models.academic import (
    AssessmentKind,
    AttendanceMethod,
    AttendanceStatus,
    MaterialCategory,
    SessionStatus,
)
from app.models.selection import CourseModality
from app.schemas.common import StrictORMResponse, StrictSchema

_SPREADSHEET_URL_RE = re.compile(r"/spreadsheets/d/([A-Za-z0-9_-]+)")
# Identificador de planilha do Google: só letras, números, "_" e "-". Qualquer outro
# caractere (como "/", "?" ou "#") mudaria o caminho da chamada à API do Google.
SPREADSHEET_ID_RE = re.compile(r"[A-Za-z0-9_-]{20,100}")

# Tetos de tamanho das listas e do texto de entrada (INJ-03).
MAX_ATTENDANCE_RECORDS = 500
MAX_GRADE_ITEMS = 500
MAX_GRADE_IMPORT_CHANGES = 2000
MAX_QUESTION_SCORES = 40
MAX_QUESTION_KEY_LENGTH = 32
MAX_CSV_CONTENT_CHARS = 1_000_000


def is_valid_spreadsheet_id(value: str | None) -> bool:
    return bool(value) and SPREADSHEET_ID_RE.fullmatch(value or "") is not None


def _clean_opt_str(value: object) -> object:
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    return value


def _validate_http_url(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    if not stripped:
        return None
    if not (stripped.startswith("https://") or stripped.startswith("http://")):
        raise ValueError("Informe uma URL válida começando com http:// ou https://.")
    return stripped


class AcademicCourseSummary(StrictSchema):
    id: UUID
    edition_id: UUID
    slug: str
    name: str
    modality: CourseModality
    capacity: int
    # Campos de uso interno da equipe: a resposta para o aluno os omite por completo.
    github_path: str | None = None
    sheets_spreadsheet_id: str | None = None
    sheets_tab_name: str | None = None
    last_synced_at: datetime | None = None
    enrolled_count: int
    sessions_count: int
    assessments_count: int
    materials_count: int


class CourseRosterStudent(StrictSchema):
    student_user_id: UUID
    full_name: str
    email: EmailStr
    application_id: UUID
    total_sessions: int
    present_count: int
    justified_count: int
    absent_count: int
    frequency_pct: float
    eligible_certificate: bool
    dropout_alert: bool


class CourseRosterResponse(StrictSchema):
    course: AcademicCourseSummary
    students: list[CourseRosterStudent]


class CourseConfigUpdateRequest(StrictSchema):
    github_path: str | None = Field(default=None, max_length=240)
    sheets_spreadsheet_id: str | None = Field(default=None, max_length=240)
    sheets_tab_name: str | None = Field(default=None, max_length=80)

    @field_validator("github_path", "sheets_tab_name", mode="before")
    @classmethod
    def clean_opt(cls, value: object) -> object:
        return _clean_opt_str(value)

    @field_validator("sheets_spreadsheet_id", mode="before")
    @classmethod
    def extract_spreadsheet_id(cls, value: object) -> object:
        cleaned = _clean_opt_str(value)
        if not isinstance(cleaned, str):
            return cleaned
        match = _SPREADSHEET_URL_RE.search(cleaned)
        if match:
            return match.group(1)
        return cleaned

    @field_validator("sheets_spreadsheet_id")
    @classmethod
    def check_spreadsheet_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not is_valid_spreadsheet_id(value):
            raise ValueError(
                "ID da planilha inválido. Use de 20 a 100 letras, números, '-' ou '_', "
                "ou cole o link completo da planilha do Google Sheets."
            )
        return value


class ClassSessionPublic(StrictORMResponse):
    id: UUID
    course_id: UUID
    session_date: date
    topic: str
    status: SessionStatus
    qr_short_code: str | None
    qr_expires_at: datetime | None
    created_at: datetime


class ClassSessionCreateRequest(StrictSchema):
    session_date: date
    topic: str = Field(min_length=2, max_length=200)

    @field_validator("topic", mode="before")
    @classmethod
    def strip_topic(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class QRSessionOpenRequest(StrictSchema):
    # Validade do QR da aula a partir desta abertura ou renovação. Valores acima de 5
    # minutos ainda são aceitos (clientes antigos mandam 20), mas o servidor os reduz a
    # 5 minutos: a tela da equipe renova o código a cada 30 segundos.
    ttl_minutes: int = Field(default=5, ge=1, le=240)
    # A renovação automática da tela da equipe manda `true`: ela só prorroga um QR que a
    # equipe abriu e ainda não desativou. Depois de "Desativar QR" (ou numa aula sem QR) a
    # resposta é 409 em vez de reabrir o QR. Abrir manualmente continua sendo `false`.
    renew: bool = False


class QRSessionResponse(StrictSchema):
    session_id: UUID
    short_code: str
    expires_at: datetime
    # Segundos até `expires_at` segundo o relógio do servidor: a tela da equipe conta o
    # vencimento a partir daqui, sem comparar `expires_at` com o relógio do computador.
    remaining_seconds: int = Field(default=0, ge=0)
    checkin_url: str
    qr_svg_data_uri: str


class AttendanceRowItem(StrictSchema):
    student_user_id: UUID
    full_name: str
    email: EmailStr
    status: AttendanceStatus | None
    method: AttendanceMethod | None
    note: str | None
    frequency_pct: float
    eligible_certificate: bool
    dropout_alert: bool


class SessionAttendanceResponse(StrictSchema):
    session: ClassSessionPublic
    rows: list[AttendanceRowItem]


class AttendanceBulkItem(StrictSchema):
    student_user_id: UUID
    status: AttendanceStatus
    note: str | None = Field(default=None, max_length=300)

    @field_validator("note", mode="before")
    @classmethod
    def clean_note(cls, value: object) -> object:
        return _clean_opt_str(value)


class AttendanceBulkUpdateRequest(StrictSchema):
    records: list[AttendanceBulkItem] = Field(min_length=1, max_length=MAX_ATTENDANCE_RECORDS)


class SessionCloseResponse(StrictSchema):
    session: ClassSessionPublic
    absentees_marked: int
    dropout_alerts: list[CourseRosterStudent]


class StudentQRCheckinRequest(StrictSchema):
    token: str | None = Field(default=None, max_length=128)
    short_code: str | None = Field(default=None, max_length=16)

    @field_validator("token", "short_code", mode="before")
    @classmethod
    def clean_codes(cls, value: object) -> object:
        return _clean_opt_str(value)

    @model_validator(mode="after")
    def require_token_or_code(self) -> "StudentQRCheckinRequest":
        if not self.token and not self.short_code:
            raise ValueError("Informe o token do QR ou o código curto de 6 caracteres.")
        return self


class StudentAttendanceSessionItem(StrictSchema):
    session_id: UUID
    course_id: UUID
    course_name: str
    session_date: date
    topic: str
    session_status: SessionStatus
    attendance_status: AttendanceStatus | None
    method: AttendanceMethod | None
    note: str | None


class StudentAttendanceCourseSummary(StrictSchema):
    course_id: UUID
    course_name: str
    total_sessions: int
    present_count: int
    justified_count: int
    absent_count: int
    frequency_pct: float
    eligible_certificate: bool
    dropout_alert: bool
    sessions: list[StudentAttendanceSessionItem]


class StudentAttendanceMeResponse(StrictSchema):
    courses: list[StudentAttendanceCourseSummary]


class AssessmentPublic(StrictORMResponse):
    id: UUID
    course_id: UUID
    title: str
    kind: AssessmentKind
    weight: float
    max_score: float
    question_count: int
    due_date: date | None
    answer_key_url: str | None
    answer_key_released: bool
    # Atividade online que preenche a coluna.
    activity_id: UUID | None
    created_at: datetime


class AssessmentCreateRequest(StrictSchema):
    title: str = Field(min_length=2, max_length=140)
    kind: AssessmentKind
    weight: float = Field(default=1.0, gt=0.0, le=20.0)
    max_score: float = Field(default=10.0, gt=0.0, le=100.0)
    question_count: int = Field(default=0, ge=0, le=40)
    due_date: date | None = None
    answer_key_url: str | None = Field(default=None, max_length=500)
    answer_key_released: bool = False

    @field_validator("title", mode="before")
    @classmethod
    def strip_title(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("answer_key_url", mode="before")
    @classmethod
    def check_url(cls, value: object) -> object:
        cleaned = _clean_opt_str(value)
        return _validate_http_url(cleaned if isinstance(cleaned, str) else None)


class AssessmentUpdateRequest(StrictSchema):
    title: str | None = Field(default=None, min_length=2, max_length=140)
    weight: float | None = Field(default=None, gt=0.0, le=20.0)
    max_score: float | None = Field(default=None, gt=0.0, le=100.0)
    question_count: int | None = Field(default=None, ge=0, le=40)
    due_date: date | None = None
    answer_key_url: str | None = Field(default=None, max_length=500)
    answer_key_released: bool | None = None

    @field_validator("title", mode="before")
    @classmethod
    def strip_title(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("answer_key_url", mode="before")
    @classmethod
    def check_url(cls, value: object) -> object:
        cleaned = _clean_opt_str(value)
        return _validate_http_url(cleaned if isinstance(cleaned, str) else None)


class GradeEntryPublic(StrictSchema):
    assessment_id: UUID
    student_user_id: UUID
    score: float
    question_scores_json: dict[str, float]
    feedback: str | None
    updated_at: datetime


class GradebookStudentRow(StrictSchema):
    student_user_id: UUID
    full_name: str
    email: EmailStr
    weighted_average: float | None
    grades: dict[str, GradeEntryPublic]


class CourseGradebookResponse(StrictSchema):
    course: AcademicCourseSummary
    assessments: list[AssessmentPublic]
    students: list[GradebookStudentRow]


class GradeUpsertItem(StrictSchema):
    student_user_id: UUID
    score: float | None = None
    question_scores_json: dict[str, float] = Field(
        default_factory=dict, max_length=MAX_QUESTION_SCORES
    )
    feedback: str | None = Field(default=None, max_length=400)

    @field_validator("feedback", mode="before")
    @classmethod
    def clean_feedback(cls, value: object) -> object:
        return _clean_opt_str(value)

    # `NaN` e `Infinity` não são barrados aqui de propósito: o erro de validação do FastAPI
    # devolveria o valor recebido e o JSON da resposta falharia (500). `resolve_grade_score`
    # recusa valores não finitos com 400 e mensagem em português.
    @field_validator("question_scores_json")
    @classmethod
    def check_question_keys(cls, value: dict[str, float]) -> dict[str, float]:
        for key in value:
            if not key or len(key) > MAX_QUESTION_KEY_LENGTH:
                raise ValueError(
                    f"O nome de cada questão deve ter de 1 a {MAX_QUESTION_KEY_LENGTH} caracteres."
                )
        return value


class GradeBulkUpdateRequest(StrictSchema):
    grades: list[GradeUpsertItem] = Field(min_length=1, max_length=MAX_GRADE_ITEMS)


class StudentAssessmentGradeItem(StrictSchema):
    assessment_id: UUID
    title: str
    kind: AssessmentKind
    weight: float
    max_score: float
    question_count: int
    due_date: date | None
    answer_key_released: bool
    answer_key_url: str | None
    score: float | None
    question_scores_json: dict[str, float]
    feedback: str | None
    # Atividade online publicada, e se a nota dela ainda não foi liberada para o aluno.
    activity_id: UUID | None
    score_withheld: bool


class StudentCourseGradesResponse(StrictSchema):
    course_id: UUID
    course_name: str
    modality: CourseModality
    weighted_average: float | None
    frequency_pct: float
    eligible_certificate: bool
    assessments: list[StudentAssessmentGradeItem]


class StudentGradesMeResponse(StrictSchema):
    include_cr_in_certificate: bool
    courses: list[StudentCourseGradesResponse]


class CertificatePreferenceRequest(StrictSchema):
    include_cr_in_certificate: bool


class CourseMaterialPublic(StrictORMResponse):
    id: UUID
    course_id: UUID
    title: str
    category: MaterialCategory
    github_path: str | None
    external_url: str
    is_released: bool
    released_at: datetime | None
    created_at: datetime


class CourseMaterialCreateRequest(StrictSchema):
    title: str = Field(min_length=2, max_length=180)
    category: MaterialCategory
    github_path: str | None = Field(default=None, max_length=300)
    external_url: str = Field(min_length=8, max_length=500)
    is_released: bool | None = None

    @field_validator("title", mode="before")
    @classmethod
    def strip_title(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("github_path", mode="before")
    @classmethod
    def clean_gh(cls, value: object) -> object:
        return _clean_opt_str(value)

    @field_validator("external_url", mode="before")
    @classmethod
    def validate_url(cls, value: object) -> object:
        if not isinstance(value, str):
            raise ValueError("URL obrigatória.")
        validated = _validate_http_url(value)
        if not validated:
            raise ValueError("URL obrigatória.")
        return validated


class CourseMaterialUpdateRequest(StrictSchema):
    title: str | None = Field(default=None, min_length=2, max_length=180)
    category: MaterialCategory | None = None
    github_path: str | None = Field(default=None, max_length=300)
    external_url: str | None = Field(default=None, min_length=8, max_length=500)
    is_released: bool | None = None

    @field_validator("title", mode="before")
    @classmethod
    def strip_title(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("github_path", mode="before")
    @classmethod
    def clean_gh(cls, value: object) -> object:
        return _clean_opt_str(value)

    @field_validator("external_url", mode="before")
    @classmethod
    def validate_url(cls, value: object) -> object:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("URL inválida.")
        return _validate_http_url(value)


class SheetsStatusResponse(StrictSchema):
    configured: bool
    service_account_email: str | None


class SheetsPushResponse(StrictSchema):
    rows_written: int
    tab_name: str
    service_account_email: str
    last_synced_at: datetime


class SheetsPullPreviewRequest(StrictSchema):
    source: Literal["google_sheets", "csv"]
    csv_content: str | None = Field(default=None, max_length=MAX_CSV_CONTENT_CHARS)

    @model_validator(mode="after")
    def require_csv_when_source_csv(self) -> "SheetsPullPreviewRequest":
        if self.source == "csv" and (not self.csv_content or not self.csv_content.strip()):
            raise ValueError("Cole ou envie o conteúdo CSV para pré-visualizar.")
        return self


class GradeDiffChangePublic(StrictSchema):
    student_user_id: UUID
    student_email: EmailStr
    student_name: str
    assessment_id: UUID
    assessment_title: str
    old_score: float | None
    new_score: float


class SheetsPullPreviewResponse(StrictSchema):
    changes: list[GradeDiffChangePublic]
    unchanged_count: int
    warnings: list[str]


class GradeImportApplyItem(StrictSchema):
    student_user_id: UUID
    assessment_id: UUID
    # Sem `ge`/`le` aqui: o erro de validação com `NaN` quebraria a resposta (500). O intervalo
    # (0 até a nota máxima da avaliação) e valores não finitos são conferidos em
    # `apply_grades_import_diff`, com 400 e mensagem em português.
    new_score: float


class SheetsPullApplyRequest(StrictSchema):
    changes: list[GradeImportApplyItem] = Field(
        min_length=1, max_length=MAX_GRADE_IMPORT_CHANGES
    )


class SheetsPullApplyResponse(StrictSchema):
    applied_count: int
    last_synced_at: datetime
