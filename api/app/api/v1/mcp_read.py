import statistics
from collections import defaultdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AppSettings, DbSession, require_roles
from app.api.v1.analytics import _build_grade_distribution, _round_pct, student_pseudonym
from app.models.academic import (
    Assessment,
    AttendanceRecord,
    AttendanceStatus,
    ClassSession,
    Grade,
    SessionStatus,
)
from app.models.edition import Edition
from app.models.selection import (
    Application,
    ApplicationStatus,
    Course,
    CourseModality,
)
from app.models.user import User, UserRole
from app.schemas.analytics import MIN_GROUP_SIZE, AttendanceSessionPoint
from app.schemas.mcp_read import (
    McpAnonymizedAttendanceAlert,
    McpAssessmentSummaryItem,
    McpCertificateEligibilityResponse,
    McpCourseAttendanceSummaryResponse,
    McpCourseEligibilityBreakdown,
    McpCourseGradesSummaryResponse,
    McpCourseItem,
    McpCoursesResponse,
    McpDropoutAlertsResponse,
    McpEligibilityRefItem,
)
from app.services.attendance import compute_student_attendance_summary
from app.services.classes import assigned_courses
from app.services.grades import compute_weighted_average
from app.services.selection_helpers import get_current_edition

router = APIRouter(prefix="/mcp", tags=["mcp"])

McpReaders = Annotated[
    User,
    Depends(require_roles(UserRole.ADM, UserRole.SUPERVISOR, UserRole.MEMBRO)),
]


async def _resolve_target_edition(db: AsyncSession, edition_id: UUID | None) -> Edition:
    if edition_id is None:
        return await get_current_edition(db)
    edition = (
        await db.execute(select(Edition).where(Edition.id == edition_id))
    ).scalar_one_or_none()
    if edition is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Edição não encontrada.",
        )
    return edition


async def _get_course_or_404(db: AsyncSession, course_id: UUID) -> Course:
    course = (
        await db.execute(select(Course).where(Course.id == course_id))
    ).scalar_one_or_none()
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Turma não encontrada.",
        )
    return course


async def _load_courses_context(
    db: AsyncSession,
    course_ids: list[UUID],
) -> tuple[
    dict[UUID, list[Application]],
    dict[UUID, list[ClassSession]],
    dict[UUID, list[AttendanceRecord]],
    dict[tuple[UUID, UUID], AttendanceRecord],
]:
    enrolled_by_course: dict[UUID, list[Application]] = defaultdict(list)
    sessions_by_course: dict[UUID, list[ClassSession]] = defaultdict(list)
    recs_by_session: dict[UUID, list[AttendanceRecord]] = defaultdict(list)
    recs_by_student_session: dict[tuple[UUID, UUID], AttendanceRecord] = {}
    if not course_ids:
        return enrolled_by_course, sessions_by_course, recs_by_session, recs_by_student_session

    apps = (
        await db.execute(
            select(Application).where(
                or_(
                    Application.assigned_course_id.in_(course_ids),
                    Application.assigned_second_course_id.in_(course_ids),
                ),
                Application.status == ApplicationStatus.MATRICULADO,
            )
        )
    ).scalars().all()
    for app in apps:
        for course_id in assigned_courses(app):
            enrolled_by_course[course_id].append(app)

    sessions = (
        await db.execute(
            select(ClassSession)
            .where(ClassSession.course_id.in_(course_ids))
            .order_by(ClassSession.session_date.asc(), ClassSession.created_at.asc())
        )
    ).scalars().all()
    session_ids: list[UUID] = []
    for session in sessions:
        sessions_by_course[session.course_id].append(session)
        session_ids.append(session.id)

    if session_ids:
        recs = (
            await db.execute(
                select(AttendanceRecord).where(
                    AttendanceRecord.session_id.in_(session_ids)
                )
            )
        ).scalars().all()
        for rec in recs:
            recs_by_session[rec.session_id].append(rec)
            recs_by_student_session[(rec.student_user_id, rec.session_id)] = rec

    return enrolled_by_course, sessions_by_course, recs_by_session, recs_by_student_session


