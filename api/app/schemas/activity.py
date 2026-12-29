from datetime import datetime
from string import ascii_uppercase
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, Field, StringConstraints, model_validator

from app.models.academic import AssessmentKind
from app.models.activity import ActivityGrading, FeedbackMoment, QuestionKind
from app.models.selection import ExamAttemptStatus
from app.schemas.common import StrictORMResponse, StrictSchema
from app.services.activities import parse_number

MIN_OPTIONS = 2
MAX_OPTIONS = 6
MAX_QUESTIONS = 60

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=140)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)]
Option = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class ActivityRequest(StrictSchema):
    """Tudo o que o professor define, fora as questões."""

    title: Title
    # Apresentação não se responde pelo site.
    kind: Literal[
        AssessmentKind.LISTA, AssessmentKind.TESTE, AssessmentKind.PROVA, AssessmentKind.EXTRA
    ]
    instructions: LongText = ""
    grading: ActivityGrading
    weight: float = Field(default=1.0, gt=0, le=20)
    max_score: float = Field(default=10.0, gt=0, le=100)
    # Coluna da planilha de notas que já existe. Sem ela, a publicação cria uma.
    column_id: UUID | None = None
    missing_counts_zero: bool = False
    opens_at: AwareDatetime | None = None
    due_at: AwareDatetime | None = None
    time_limit_minutes: int | None = Field(default=None, ge=1, le=600)
    max_attempts: int = Field(default=1, ge=1, le=10)
    feedback: FeedbackMoment = FeedbackMoment.AO_ENTREGAR

    @model_validator(mode="after")
    def check_dates(self) -> Self:
        if self.due_at is None:
            if self.feedback == FeedbackMoment.APOS_PRAZO:
                raise ValueError("Para mostrar a correção depois do prazo, defina o prazo.")
            if self.missing_counts_zero:
                raise ValueError("Para dar zero a quem não entregar, defina o prazo.")
        elif self.opens_at is not None and self.opens_at >= self.due_at:
            raise ValueError("O prazo precisa ser depois da abertura.")
        return self


class QuestionRequest(StrictSchema):
    kind: QuestionKind
    statement: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
    ]
    options: list[Option] = Field(default_factory=list, max_length=MAX_OPTIONS)
    correct_answer: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=40)] | None
    ) = None
    tolerance: float = Field(default=0.0, ge=0, le=1_000_000)
    explanation: LongText = ""
    points: float = Field(default=1.0, gt=0, le=100)
    is_annulled: bool = False

    @model_validator(mode="after")
    def check_answer_key(self) -> Self:
        if self.kind == QuestionKind.MULTIPLA_ESCOLHA:
            if len(self.options) < MIN_OPTIONS:
                raise ValueError("Escreva pelo menos duas alternativas.")
            if self.correct_answer not in list(ascii_uppercase[: len(self.options)]):
                raise ValueError("Marque a alternativa correta.")
        elif self.options:
            raise ValueError("Só a múltipla escolha tem alternativas.")
        if self.kind == QuestionKind.NUMERICA and parse_number(self.correct_answer or "") is None:
            raise ValueError("A resposta certa precisa ser um número, como 3,5 ou 7/3.")
        if self.kind == QuestionKind.ABERTA and self.correct_answer:
            raise ValueError("Questão aberta não tem resposta certa: a equipe corrige.")
        return self


class QuestionOrderRequest(StrictSchema):
    question_ids: list[UUID] = Field(max_length=MAX_QUESTIONS)


class FeedbackReleaseRequest(StrictSchema):
    released: bool


class ReviewItem(StrictSchema):
    question_id: UUID
    # Só em questão aberta. Nulo deixa a questão à espera de correção.
    points: float | None = Field(default=None, ge=0, le=100)
    comment: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""


class ReviewRequest(StrictSchema):
    answers: list[ReviewItem] = Field(max_length=MAX_QUESTIONS)


class AnswerRequest(StrictSchema):
    # Vazio apaga a resposta.
    value: Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)]


# --- Equipe -----------------------------------------------------------------------------


class GradeColumn(StrictSchema):
    """Coluna da planilha de notas da turma."""

    id: UUID
    title: str
    kind: AssessmentKind
    weight: float
    max_score: float
    activity_id: UUID | None
    has_grades: bool


