import csv
import hashlib
import hmac
import io
import statistics
from collections import defaultdict
from datetime import date
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select

from app.api.deps import AppSettings, DbSession, require_roles
from app.api.v1.operations import _EXTENSION_CATEGORY_LABELS, _sanitize_csv_cell
from app.core.config import Settings
from app.models.academic import (
    Assessment,
    AttendanceRecord,
    AttendanceStatus,
    ClassSession,
    Grade,
    SessionStatus,
)
from app.models.audit import AuditLog
from app.models.edition import Edition
from app.models.operations import (
    ExtensionActivityCategory,
    ExtensionHourLog,
    TaskStatus,
    TeamTask,
)
from app.models.selection import (
    Application,
    ApplicationStatus,
    Course,
    CourseModality,
    GradeLevel,
    SchoolType,
)
from app.models.user import User, UserRole
from app.schemas.analytics import (
    MIN_GROUP_SIZE,
    AttendanceEvolutionPanel,
    AttendanceSessionPoint,
    AuditLogPublic,
    AuditLogsListResponse,
    CourseAttendanceBreakdown,
    DashboardAnalyticsResponse,
    DashboardCourseOption,
    DashboardEditionOption,
    DashboardKpis,
    DemographicSlice,
    EditionComparisonItem,
    ExtensionCategoryHoursItem,
    ExtensionHoursPanel,
    ExtensionMemberHoursItem,
    FunnelAndDemographicsPanel,
    FunnelStage,
    GradeBucket,
    GradeDistributionPanel,
)
from app.services.attendance import compute_student_attendance_summary
from app.services.audit import record_audit
from app.services.classes import assigned_courses
from app.services.grades import compute_weighted_average
from app.services.selection_helpers import get_current_edition
from app.services.sheets_sync import safe_filename_part

analytics_router = APIRouter(prefix="/analytics", tags=["analytics"])
audit_router = APIRouter(prefix="/admin/audit-logs", tags=["auditoria"])

AnalyticsReaders = Annotated[User, Depends(require_roles(UserRole.ADM, UserRole.SUPERVISOR))]
AdminOnly = Annotated[User, Depends(require_roles(UserRole.ADM))]

_SCHOOL_TYPE_LABELS: dict[SchoolType, str] = {
    SchoolType.PUBLICA: "Escola pública",
    SchoolType.PRIVADA: "Escola privada",
}

_GRADE_LEVEL_LABELS: dict[GradeLevel, str] = {
    GradeLevel.EF_8: "8º ano EF",
    GradeLevel.EF_9: "9º ano EF",
    GradeLevel.EM_1: "1ª série EM",
    GradeLevel.EM_2: "2ª série EM",
    GradeLevel.EM_3: "3ª série EM",
}

_GRADE_BUCKET_DEFS: tuple[tuple[str, float, float], ...] = (
    ("0–2", 0.0, 2.0),
    ("2–4", 2.0, 4.0),
    ("4–6", 4.0, 6.0),
    ("6–8", 6.0, 8.0),
    ("8–10", 8.0, 10.0),
)


_PSEUDONYM_KEY_LABEL = b"axioma:pseudonimo:v1"


def _pseudonym_digest(settings: Settings, *parts: str) -> bytes:
    """HMAC-SHA-256 com um segredo só do servidor.

    O segredo é derivado de `JWT_SECRET_KEY` com um rótulo fixo, para não criar uma
    variável obrigatória nem reaproveitar a chave de sessão diretamente. Quem conhece os
    identificadores (a lista de integrantes mostra os de usuários) não consegue recalcular
    o pseudônimo sem esse segredo. Trocar `JWT_SECRET_KEY` troca todos os pseudônimos.
    """
    key = hmac.new(
        settings.jwt_secret_key.encode("utf-8"), _PSEUDONYM_KEY_LABEL, hashlib.sha256
    ).digest()
    return hmac.new(key, ":".join(parts).encode("utf-8"), hashlib.sha256).digest()


