from datetime import date, datetime
from typing import Any
from uuid import UUID

from app.schemas.common import StrictSchema

# Menor grupo de alunos para o qual médias, medianas, desvios, faixas de notas e
# recortes demográficos são divulgados. Abaixo disso a estatística é a própria nota (ou
# o próprio perfil) de uma ou poucas pessoas, e comparar respostas antes e depois de
# um lançamento revelaria dados individuais.
MIN_GROUP_SIZE = 5


class DashboardEditionOption(StrictSchema):
    id: UUID
    code: str
    title: str
    status: str


class DashboardCourseOption(StrictSchema):
    id: UUID
    slug: str
    name: str
    modality: str


class DashboardKpis(StrictSchema):
    total_applicants: int
    total_convoked: int
    total_enrolled: int
    total_dropouts_explicit: int
    eligible_certificate_count: int
    dropout_alert_count: int
    attendance_rate_pct: float
    grade_average: float | None
    grade_median: float | None
    grade_stddev: float | None
    total_extension_hours: float
    tasks_open: int
    tasks_completed: int
    tasks_overdue: int


class GradeBucket(StrictSchema):
    label: str
    min_inclusive: float
    max_inclusive: float
    count: int
    pct: float


class GradeDistributionPanel(StrictSchema):
    sample_size: int
    mean: float | None
    median: float | None
    stddev: float | None
    u_shape_alert: bool
    buckets: list[GradeBucket]
    # Verdadeiro quando há notas, mas menos de MIN_GROUP_SIZE alunos: média, mediana,
    # desvio e faixas não são divulgados (ficam nulos e a lista de faixas, vazia).
    suppressed: bool = False


class AttendanceSessionPoint(StrictSchema):
    session_date: date
    course_id: UUID
    course_slug: str
    course_name: str
    present_count: int
    justified_count: int
    absent_count: int
    total_records: int
    attendance_pct: float


class CourseAttendanceBreakdown(StrictSchema):
    course_id: UUID
    course_slug: str
    course_name: str
    modality: str
    enrolled_count: int
    sessions_held: int
    attendance_rate_pct: float
    eligible_count: int
    dropout_alert_count: int


class AttendanceEvolutionPanel(StrictSchema):
    threshold_pct: float = 75.0
    sessions_held: int
    eligible_count: int
    dropout_alert_count: int
    by_session: list[AttendanceSessionPoint]
    by_course: list[CourseAttendanceBreakdown]


class FunnelStage(StrictSchema):
    key: str
    label: str
    count: int
    pct_of_applicants: float


class DemographicSlice(StrictSchema):
    key: str
    label: str
    count: int
    pct: float


class FunnelAndDemographicsPanel(StrictSchema):
    stages: list[FunnelStage]
    school_type: list[DemographicSlice]
    grade_level: list[DemographicSlice]
    entry_type: list[DemographicSlice]
    # Verdadeiro quando o recorte tem inscritos, mas menos de MIN_GROUP_SIZE: os
    # recortes demográficos não são divulgados (listas vazias). As etapas do funil,
    # que são só contagens, continuam.
    demographics_suppressed: bool = False


class ExtensionMemberHoursItem(StrictSchema):
    member_user_id: UUID
    member_name: str
    role: str
    is_active: bool
    total_hours: float
    logs_count: int


class ExtensionCategoryHoursItem(StrictSchema):
    category: str
    label: str
    total_hours: float
    pct: float
    logs_count: int


class ExtensionHoursPanel(StrictSchema):
    total_hours: float
    total_logs: int
    active_members_count: int
    by_member: list[ExtensionMemberHoursItem]
    by_category: list[ExtensionCategoryHoursItem]


class EditionComparisonItem(StrictSchema):
    edition_id: UUID
    code: str
    title: str
    status: str
    applicants_count: int
    enrolled_count: int
    eligible_count: int
    retention_pct: float
    avg_grade: float | None
    total_extension_hours: float


class DashboardAnalyticsResponse(StrictSchema):
    edition: DashboardEditionOption
    editions: list[DashboardEditionOption]
    courses: list[DashboardCourseOption]
    selected_course_id: UUID | None
    selected_modality: str | None
    kpis: DashboardKpis
    grades: GradeDistributionPanel
    attendance: AttendanceEvolutionPanel
    funnel: FunnelAndDemographicsPanel
    extension_hours: ExtensionHoursPanel
    editions_comparison: list[EditionComparisonItem]


class AuditLogPublic(StrictSchema):
    id: UUID
    actor_id: UUID | None
    actor_name: str | None
    actor_email: str | None
    actor_role: str | None
    channel: str
    action: str
    target: str | None
    metadata_json: dict[str, Any]
    created_at: datetime


class AuditLogsListResponse(StrictSchema):
    items: list[AuditLogPublic]
    total: int
    limit: int
    offset: int
    available_channels: list[str]
    available_actions: list[str]