@router.get("/courses", response_model=McpCoursesResponse)
async def list_mcp_courses(
    db: DbSession,
    _reader: McpReaders,
    edition_id: Annotated[UUID | None, Query()] = None,
    modality: Annotated[CourseModality | None, Query()] = None,
) -> McpCoursesResponse:
    edition = await _resolve_target_edition(db, edition_id)
    stmt = (
        select(Course)
        .where(Course.edition_id == edition.id)
        .order_by(Course.modality.asc(), Course.slug.asc())
    )
    if modality is not None:
        stmt = stmt.where(Course.modality == modality)
    courses = list((await db.execute(stmt)).scalars().all())
    course_ids = [c.id for c in courses]

    enrolled_by_course, sessions_by_course, recs_by_session, _ = (
        await _load_courses_context(db, course_ids)
    )
    assessments_count_by_course: dict[UUID, int] = defaultdict(int)
    if course_ids:
        for asmt in (
            await db.execute(
                select(Assessment).where(Assessment.course_id.in_(course_ids))
            )
        ).scalars().all():
            assessments_count_by_course[asmt.course_id] += 1

    items = [
        McpCourseItem(
            id=c.id,
            slug=c.slug,
            name=c.name,
            modality=c.modality.value,
            capacity=c.capacity,
            is_active=c.is_active,
            enrolled_count=len(enrolled_by_course.get(c.id, [])),
            sessions_held=sum(
                1
                for s in sessions_by_course.get(c.id, [])
                if s.status == SessionStatus.ENCERRADA
                or len(recs_by_session.get(s.id, [])) > 0
            ),
            assessments_count=assessments_count_by_course.get(c.id, 0),
        )
        for c in courses
    ]

    return McpCoursesResponse(
        edition_id=edition.id,
        edition_code=edition.code,
        edition_title=edition.title,
        courses=items,
    )


@router.get(
    "/courses/{course_id}/attendance-summary",
    response_model=McpCourseAttendanceSummaryResponse,
)
async def get_mcp_course_attendance_summary(
    course_id: UUID,
    db: DbSession,
    settings: AppSettings,
    _reader: McpReaders,
) -> McpCourseAttendanceSummaryResponse:
    course = await _get_course_or_404(db, course_id)
    enrolled_by_course, sessions_by_course, recs_by_session, recs_by_student_session = (
        await _load_courses_context(db, [course.id])
    )
    enrolled_apps = enrolled_by_course.get(course.id, [])
    sessions = sessions_by_course.get(course.id, [])

    att_num = 0
    att_den = 0
    eligible_count = 0
    alerts: list[McpAnonymizedAttendanceAlert] = []

    for app in enrolled_apps:
        s_recs = {
            s.id: rec
            for s in sessions
            if (rec := recs_by_student_session.get((app.user_id, s.id))) is not None
        }
        summary = compute_student_attendance_summary(sessions, s_recs)
        att_num += summary.present_count + summary.justified_count
        att_den += summary.total_sessions
        if summary.eligible_certificate:
            eligible_count += 1
        if summary.dropout_alert:
            alerts.append(
                McpAnonymizedAttendanceAlert(
                    student_ref=student_pseudonym(settings, course.id, app.user_id),
                    course_id=course.id,
                    course_slug=course.slug,
                    course_name=course.name,
                    modality=course.modality.value,
                    total_sessions=summary.total_sessions,
                    present_count=summary.present_count,
                    justified_count=summary.justified_count,
                    absent_count=summary.absent_count,
                    frequency_pct=summary.frequency_pct,
                    dropout_alert=True,
                )
            )

    alerts.sort(key=lambda item: (item.frequency_pct, item.student_ref))

    session_points: list[AttendanceSessionPoint] = []
    for session in sessions:
        recs = recs_by_session.get(session.id, [])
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

    return McpCourseAttendanceSummaryResponse(
        course_id=course.id,
        course_slug=course.slug,
        course_name=course.name,
        modality=course.modality.value,
        threshold_pct=75.0,
        enrolled_count=len(enrolled_apps),
        sessions_held=len(session_points),
        attendance_rate_pct=_round_pct(att_num, att_den),
        eligible_count=eligible_count,
        dropout_alert_count=len(alerts),
        by_session=session_points,
        alerts=alerts,
    )


