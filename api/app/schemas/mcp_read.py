from uuid import UUID

from app.schemas.analytics import AttendanceSessionPoint, GradeDistributionPanel
from app.schemas.common import StrictSchema


class McpCourseItem(StrictSchema):
    id: UUID
    slug: str
    name: str
    modality: str
    capacity: int
    is_active: bool
    enrolled_count: int
    sessions_held: int
    assessments_count: int


class McpCoursesResponse(StrictSchema):
    edition_id: UUID
    edition_code: str
    edition_title: str
    courses: list[McpCourseItem]


class McpAnonymizedAttendanceAlert(StrictSchema):
    student_ref: str
    course_id: UUID
    course_slug: str
    course_name: str
    modality: str
    total_sessions: int
    present_count: int
    justified_count: int
    absent_count: int
    frequency_pct: float
    dropout_alert: bool


class McpCourseAttendanceSummaryResponse(StrictSchema):
    course_id: UUID
    course_slug: str
    course_name: str
    modality: str
    threshold_pct: float = 75.0
    enrolled_count: int
    sessions_held: int
    attendance_rate_pct: float
    eligible_count: int
    dropout_alert_count: int
    by_session: list[AttendanceSessionPoint]
    alerts: list[McpAnonymizedAttendanceAlert]


class McpAssessmentSummaryItem(StrictSchema):
    id: UUID
    title: str
    kind: str
    weight: float
    max_score: float
    graded_count: int
    average_score: float | None


class McpCourseGradesSummaryResponse(StrictSchema):
    course_id: UUID
    course_slug: str
    course_name: str
    modality: str
    grades: GradeDistributionPanel
    assessments: list[McpAssessmentSummaryItem]


class McpDropoutAlertsResponse(StrictSchema):
    edition_code: str
    total_alerts: int
    courses_affected: int
    alerts: list[McpAnonymizedAttendanceAlert]


class McpCourseEligibilityBreakdown(StrictSchema):
    course_id: UUID
    course_slug: str
    course_name: str
    modality: str
    enrolled_count: int
    eligible_count: int
    pending_count: int
    eligibility_pct: float


class McpEligibilityRefItem(StrictSchema):
    student_ref: str
    course_id: UUID
    course_name: str
    frequency_pct: float
    weighted_average: float | None


class McpCertificateEligibilityResponse(StrictSchema):
    edition_code: str
    threshold_pct: float = 75.0
    total_enrolled: int
    eligible_count: int
    pending_count: int
    by_course: list[McpCourseEligibilityBreakdown]
    eligible_refs: list[McpEligibilityRefItem]
    pending_refs: list[McpEligibilityRefItem]