def student_pseudonym(settings: Settings, course_id: UUID, student_user_id: UUID) -> str:
    """`ALUNO-XXXXXXXX`: estável por aluno e turma, sem relação calculável com o usuário."""
    digest = _pseudonym_digest(settings, "aluno", str(course_id), str(student_user_id))
    return f"ALUNO-{digest.hex()[:8].upper()}"


def member_pseudonym(settings: Settings, member_user_id: UUID) -> tuple[str, UUID]:
    """Nome e identificador substitutos de um integrante da equipe.

    O identificador mantém o formato UUID para o esquema de resposta não mudar.
    """
    digest = _pseudonym_digest(settings, "membro", str(member_user_id))
    return f"MEMBRO-{digest.hex()[:8].upper()}", UUID(bytes=digest[:16])


def is_mcp_channel(request: Request) -> bool:
    """Verdadeiro quando a requisição foi autenticada por chave de API (canal `mcp`)."""
    return getattr(request.state, "auth_channel", None) == "mcp"


def _round_pct(numerator: int | float, denominator: int | float) -> float:
    if denominator <= 0:
        return 0.0
    return round((numerator / denominator) * 100.0, 1)


def _application_matches_course(app: Application, course_id: UUID) -> bool:
    if app.assigned_course_id is not None:
        return course_id in assigned_courses(app)
    return app.first_choice_course_id == course_id or app.second_choice_course_id == course_id


def _build_grade_distribution(scores: list[float]) -> GradeDistributionPanel:
    sample_size = len(scores)
    counts = [0, 0, 0, 0, 0]
    for score in scores:
        if score < 2.0:
            counts[0] += 1
        elif score < 4.0:
            counts[1] += 1
        elif score < 6.0:
            counts[2] += 1
        elif score < 8.0:
            counts[3] += 1
        else:
            counts[4] += 1

    buckets = [
        GradeBucket(
            label=label,
            min_inclusive=min_v,
            max_inclusive=max_v,
            count=counts[idx],
            pct=_round_pct(counts[idx], sample_size),
        )
        for idx, (label, min_v, max_v) in enumerate(_GRADE_BUCKET_DEFS)
    ]

    if sample_size == 0:
        return GradeDistributionPanel(
            sample_size=0,
            mean=None,
            median=None,
            stddev=None,
            u_shape_alert=False,
            buckets=buckets,
        )

    if sample_size < MIN_GROUP_SIZE:
        # Com poucos alunos a média é a própria nota, e as faixas mostram em que
        # intervalo cada um caiu. Só o tamanho da amostra é informado.
        return GradeDistributionPanel(
            sample_size=sample_size,
            mean=None,
            median=None,
            stddev=None,
            u_shape_alert=False,
            buckets=[],
            suppressed=True,
        )

    mean_val = round(statistics.fmean(scores), 2)
    median_val = round(statistics.median(scores), 2)
    stddev_val = round(statistics.pstdev(scores), 2) if sample_size > 1 else 0.0
    u_shape_alert = (
        sample_size >= 4
        and (counts[0] + counts[4]) / sample_size >= 0.5
        and counts[0] >= 1
        and counts[4] >= 1
    )
    return GradeDistributionPanel(
        sample_size=sample_size,
        mean=mean_val,
        median=median_val,
        stddev=stddev_val,
        u_shape_alert=u_shape_alert,
        buckets=buckets,
    )