@router.get(
    "/courses/{course_id}/grades-summary",
    response_model=McpCourseGradesSummaryResponse,
)
async def get_mcp_course_grades_summary(
    course_id: UUID,
    db: DbSession,
    _reader: McpReaders,
) -> McpCourseGradesSummaryResponse:
    course = await _get_course_or_404(db, course_id)
    enrolled_by_course, _, _, _ = await _load_courses_context(db, [course.id])
    enrolled_apps = enrolled_by_course.get(course.id, [])

    assessments = list(
        (
            await db.execute(
                select(Assessment)
                .where(Assessment.course_id == course.id)
                .order_by(Assessment.created_at.asc(), Assessment.title.asc())
            )
        )
        .scalars()
        .all()
    )
    assessment_ids = [a.id for a in assessments]
    grades_by_student: dict[UUID, dict[UUID, Grade]] = defaultdict(dict)
    scores_by_assessment: dict[UUID, list[float]] = defaultdict(list)

    if assessment_ids:
        enrolled_ids = {app.user_id for app in enrolled_apps}
        for grade in (
            await db.execute(
                select(Grade).where(Grade.assessment_id.in_(assessment_ids))
            )
        ).scalars().all():
            if grade.student_user_id in enrolled_ids:
                grades_by_student[grade.student_user_id][grade.assessment_id] = grade
                if grade.score is not None:
                    scores_by_assessment[grade.assessment_id].append(float(grade.score))

    student_scores: list[float] = []
    for app in enrolled_apps:
        avg = compute_weighted_average(
            assessments, grades_by_student.get(app.user_id, {})
        )
        if avg is not None:
            student_scores.append(avg)

    assessment_items = [
        McpAssessmentSummaryItem(
            id=asmt.id,
            title=asmt.title,
            kind=asmt.kind.value,
            weight=float(asmt.weight),
            max_score=float(asmt.max_score),
            graded_count=len(scores := scores_by_assessment.get(asmt.id, [])),
            # Com menos de MIN_GROUP_SIZE notas a média seria a nota de um ou poucos alunos.
            average_score=(
                round(statistics.fmean(scores), 2) if len(scores) >= MIN_GROUP_SIZE else None
            ),
        )
        for asmt in assessments
    ]

    return McpCourseGradesSummaryResponse(
        course_id=course.id,
        course_slug=course.slug,
        course_name=course.name,
        modality=course.modality.value,
        grades=_build_grade_distribution(student_scores),
        assessments=assessment_items,
    )


@router.get("/dropout-alerts", response_model=McpDropoutAlertsResponse)
async def list_mcp_dropout_alerts(
    db: DbSession,
    settings: AppSettings,
    _reader: McpReaders,
    edition_id: Annotated[UUID | None, Query()] = None,
    course_id: Annotated[UUID | None, Query()] = None,
) -> McpDropoutAlertsResponse:
    edition = await _resolve_target_edition(db, edition_id)
    stmt = (
        select(Course)
        .where(Course.edition_id == edition.id)
        .order_by(Course.modality.asc(), Course.slug.asc())
    )
    if course_id is not None:
        stmt = stmt.where(Course.id == course_id)
    courses = list((await db.execute(stmt)).scalars().all())
    if course_id is not None and not courses:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Turma não encontrada nesta edição.",
        )

    enrolled_by_course, sessions_by_course, _, recs_by_student_session = (
        await _load_courses_context(db, [c.id for c in courses])
    )
    alerts: list[McpAnonymizedAttendanceAlert] = []
    affected_course_ids: set[UUID] = set()

    for course in courses:
        sessions = sessions_by_course.get(course.id, [])
        for app in enrolled_by_course.get(course.id, []):
            s_recs = {
                s.id: rec
                for s in sessions
                if (rec := recs_by_student_session.get((app.user_id, s.id))) is not None
            }
            summary = compute_student_attendance_summary(sessions, s_recs)
            if summary.dropout_alert:
                affected_course_ids.add(course.id)
                alerts.append(
                    McpAnonymizedAttendanceAlert(
                        student_ref=student_pseudonym(settings, course.id, app.user_id),
                        course_id=course.id,
                        course_slug=course.slug,
                        course_name=course.name,
                        modality=course.modality.value,
                        total_sessions=summary.total_sessions,
                        present_count=summary.present_count,
                        justified_count=summary.justified_count,
                        absent_count=summary.absent_count,
                        frequency_pct=summary.frequency_pct,
                        dropout_alert=True,
                    )
                )

    alerts.sort(key=lambda item: (item.frequency_pct, item.course_slug, item.student_ref))
    return McpDropoutAlertsResponse(
        edition_code=edition.code,
        total_alerts=len(alerts),
        courses_affected=len(affected_course_ids),
        alerts=alerts,
    )