class StaffActivityItem(StrictSchema):
    id: UUID
    title: str
    kind: AssessmentKind
    grading: ActivityGrading
    published: bool
    opens_at: datetime | None
    due_at: datetime | None
    closed: bool
    question_count: int
    students_delivered: int
    # Entregas com questão aberta sem correção.
    waiting_review: int


class CourseActivitiesResponse(StrictSchema):
    course_id: UUID
    course_name: str
    enrolled_count: int
    activities: list[StaffActivityItem]


class StaffQuestion(StrictORMResponse):
    id: UUID
    kind: QuestionKind
    statement: str
    options: list[str]
    correct_answer: str | None
    tolerance: float
    explanation: str
    points: float
    is_annulled: bool


class StaffActivityDetail(StrictSchema):
    id: UUID
    course_id: UUID
    course_name: str
    title: str
    kind: AssessmentKind
    instructions: str
    grading: ActivityGrading
    weight: float
    max_score: float
    column_id: UUID | None
    missing_counts_zero: bool
    opens_at: datetime | None
    due_at: datetime | None
    time_limit_minutes: int | None
    max_attempts: int
    feedback: FeedbackMoment
    feedback_released: bool
    published: bool
    closed: bool
    # A turma já começou a responder: as questões não entram, saem nem mudam de ordem.
    has_attempts: bool
    questions: list[StaffQuestion]
    # Todas as colunas da turma, para escolher uma vazia e ver quanto a atividade pesa.
    columns: list[GradeColumn]


class AttemptSummary(StrictORMResponse):
    id: UUID
    number: int
    status: ExamAttemptStatus
    submitted_at: datetime | None
    points: float | None


class StudentResult(StrictSchema):
    student_user_id: UUID
    full_name: str
    attempts: list[AttemptSummary]
    # Nota na planilha, e se alguém a lançou ou ajustou à mão.
    score: float | None
    adjusted: bool


class QuestionStats(StrictSchema):
    question_id: UUID
    answered: int
    # Nulo em questão aberta.
    correct: int | None


class ActivityResultsResponse(StrictSchema):
    total_points: float
    delivered: int
    students: list[StudentResult]
    questions: list[QuestionStats]


class ReviewedAnswer(StrictSchema):
    question_id: UUID
    value: str | None
    points: float | None
    correct: bool | None
    given_points: float | None
    comment: str


class AttemptReviewResponse(StrictSchema):
    attempt: AttemptSummary
    student_name: str
    answers: list[ReviewedAnswer]


# --- Aluno ------------------------------------------------------------------------------


class StudentActivityItem(StrictSchema):
    id: UUID
    course_id: UUID
    course_name: str
    title: str
    kind: AssessmentKind
    grading: ActivityGrading
    # Nulos quando não vale nota.
    weight: float | None
    max_score: float | None
    phase: Literal["em_breve", "aberta", "encerrada"]
    opens_at: datetime | None
    due_at: datetime | None
    time_limit_minutes: int | None
    max_attempts: int
    attempts_used: int
    in_progress: bool
    question_count: int
    total_points: float
    # Melhor entrega, quando a correção já está liberada e terminada.
    best_points: float | None


class QuestionFeedback(StrictSchema):
    # Nulos enquanto a equipe não corrige a questão aberta.
    points: float | None
    correct: bool | None
    comment: str
    # Só depois que não dá mais para tentar de novo.
    correct_answer: str | None
    explanation: str


class StudentQuestion(StrictSchema):
    id: UUID
    kind: QuestionKind
    statement: str
    options: list[str]
    points: float
    is_annulled: bool
    value: str | None
    feedback: QuestionFeedback | None


class StudentAttempt(StrictSchema):
    number: int
    status: ExamAttemptStatus
    submitted_at: datetime | None
    # Segundos até o fim, pelo relógio do servidor; nulo se não há limite.
    remaining_seconds: int | None
    points: float | None


class StudentActivityState(StrictSchema):
    activity: StudentActivityItem
    instructions: str
    feedback: FeedbackMoment
    feedback_visible: bool
    can_start: bool
    # A tentativa em andamento ou, sem ela, a última entrega.
    attempt: StudentAttempt | None
    questions: list[StudentQuestion]