async def _compute_dashboard_analytics(
    db: DbSession,
    *,
    edition_id: UUID | None = None,
    modality: CourseModality | None = None,
    course_id: UUID | None = None,
    pseudonym_settings: Settings | None = None,
) -> DashboardAnalyticsResponse:
    """Calcula o painel. Com `pseudonym_settings`, os integrantes saem como pseudônimos."""
    editions_desc = list(
        (await db.execute(select(Edition).order_by(Edition.code.desc()))).scalars().all()
    )
    if not editions_desc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Nenhuma edição cadastrada na plataforma.",
        )

    if edition_id is None:
        target_edition = await get_current_edition(db)
    else:
        target_edition = next((e for e in editions_desc if e.id == edition_id), None)
        if target_edition is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Edição não encontrada.",
            )

    all_courses = list(
        (
            await db.execute(
                select(Course).order_by(Course.modality.asc(), Course.slug.asc())
            )
        )
        .scalars()
        .all()
    )
    all_apps = list((await db.execute(select(Application))).scalars().all())
    all_sessions = list(
        (
            await db.execute(
                select(ClassSession).order_by(
                    ClassSession.session_date.asc(), ClassSession.created_at.asc()
                )
            )
        )
        .scalars()
        .all()
    )
    all_att_records = list((await db.execute(select(AttendanceRecord))).scalars().all())
    all_assessments = list((await db.execute(select(Assessment))).scalars().all())
    all_grades = list((await db.execute(select(Grade))).scalars().all())
    all_tasks = list(
        (
            await db.execute(
                select(TeamTask).where(TeamTask.edition_id == target_edition.id)
            )
        )
        .scalars()
        .all()
    )
    all_hours = list((await db.execute(select(ExtensionHourLog))).scalars().all())

    courses_by_edition: dict[UUID, list[Course]] = defaultdict(list)
    for course in all_courses:
        courses_by_edition[course.edition_id].append(course)

    apps_by_edition: dict[UUID, list[Application]] = defaultdict(list)
    for app in all_apps:
        apps_by_edition[app.edition_id].append(app)

    sessions_by_course: dict[UUID, list[ClassSession]] = defaultdict(list)
    for session in all_sessions:
        sessions_by_course[session.course_id].append(session)

    records_by_session: dict[UUID, list[AttendanceRecord]] = defaultdict(list)
    records_by_student_session: dict[tuple[UUID, UUID], AttendanceRecord] = {}
    for rec in all_att_records:
        records_by_session[rec.session_id].append(rec)
        records_by_student_session[(rec.student_user_id, rec.session_id)] = rec

    assessments_by_course: dict[UUID, list[Assessment]] = defaultdict(list)
    course_by_assessment_id: dict[UUID, UUID] = {}
    for assessment in all_assessments:
        assessments_by_course[assessment.course_id].append(assessment)
        course_by_assessment_id[assessment.id] = assessment.course_id

    grades_by_course_student: dict[tuple[UUID, UUID], dict[UUID, Grade]] = defaultdict(dict)
    for grade in all_grades:
        cid = course_by_assessment_id.get(grade.assessment_id)
        if cid is not None:
            grades_by_course_student[(cid, grade.student_user_id)][grade.assessment_id] = grade

    hours_by_edition: dict[UUID, list[ExtensionHourLog]] = defaultdict(list)
    for log in all_hours:
        if log.edition_id is not None:
            hours_by_edition[log.edition_id].append(log)

    edition_courses = courses_by_edition.get(target_edition.id, [])
    if course_id is not None:
        selected_course = next((c for c in edition_courses if c.id == course_id), None)
        if selected_course is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Turma não encontrada nesta edição.",
            )
        if modality is not None and selected_course.modality != modality:
            selected_courses: list[Course] = []
        else:
            selected_courses = [selected_course]
    elif modality is not None:
        selected_courses = [c for c in edition_courses if c.modality == modality]
    else:
        selected_courses = edition_courses

    selected_course_ids = {c.id for c in selected_courses}
    course_options = [
        DashboardCourseOption(
            id=c.id,
            slug=c.slug,
            name=c.name,
            modality=c.modality.value,
        )
        for c in edition_courses
        if modality is None or c.modality == modality
    ]

    edition_apps = apps_by_edition.get(target_edition.id, [])
    filtered_apps = [
        app
        for app in edition_apps
        if (modality is None or app.modality == modality)
        and (course_id is None or _application_matches_course(app, course_id))
    ]

    total_applicants = len(filtered_apps)
    total_convoked = sum(
        1
        for app in filtered_apps
        if app.status in (ApplicationStatus.CONVOCADO, ApplicationStatus.MATRICULADO)
    )
    enrolled_apps = [
        app
        for app in filtered_apps
        if app.status == ApplicationStatus.MATRICULADO
        and selected_course_ids.intersection(assigned_courses(app))
    ]
    total_enrolled = len(enrolled_apps)
    total_dropouts_explicit = sum(
        1 for app in filtered_apps if app.status == ApplicationStatus.DESISTENTE
    )

    enrolled_by_course: dict[UUID, list[Application]] = defaultdict(list)
    for app in enrolled_apps:
        for cid in assigned_courses(app):
            enrolled_by_course[cid].append(app)

    # Alunos, e não matrículas: quem cursa dois cursos longos conta uma vez.
    eligible_students: set[UUID] = set()
    alert_students: set[UUID] = set()
    total_att_numerator = 0
    total_att_denominator = 0
    student_averages: dict[UUID, list[float]] = defaultdict(list)
    by_course_rows: list[CourseAttendanceBreakdown] = []

    for course in selected_courses:
        c_enrolled = enrolled_by_course.get(course.id, [])
        c_sessions = sessions_by_course.get(course.id, [])
        c_assessments = assessments_by_course.get(course.id, [])
        c_eligible = 0
        c_dropout_alert = 0
        c_att_num = 0
        c_att_den = 0

        for app in c_enrolled:
            s_recs = {
                s.id: rec
                for s in c_sessions
                if (rec := records_by_student_session.get((app.user_id, s.id))) is not None
            }
            att = compute_student_attendance_summary(c_sessions, s_recs)
            if att.eligible_certificate:
                eligible_students.add(app.user_id)
                c_eligible += 1
            if att.dropout_alert:
                alert_students.add(app.user_id)
                c_dropout_alert += 1
            c_att_num += att.present_count + att.justified_count
            c_att_den += att.total_sessions

            s_grades = grades_by_course_student.get((course.id, app.user_id), {})
            avg = compute_weighted_average(c_assessments, s_grades)
            if avg is not None:
                student_averages[app.user_id].append(avg)

        total_att_numerator += c_att_num
        total_att_denominator += c_att_den
        c_sessions_held = sum(
            1
            for s in c_sessions
            if s.status == SessionStatus.ENCERRADA or len(records_by_session.get(s.id, [])) > 0
        )
        by_course_rows.append(
            CourseAttendanceBreakdown(
                course_id=course.id,
                course_slug=course.slug,
                course_name=course.name,
                modality=course.modality.value,
                enrolled_count=len(c_enrolled),
                sessions_held=c_sessions_held,
                attendance_rate_pct=_round_pct(c_att_num, c_att_den),
                eligible_count=c_eligible,
                dropout_alert_count=c_dropout_alert,
            )
        )

    eligible_certificate_count = len(eligible_students)
    dropout_alert_count = len(alert_students)
    course_lookup = {c.id: c for c in selected_courses}
    session_points: list[AttendanceSessionPoint] = []
    for session in all_sessions:
        course = course_lookup.get(session.course_id)
        if course is None:
            continue
        recs = records_by_session.get(session.id, [])
        if session.status != SessionStatus.ENCERRADA and not recs:
            continue
        present_cnt = sum(1 for r in recs if r.status == AttendanceStatus.PRESENTE)
        justified_cnt = sum(1 for r in recs if r.status == AttendanceStatus.JUSTIFICADA)
        absent_cnt = sum(1 for r in recs if r.status == AttendanceStatus.FALTA)
        total_recs = len(recs)
        session_points.append(
            AttendanceSessionPoint(
                session_date=session.session_date,
                course_id=course.id,
                course_slug=course.slug,
                course_name=course.name,
                present_count=present_cnt,
                justified_count=justified_cnt,
                absent_count=absent_cnt,
                total_records=total_recs,
                attendance_pct=_round_pct(present_cnt + justified_cnt, total_recs),
            )
        )

    session_points.sort(key=lambda item: (item.session_date, item.course_slug))
    attendance_rate_pct = _round_pct(total_att_numerator, total_att_denominator)
    grades_panel = _build_grade_distribution(
        [statistics.fmean(averages) for averages in student_averages.values()]
    )
    demographics_suppressed = 0 < total_applicants < MIN_GROUP_SIZE

    funnel_panel = FunnelAndDemographicsPanel(
        stages=[
            FunnelStage(
                key="inscritos",
                label="Inscritos",
                count=total_applicants,
                pct_of_applicants=100.0 if total_applicants > 0 else 0.0,
            ),
            FunnelStage(
                key="convocados",
                label="Convocados",
                count=total_convoked,
                pct_of_applicants=_round_pct(total_convoked, total_applicants),
            ),
            FunnelStage(
                key="matriculados",
                label="Matriculados",
                count=total_enrolled,
                pct_of_applicants=_round_pct(total_enrolled, total_applicants),
            ),
            FunnelStage(
                key="frequencia_minima",
                label="Frequência ≥ 75%",
                count=eligible_certificate_count,
                pct_of_applicants=_round_pct(eligible_certificate_count, total_applicants),
            ),
        ],
        school_type=[]
        if demographics_suppressed
        else [
            DemographicSlice(
                key=st.value,
                label=_SCHOOL_TYPE_LABELS[st],
                count=(cnt := sum(1 for app in filtered_apps if app.school_type == st)),
                pct=_round_pct(cnt, total_applicants),
            )
            for st in SchoolType
        ],
        grade_level=[]
        if demographics_suppressed
        else [
            DemographicSlice(
                key=gl.value,
                label=_GRADE_LEVEL_LABELS[gl],
                count=(cnt := sum(1 for app in filtered_apps if app.grade_level == gl)),
                pct=_round_pct(cnt, total_applicants),
            )
            for gl in GradeLevel
        ],
        entry_type=[]
        if demographics_suppressed
        else [
            DemographicSlice(
                key="ingressante",
                label="Ingressantes",
                count=(cnt := sum(1 for app in filtered_apps if not app.is_returning_student)),
                pct=_round_pct(cnt, total_applicants),
            ),
            DemographicSlice(
                key="reingressante",
                label="Reingressantes",
                count=(cnt := sum(1 for app in filtered_apps if app.is_returning_student)),
                pct=_round_pct(cnt, total_applicants),
            ),
        ],
        demographics_suppressed=demographics_suppressed,
    )

    edition_hours = hours_by_edition.get(target_edition.id, [])
    member_ids = sorted({log.member_id for log in edition_hours})
    members_map: dict[UUID, User] = {}
    if member_ids:
        members_map = {
            u.id: u
            for u in (await db.execute(select(User).where(User.id.in_(member_ids))))
            .scalars()
            .all()
        }

    hours_by_member: dict[UUID, float] = defaultdict(float)
    logs_by_member: dict[UUID, int] = defaultdict(int)
    hours_by_category: dict[ExtensionActivityCategory, float] = defaultdict(float)
    logs_by_category: dict[ExtensionActivityCategory, int] = defaultdict(int)
    for log in edition_hours:
        hours_val = float(log.hours)
        hours_by_member[log.member_id] += hours_val
        logs_by_member[log.member_id] += 1
        hours_by_category[log.category] += hours_val
        logs_by_category[log.category] += 1

    total_extension_hours = round(sum(float(log.hours) for log in edition_hours), 2)
    member_items: list[ExtensionMemberHoursItem] = []
    for mid in member_ids:
        user = members_map.get(mid)
        if pseudonym_settings is not None:
            shown_name, shown_id = member_pseudonym(pseudonym_settings, mid)
        else:
            shown_name = user.full_name if user else "Membro removido"
            shown_id = mid
        member_items.append(
            ExtensionMemberHoursItem(
                member_user_id=shown_id,
                member_name=shown_name,
                role=user.role.value if user else UserRole.MEMBRO.value,
                is_active=user.is_active if user else False,
                total_hours=round(hours_by_member[mid], 2),
                logs_count=logs_by_member[mid],
            )
        )
    member_items.sort(key=lambda item: (-item.total_hours, item.member_name.lower()))

    category_items = [
        ExtensionCategoryHoursItem(
            category=cat.value,
            label=_EXTENSION_CATEGORY_LABELS[cat],
            total_hours=(cat_total := round(hours_by_category[cat], 2)),
            pct=_round_pct(cat_total, total_extension_hours),
            logs_count=logs_by_category[cat],
        )
        for cat in ExtensionActivityCategory
    ]
    category_items.sort(key=lambda item: (-item.total_hours, item.label.lower()))

    extension_panel = ExtensionHoursPanel(
        total_hours=total_extension_hours,
        total_logs=len(edition_hours),
        active_members_count=sum(1 for item in member_items if item.is_active),
        by_member=member_items,
        by_category=category_items,
    )

    today = date.today()
    tasks_completed = sum(1 for t in all_tasks if t.status == TaskStatus.CONCLUIDO)
    tasks_open = sum(1 for t in all_tasks if t.status != TaskStatus.CONCLUIDO)
    tasks_overdue = sum(
        1
        for t in all_tasks
        if t.status != TaskStatus.CONCLUIDO and t.due_date is not None and t.due_date < today
    )

    kpis = DashboardKpis(
        total_applicants=total_applicants,
        total_convoked=total_convoked,
        total_enrolled=total_enrolled,
        total_dropouts_explicit=total_dropouts_explicit,
        eligible_certificate_count=eligible_certificate_count,
        dropout_alert_count=dropout_alert_count,
        attendance_rate_pct=attendance_rate_pct,
        grade_average=grades_panel.mean,
        grade_median=grades_panel.median,
        grade_stddev=grades_panel.stddev,
        total_extension_hours=total_extension_hours,
        tasks_open=tasks_open,
        tasks_completed=tasks_completed,
        tasks_overdue=tasks_overdue,
    )

    editions_comparison: list[EditionComparisonItem] = []
    for ed in reversed(editions_desc):
        ed_apps = apps_by_edition.get(ed.id, [])
        ed_course_ids = {c.id for c in courses_by_edition.get(ed.id, [])}
        ed_enrolled = [
            app
            for app in ed_apps
            if app.status == ApplicationStatus.MATRICULADO
            and ed_course_ids.intersection(assigned_courses(app))
        ]
        ed_eligible_students: set[UUID] = set()
        ed_averages: dict[UUID, list[float]] = defaultdict(list)
        for app in ed_enrolled:
            for cid in assigned_courses(app):
                c_sessions = sessions_by_course.get(cid, [])
                s_recs = {
                    s.id: rec
                    for s in c_sessions
                    if (rec := records_by_student_session.get((app.user_id, s.id))) is not None
                }
                if compute_student_attendance_summary(c_sessions, s_recs).eligible_certificate:
                    ed_eligible_students.add(app.user_id)
                s_grades = grades_by_course_student.get((cid, app.user_id), {})
                avg = compute_weighted_average(assessments_by_course.get(cid, []), s_grades)
                if avg is not None:
                    ed_averages[app.user_id].append(avg)

        ed_eligible = len(ed_eligible_students)
        ed_hours = round(
            sum(float(log.hours) for log in hours_by_edition.get(ed.id, [])),
            2,
        )
        editions_comparison.append(
            EditionComparisonItem(
                edition_id=ed.id,
                code=ed.code,
                title=ed.title,
                status=str(ed.status),
                applicants_count=len(ed_apps),
                enrolled_count=len(ed_enrolled),
                eligible_count=ed_eligible,
                retention_pct=_round_pct(ed_eligible, len(ed_enrolled)),
                avg_grade=(
                    round(statistics.fmean(map(statistics.fmean, ed_averages.values())), 2)
                    if len(ed_averages) >= MIN_GROUP_SIZE
                    else None
                ),
                total_extension_hours=ed_hours,
            )
        )

    return DashboardAnalyticsResponse(
        edition=DashboardEditionOption(
            id=target_edition.id,
            code=target_edition.code,
            title=target_edition.title,
            status=str(target_edition.status),
        ),
        editions=[
            DashboardEditionOption(
                id=ed.id,
                code=ed.code,
                title=ed.title,
                status=str(ed.status),
            )
            for ed in editions_desc
        ],
        courses=course_options,
        selected_course_id=course_id,
        selected_modality=modality.value if modality else None,
        kpis=kpis,
        grades=grades_panel,
        attendance=AttendanceEvolutionPanel(
            threshold_pct=75.0,
            sessions_held=len(session_points),
            eligible_count=eligible_certificate_count,
            dropout_alert_count=dropout_alert_count,
            by_session=session_points,
            by_course=by_course_rows,
        ),
        funnel=funnel_panel,
        extension_hours=extension_panel,
        editions_comparison=editions_comparison,
    )