@router.get("/certificate-eligibility", response_model=McpCertificateEligibilityResponse)
async def list_mcp_certificate_eligibility(
    db: DbSession,
    settings: AppSettings,
    _reader: McpReaders,
    edition_id: Annotated[UUID | None, Query()] = None,
    course_id: Annotated[UUID | None, Query()] = None,
) -> McpCertificateEligibilityResponse:
    edition = await _resolve_target_edition(db, edition_id)
    stmt = (
        select(Course)
        .where(Course.edition_id == edition.id)
        .order_by(Course.modality.asc(), Course.slug.asc())
    )
    if course_id is not None:
        stmt = stmt.where(Course.id == course_id)
    courses = list((await db.execute(stmt)).scalars().all())
    if course_id is not None and not courses:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Turma não encontrada nesta edição.",
        )

    course_ids = [c.id for c in courses]
    enrolled_by_course, sessions_by_course, _, recs_by_student_session = (
        await _load_courses_context(db, course_ids)
    )

    assessments_by_course: dict[UUID, list[Assessment]] = defaultdict(list)
    course_by_assessment: dict[UUID, UUID] = {}
    grades_by_course_student: dict[tuple[UUID, UUID], dict[UUID, Grade]] = defaultdict(dict)
    if course_ids:
        all_assessments = (
            await db.execute(
                select(Assessment).where(Assessment.course_id.in_(course_ids))
            )
        ).scalars().all()
        for asmt in all_assessments:
            assessments_by_course[asmt.course_id].append(asmt)
            course_by_assessment[asmt.id] = asmt.course_id
        if course_by_assessment:
            for grade in (
                await db.execute(
                    select(Grade).where(
                        Grade.assessment_id.in_(list(course_by_assessment.keys()))
                    )
                )
            ).scalars().all():
                cid = course_by_assessment[grade.assessment_id]
                grades_by_course_student[(cid, grade.student_user_id)][
                    grade.assessment_id
                ] = grade

    by_course: list[McpCourseEligibilityBreakdown] = []
    eligible_refs: list[McpEligibilityRefItem] = []
    pending_refs: list[McpEligibilityRefItem] = []
    total_enrolled = 0
    total_eligible = 0
    total_pending = 0

    for course in courses:
        enrolled_apps = enrolled_by_course.get(course.id, [])
        sessions = sessions_by_course.get(course.id, [])
        assessments = assessments_by_course.get(course.id, [])
        c_eligible = 0
        c_pending = 0

        averages = {
            app.user_id: compute_weighted_average(
                assessments,
                grades_by_course_student.get((course.id, app.user_id), {}),
            )
            for app in enrolled_apps
        }
        # Com menos de MIN_GROUP_SIZE alunos com nota, a média individual identificaria a
        # nota de uma pessoa: o mesmo corte das rotas de resumo de notas e do dashboard.
        publish_averages = (
            sum(1 for value in averages.values() if value is not None) >= MIN_GROUP_SIZE
        )

        for app in enrolled_apps:
            s_recs = {
                s.id: rec
                for s in sessions
                if (rec := recs_by_student_session.get((app.user_id, s.id))) is not None
            }
            att = compute_student_attendance_summary(sessions, s_recs)
            avg = averages[app.user_id] if publish_averages else None
            item = McpEligibilityRefItem(
                student_ref=student_pseudonym(settings, course.id, app.user_id),
                course_id=course.id,
                course_name=course.name,
                frequency_pct=att.frequency_pct,
                weighted_average=round(float(avg), 2) if avg is not None else None,
            )
            if att.eligible_certificate:
                c_eligible += 1
                eligible_refs.append(item)
            else:
                c_pending += 1
                pending_refs.append(item)

        c_total = len(enrolled_apps)
        total_enrolled += c_total
        total_eligible += c_eligible
        total_pending += c_pending
        by_course.append(
            McpCourseEligibilityBreakdown(
                course_id=course.id,
                course_slug=course.slug,
                course_name=course.name,
                modality=course.modality.value,
                enrolled_count=c_total,
                eligible_count=c_eligible,
                pending_count=c_pending,
                eligibility_pct=_round_pct(c_eligible, c_total),
            )
        )

    return McpCertificateEligibilityResponse(
        edition_code=edition.code,
        threshold_pct=75.0,
        total_enrolled=total_enrolled,
        eligible_count=total_eligible,
        pending_count=total_pending,
        by_course=by_course,
        eligible_refs=eligible_refs,
        pending_refs=pending_refs,
    )