@analytics_router.get("/dashboard", response_model=DashboardAnalyticsResponse)
async def get_dashboard_analytics(
    request: Request,
    db: DbSession,
    settings: AppSettings,
    _reader: AnalyticsReaders,
    edition_id: Annotated[UUID | None, Query()] = None,
    modality: Annotated[CourseModality | None, Query()] = None,
    course_id: Annotated[UUID | None, Query()] = None,
) -> DashboardAnalyticsResponse:
    return await _compute_dashboard_analytics(
        db,
        edition_id=edition_id,
        modality=modality,
        course_id=course_id,
        pseudonym_settings=settings if is_mcp_channel(request) else None,
    )


@analytics_router.get("/report.csv")
async def export_institutional_report_csv(
    request: Request,
    db: DbSession,
    settings: AppSettings,
    actor: AnalyticsReaders,
    edition_id: Annotated[UUID | None, Query()] = None,
    modality: Annotated[CourseModality | None, Query()] = None,
    course_id: Annotated[UUID | None, Query()] = None,
) -> StreamingResponse:
    data = await _compute_dashboard_analytics(
        db,
        edition_id=edition_id,
        modality=modality,
        course_id=course_id,
        pseudonym_settings=settings if is_mcp_channel(request) else None,
    )

    await record_audit(
        db,
        actor_id=actor.id,
        action="analytics.report_csv_exported",
        target=data.edition.code,
        metadata={
            "edition_id": str(data.edition.id),
            "modality": modality.value if modality else None,
            "course_id": str(course_id) if course_id else None,
        },
    )
    await db.commit()

    buffer = io.StringIO()
    buffer.write("\ufeff")
    # Todas as células entre aspas: um `;` dentro do detalhe ou do nome não parte a coluna no
    # Excel em português.
    writer = csv.writer(buffer, quoting=csv.QUOTE_ALL)

    def write_row(cells: list[Any]) -> None:
        writer.writerow([_sanitize_csv_cell(str(c)) for c in cells])

    write_row(["secao", "edicao", "chave", "metrica", "valor", "detalhe"])
    k = data.kpis
    for metric_name, metric_val in [
        ("Inscritos", k.total_applicants),
        ("Convocados", k.total_convoked),
        ("Matriculados", k.total_enrolled),
        ("Desistências explícitas", k.total_dropouts_explicit),
        ("Aptos ao certificado (>=75%)", k.eligible_certificate_count),
        ("Alertas de evasão (<75%)", k.dropout_alert_count),
        ("Frequência média (%)", k.attendance_rate_pct),
        ("Média de notas", k.grade_average if k.grade_average is not None else "-"),
        ("Mediana de notas", k.grade_median if k.grade_median is not None else "-"),
        ("Desvio-padrão notas", k.grade_stddev if k.grade_stddev is not None else "-"),
        ("Polarização em U", "Sim" if data.grades.u_shape_alert else "Não"),
        ("Horas de extensão registradas", k.total_extension_hours),
        ("Tarefas em aberto", k.tasks_open),
        ("Tarefas concluídas", k.tasks_completed),
        ("Tarefas em atraso", k.tasks_overdue),
    ]:
        write_row(["kpis", data.edition.code, metric_name, "valor", metric_val, ""])

    for stage in data.funnel.stages:
        write_row(
            [
                "funil",
                data.edition.code,
                stage.label,
                "contagem",
                stage.count,
                f"{stage.pct_of_applicants}%",
            ]
        )
    if data.grades.suppressed:
        write_row(
            [
                "histograma_notas",
                data.edition.code,
                "-",
                "alunos",
                "-",
                f"oculto: menos de {MIN_GROUP_SIZE} alunos com nota",
            ]
        )
    for bucket in data.grades.buckets:
        write_row(
            [
                "histograma_notas",
                data.edition.code,
                bucket.label,
                "alunos",
                bucket.count,
                f"{bucket.pct}%",
            ]
        )
    for course in data.attendance.by_course:
        detail_txt = (
            f"matriculados={course.enrolled_count};"
            f"elegiveis={course.eligible_count};"
            f"alertas={course.dropout_alert_count}"
        )
        write_row(
            [
                "turmas",
                data.edition.code,
                course.course_name,
                "frequencia_pct",
                course.attendance_rate_pct,
                detail_txt,
            ]
        )
    for cat in data.extension_hours.by_category:
        write_row(
            [
                "horas_categoria",
                data.edition.code,
                cat.label,
                "horas",
                cat.total_hours,
                f"registros={cat.logs_count};{cat.pct}%",
            ]
        )
    for member in data.extension_hours.by_member:
        status_txt = "ativo" if member.is_active else "desativado"
        write_row(
            [
                "horas_equipe",
                data.edition.code,
                member.member_name,
                "horas",
                member.total_hours,
                f"perfil={member.role};status={status_txt};registros={member.logs_count}",
            ]
        )
    for ed_cmp in data.editions_comparison:
        ed_detail = (
            f"inscritos={ed_cmp.applicants_count};"
            f"matriculados={ed_cmp.enrolled_count};"
            f"elegiveis={ed_cmp.eligible_count};"
            f"horas={ed_cmp.total_extension_hours}"
        )
        write_row(
            [
                "comparacao_edicoes",
                ed_cmp.code,
                ed_cmp.title,
                "retencao_pct",
                ed_cmp.retention_pct,
                ed_detail,
            ]
        )

    csv_bytes = buffer.getvalue().encode("utf-8")
    return StreamingResponse(
        iter([csv_bytes]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": (
                'attachment; filename="relatorio-axioma-'
                f'{safe_filename_part(data.edition.code, fallback="edicao")}.csv"'
            ),
            "Cache-Control": "private, no-store",
        },
    )


@audit_router.get("", response_model=AuditLogsListResponse)
async def list_audit_logs(
    db: DbSession,
    _admin: AdminOnly,
    channel: Annotated[str | None, Query()] = None,
    action: Annotated[str | None, Query()] = None,
    actor_id: Annotated[UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AuditLogsListResponse:
    filters: list[Any] = []
    if channel and channel.strip():
        filters.append(AuditLog.channel == channel.strip())
    if action and action.strip():
        filters.append(AuditLog.action.ilike(f"%{action.strip()}%"))
    if actor_id is not None:
        filters.append(AuditLog.actor_id == actor_id)

    total_stmt = select(func.count(AuditLog.id))
    rows_stmt = select(AuditLog).order_by(AuditLog.created_at.desc())
    if filters:
        total_stmt = total_stmt.where(*filters)
        rows_stmt = rows_stmt.where(*filters)

    total = int((await db.execute(total_stmt)).scalar_one() or 0)
    logs = list((await db.execute(rows_stmt.offset(offset).limit(limit))).scalars().all())

    actor_ids = sorted({log.actor_id for log in logs if log.actor_id is not None})
    actors_map: dict[UUID, User] = {}
    if actor_ids:
        actors_map = {
            u.id: u
            for u in (await db.execute(select(User).where(User.id.in_(actor_ids))))
            .scalars()
            .all()
        }

    channels_raw = (
        await db.execute(select(AuditLog.channel).distinct().order_by(AuditLog.channel.asc()))
    ).scalars().all()
    actions_raw = (
        await db.execute(
            select(AuditLog.action).distinct().order_by(AuditLog.action.asc()).limit(200)
        )
    ).scalars().all()

    items = [
        AuditLogPublic(
            id=log.id,
            actor_id=log.actor_id,
            actor_name=actors_map[log.actor_id].full_name
            if log.actor_id in actors_map
            else None,
            actor_email=actors_map[log.actor_id].email
            if log.actor_id in actors_map
            else None,
            actor_role=actors_map[log.actor_id].role.value
            if log.actor_id in actors_map
            else None,
            channel=log.channel,
            action=log.action,
            target=log.target,
            metadata_json=dict(log.metadata_json or {}),
            created_at=log.created_at,
        )
        for log in logs
    ]

    return AuditLogsListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
        available_channels=[c for c in channels_raw if c],
        available_actions=[a for a in actions_raw if a],
    )
