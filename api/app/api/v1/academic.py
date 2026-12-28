from collections import defaultdict
from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import AppSettings, CurrentUser, DbSession, require_roles
from app.core.security import ensure_utc
from app.models.academic import (
    Assessment,
    AttendanceMethod,
    AttendanceRecord,
    AttendanceStatus,
    ClassSession,
    CourseMaterial,
    Grade,
    MaterialCategory,
    SessionStatus,
)
from app.models.activity import Activity
from app.models.base import utc_now
from app.models.selection import Application, ApplicationStatus, Course
from app.models.user import User, UserRole
from app.schemas.academic import (
    AcademicCourseSummary,
    AssessmentCreateRequest,
    AssessmentPublic,
    AssessmentUpdateRequest,
    AttendanceBulkUpdateRequest,
    AttendanceRowItem,
    CertificatePreferenceRequest,
    ClassSessionCreateRequest,
    ClassSessionPublic,
    CourseConfigUpdateRequest,
    CourseGradebookResponse,
    CourseMaterialCreateRequest,
    CourseMaterialPublic,
    CourseMaterialUpdateRequest,
    CourseRosterResponse,
    CourseRosterStudent,
    GradebookStudentRow,
    GradeBulkUpdateRequest,
    GradeEntryPublic,
    QRSessionOpenRequest,
    QRSessionResponse,
    SessionAttendanceResponse,
    SessionCloseResponse,
    StudentAssessmentGradeItem,
    StudentAttendanceCourseSummary,
    StudentAttendanceMeResponse,
    StudentAttendanceSessionItem,
    StudentCourseGradesResponse,
    StudentGradesMeResponse,
    StudentQRCheckinRequest,
)
from app.services.activities import feedback_visible, settle_activities
from app.services.attendance import (
    QR_CHECKIN_FAILURE_WINDOW_SECONDS,
    QR_CHECKIN_MAX_FAILURES,
    QR_MAX_TTL_SECONDS,
    clear_session_qr,
    compute_student_attendance_summary,
    issue_session_qr,
    parse_qr_token,
    qr_checkin_failure_limiter,
    qr_is_active,
    verify_qr_short_code,
    verify_qr_token,
)
from app.services.audit import record_audit
from app.services.classes import enrolled_in, is_enrolled
from app.services.grades import compute_weighted_average, resolve_grade_score
from app.services.selection_helpers import get_current_edition

router = APIRouter(prefix="/academic", tags=["acadêmico"])

TeamStaff = Annotated[User, Depends(require_roles(UserRole.ADM, UserRole.MEMBRO))]
AcademicReaders = Annotated[
    User, Depends(require_roles(UserRole.ADM, UserRole.MEMBRO, UserRole.SUPERVISOR))
]
StudentUser = Annotated[User, Depends(require_roles(UserRole.ALUNO))]


async def _get_course_or_404(db: DbSession, course_id: UUID) -> Course:
    course = (
        await db.execute(select(Course).where(Course.id == course_id))
    ).scalar_one_or_none()
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Turma não encontrada.",
        )
    return course


async def _get_session_or_404(db: DbSession, session_id: UUID) -> ClassSession:
    session = (
        await db.execute(select(ClassSession).where(ClassSession.id == session_id))
    ).scalar_one_or_none()
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Encontro/aula não encontrado.",
        )
    return session


async def _get_assessment_or_404(db: DbSession, assessment_id: UUID) -> Assessment:
    assessment = (
        await db.execute(select(Assessment).where(Assessment.id == assessment_id))
    ).scalar_one_or_none()
    if assessment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Avaliação não encontrada.",
        )
    return assessment


async def _build_course_summary(
    db: DbSession, course: Course, *, include_internal: bool = True
) -> AcademicCourseSummary:
    """Resumo da turma. `include_internal=False` (aluno) omite GitHub e Sheets."""
    enrolled_count = (
        await db.execute(
            select(func.count(Application.id)).where(enrolled_in(course.id))
        )
    ).scalar_one()
    sessions_count = (
        await db.execute(
            select(func.count(ClassSession.id)).where(
                ClassSession.course_id == course.id
            )
        )
    ).scalar_one()
    assessments_count = (
        await db.execute(
            select(func.count(Assessment.id)).where(Assessment.course_id == course.id)
        )
    ).scalar_one()
    materials_count = (
        await db.execute(
            select(func.count(CourseMaterial.id)).where(
                CourseMaterial.course_id == course.id
            )
        )
    ).scalar_one()
    internal_fields = (
        {
            "github_path": course.github_path,
            "sheets_spreadsheet_id": course.sheets_spreadsheet_id,
            "sheets_tab_name": course.sheets_tab_name,
            "last_synced_at": course.last_synced_at,
        }
        if include_internal
        else {}
    )
    return AcademicCourseSummary(
        id=course.id,
        edition_id=course.edition_id,
        slug=course.slug,
        name=course.name,
        modality=course.modality,
        capacity=course.capacity,
        **internal_fields,
        enrolled_count=int(enrolled_count or 0),
        sessions_count=int(sessions_count or 0),
        assessments_count=int(assessments_count or 0),
        materials_count=int(materials_count or 0),
    )


async def _load_enrolled_roster(
    db: DbSession, course_id: UUID
) -> list[tuple[Application, User]]:
    return list(
        (
            await db.execute(
                select(Application, User)
                .join(User, Application.user_id == User.id)
                .where(enrolled_in(course_id))
                .order_by(User.full_name.asc())
            )
        ).all()
    )


async def _load_course_attendance_context(
    db: DbSession, course_id: UUID
) -> tuple[
    list[tuple[Application, User]],
    list[ClassSession],
    dict[UUID, dict[UUID, AttendanceRecord]],
]:
    roster = await _load_enrolled_roster(db, course_id)
    sessions = list(
        (
            await db.execute(
                select(ClassSession)
                .where(ClassSession.course_id == course_id)
                .order_by(ClassSession.session_date.asc(), ClassSession.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    records_by_student: dict[UUID, dict[UUID, AttendanceRecord]] = defaultdict(dict)
    if sessions:
        recs = (
            await db.execute(
                select(AttendanceRecord).where(
                    AttendanceRecord.session_id.in_([s.id for s in sessions])
                )
            )
        ).scalars().all()
        for rec in recs:
            records_by_student[rec.student_user_id][rec.session_id] = rec
    return roster, sessions, records_by_student


async def _ensure_student_enrolled(db: DbSession, user_id: UUID, course_id: UUID) -> None:
    if not await is_enrolled(db, user_id, course_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não está matriculado nesta turma.",
        )


@router.get(
    "/courses",
    response_model=list[AcademicCourseSummary],
    # Para o aluno os campos internos não são preenchidos e saem da resposta.
    response_model_exclude_unset=True,
)
async def list_academic_courses(
    db: DbSession,
    current_user: CurrentUser,
) -> list[AcademicCourseSummary]:
    edition = await get_current_edition(db)
    if current_user.role in (UserRole.ADM, UserRole.MEMBRO, UserRole.SUPERVISOR):
        courses = (
            await db.execute(
                select(Course)
                .where(Course.edition_id == edition.id, Course.is_active.is_(True))
                .order_by(Course.modality.asc(), Course.slug.asc())
            )
        ).scalars().all()
    elif current_user.role == UserRole.ALUNO:
        courses = (
            await db.execute(
                select(Course)
                .join(Application, enrolled_in(Course.id))
                .where(
                    Course.edition_id == edition.id,
                    Application.user_id == current_user.id,
                )
                .order_by(Course.name.asc())
            )
        ).scalars().all()
    else:
        return []

    include_internal = current_user.role != UserRole.ALUNO
    return [
        await _build_course_summary(db, course, include_internal=include_internal)
        for course in courses
    ]


@router.get("/courses/{course_id}/roster", response_model=CourseRosterResponse)
async def get_course_roster(
    course_id: UUID,
    db: DbSession,
    _reader: AcademicReaders,
) -> CourseRosterResponse:
    course = await _get_course_or_404(db, course_id)
    summary = await _build_course_summary(db, course)
    roster, sessions, records_by_student = await _load_course_attendance_context(
        db, course.id
    )

    students: list[CourseRosterStudent] = []
    for app, user in roster:
        att = compute_student_attendance_summary(
            sessions, records_by_student.get(user.id, {})
        )
        students.append(
            CourseRosterStudent(
                student_user_id=user.id,
                full_name=user.full_name,
                email=user.email,
                application_id=app.id,
                total_sessions=att.total_sessions,
                present_count=att.present_count,
                justified_count=att.justified_count,
                absent_count=att.absent_count,
                frequency_pct=att.frequency_pct,
                eligible_certificate=att.eligible_certificate,
                dropout_alert=att.dropout_alert,
            )
        )
    return CourseRosterResponse(course=summary, students=students)


@router.patch("/courses/{course_id}", response_model=AcademicCourseSummary)
async def update_course_config(
    course_id: UUID,
    payload: CourseConfigUpdateRequest,
    db: DbSession,
    actor: TeamStaff,
) -> AcademicCourseSummary:
    course = await _get_course_or_404(db, course_id)
    if "github_path" in payload.model_fields_set and actor.role != UserRole.ADM:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas ADM pode alterar o caminho pedagógico do GitHub.",
        )

    # Valor antigo e novo de cada campo que muda, para a auditoria.
    changes: dict[str, dict[str, str | None]] = {}
    if "github_path" in payload.model_fields_set and (
        payload.github_path != course.github_path
    ):
        changes["github_path"] = {
            "old": course.github_path,
            "new": payload.github_path,
        }
    if "sheets_spreadsheet_id" in payload.model_fields_set and (
        payload.sheets_spreadsheet_id != course.sheets_spreadsheet_id
    ):
        changes["sheets_spreadsheet_id"] = {
            "old": course.sheets_spreadsheet_id,
            "new": payload.sheets_spreadsheet_id,
        }
    if "sheets_tab_name" in payload.model_fields_set:
        new_tab_name = payload.sheets_tab_name or "Axioma"
        if new_tab_name != (course.sheets_tab_name or "Axioma"):
            changes["sheets_tab_name"] = {
                "old": course.sheets_tab_name,
                "new": new_tab_name,
            }

    # A planilha e a aba definem para onde as notas e os dados dos alunos são enviados:
    # só ADM muda. Reenviar o valor atual não altera nada e segue permitido.
    if (
        "sheets_spreadsheet_id" in changes or "sheets_tab_name" in changes
    ) and actor.role != UserRole.ADM:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas ADM pode alterar a planilha e a aba do Google Sheets da turma.",
        )

    # Pedido que não muda nada (corpo vazio ou valores iguais aos atuais) não grava nem
    # entra na auditoria: sem isso, quem não pode alterar a configuração ainda mexeria
    # no banco e encheria o registro de linhas vazias.
    if changes:
        if "github_path" in changes:
            course.github_path = payload.github_path
        if "sheets_spreadsheet_id" in changes:
            course.sheets_spreadsheet_id = payload.sheets_spreadsheet_id
        if "sheets_tab_name" in changes:
            course.sheets_tab_name = payload.sheets_tab_name or "Axioma"

        await record_audit(
            db,
            actor_id=actor.id,
            action="academic.course_config_updated",
            target=str(course.id),
            metadata={"sheets_tab_name": course.sheets_tab_name, "changes": changes},
        )
        await db.commit()
        await db.refresh(course)
    return await _build_course_summary(db, course)


@router.get("/courses/{course_id}/sessions", response_model=list[ClassSessionPublic])
async def list_course_sessions(
    course_id: UUID,
    db: DbSession,
    _reader: AcademicReaders,
) -> list[ClassSessionPublic]:
    await _get_course_or_404(db, course_id)
    sessions = (
        await db.execute(
            select(ClassSession)
            .where(ClassSession.course_id == course_id)
            .order_by(ClassSession.session_date.desc(), ClassSession.created_at.desc())
        )
    ).scalars().all()
    return [ClassSessionPublic.model_validate(item) for item in sessions]


@router.post(
    "/courses/{course_id}/sessions",
    response_model=ClassSessionPublic,
    status_code=status.HTTP_201_CREATED,
)
async def create_class_session(
    course_id: UUID,
    payload: ClassSessionCreateRequest,
    db: DbSession,
    actor: TeamStaff,
) -> ClassSessionPublic:
    course = await _get_course_or_404(db, course_id)
    session = ClassSession(
        course_id=course.id,
        session_date=payload.session_date,
        topic=payload.topic,
        status=SessionStatus.ABERTA,
        created_by_id=actor.id,
    )
    db.add(session)
    await db.flush()
    await record_audit(
        db,
        actor_id=actor.id,
        action="academic.session_created",
        target=str(session.id),
        metadata={"course_id": str(course.id), "date": payload.session_date.isoformat()},
    )
    await db.commit()
    await db.refresh(session)
    return ClassSessionPublic.model_validate(session)


@router.get("/sessions/{session_id}/attendance", response_model=SessionAttendanceResponse)
async def get_session_attendance(
    session_id: UUID,
    db: DbSession,
    _reader: AcademicReaders,
) -> SessionAttendanceResponse:
    session = await _get_session_or_404(db, session_id)
    roster, all_sessions, records_by_student = await _load_course_attendance_context(
        db, session.course_id
    )

    rows: list[AttendanceRowItem] = []
    for _app, user in roster:
        student_recs = records_by_student.get(user.id, {})
        current_rec = student_recs.get(session.id)
        att_summary = compute_student_attendance_summary(all_sessions, student_recs)
        rows.append(
            AttendanceRowItem(
                student_user_id=user.id,
                full_name=user.full_name,
                email=user.email,
                status=current_rec.status if current_rec else None,
                method=current_rec.method if current_rec else None,
                note=current_rec.note if current_rec else None,
                frequency_pct=att_summary.frequency_pct,
                eligible_certificate=att_summary.eligible_certificate,
                dropout_alert=att_summary.dropout_alert,
            )
        )

    return SessionAttendanceResponse(
        session=ClassSessionPublic.model_validate(session),
        rows=rows,
    )


@router.put("/sessions/{session_id}/attendance", response_model=SessionAttendanceResponse)
async def update_session_attendance(
    session_id: UUID,
    payload: AttendanceBulkUpdateRequest,
    db: DbSession,
    actor: TeamStaff,
) -> SessionAttendanceResponse:
    session = await _get_session_or_404(db, session_id)
    submitted_ids = [item.student_user_id for item in payload.records]
    if len(set(submitted_ids)) != len(submitted_ids):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Há estudante repetido na lista de frequência.",
        )
    roster = await _load_enrolled_roster(db, session.course_id)
    enrolled_ids = {user.id for _app, user in roster}

    existing_recs = {
        rec.student_user_id: rec
        for rec in (
            await db.execute(
                select(AttendanceRecord).where(
                    AttendanceRecord.session_id == session.id
                )
            )
        )
        .scalars()
        .all()
    }

    audit_changes: list[dict[str, str | None]] = []
    for item in payload.records:
        if item.student_user_id not in enrolled_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Há estudante informado que não está matriculado nesta turma.",
            )
        rec = existing_recs.get(item.student_user_id)
        audit_changes.append(
            {
                "student_user_id": str(item.student_user_id),
                "old_status": rec.status.value if rec is not None else None,
                "old_method": rec.method.value if rec is not None else None,
                "new_status": item.status.value,
            }
        )
        if rec is None:
            db.add(
                AttendanceRecord(
                    session_id=session.id,
                    student_user_id=item.student_user_id,
                    status=item.status,
                    method=AttendanceMethod.MANUAL,
                    note=item.note,
                    recorded_by_id=actor.id,
                )
            )
        else:
            rec.status = item.status
            rec.method = AttendanceMethod.MANUAL
            rec.note = item.note
            rec.recorded_by_id = actor.id

    await record_audit(
        db,
        actor_id=actor.id,
        action="academic.attendance_updated",
        target=str(session.id),
        metadata={"count": len(payload.records), "changes": audit_changes},
    )
    await db.commit()
    return await get_session_attendance(session.id, db, actor)


@router.post("/sessions/{session_id}/qr/open", response_model=QRSessionResponse)
async def open_session_qr(
    session_id: UUID,
    payload: QRSessionOpenRequest,
    db: DbSession,
    actor: TeamStaff,
    settings: AppSettings,
) -> QRSessionResponse:
    """Abre o QR da aula ou, se já estiver ativo, renova o código exibido.

    A tela da equipe chama esta rota a cada 30 segundos, com `renew=true`. A renovação
    mantém o segredo da aula, então os códigos emitidos nos últimos 5 minutos continuam
    aceitos; abrir depois de desativar ou de o QR vencer gera um segredo novo.

    Uma renovação nunca reabre um QR que a equipe desativou: sem QR aberto na aula
    (nunca aberto ou desativado) ela responde 409. Um QR que só venceu, por exemplo numa
    queda de rede da sala, ainda pode ser renovado: a tela volta sozinha quando a conexão
    volta.
    """
    session = await _get_session_or_404(db, session_id)
    if session.status != SessionStatus.ABERTA:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Não é possível abrir QR Code em uma chamada já encerrada.",
        )

    if payload.renew and not session.qr_token_hash:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="O QR Code desta aula foi desativado. Gere um novo para continuar.",
        )

    now = utc_now()
    renewing = qr_is_active(session, now)
    ttl_seconds = min(payload.ttl_minutes * 60, QR_MAX_TTL_SECONDS)
    issued = issue_session_qr(
        session,
        secret=settings.jwt_secret_key,
        frontend_url=settings.frontend_url,
        ttl_seconds=ttl_seconds,
        now=now,
        new_secret=not renewing,
    )
    if not renewing:
        # Só a abertura entra na auditoria; as renovações a cada 30 s não.
        await record_audit(
            db,
            actor_id=actor.id,
            action="academic.qr_opened",
            target=str(session.id),
            metadata={
                "ttl_minutes_requested": payload.ttl_minutes,
                "ttl_seconds": ttl_seconds,
            },
        )
    await db.commit()
    return QRSessionResponse(
        session_id=session.id,
        short_code=issued.short_code,
        expires_at=issued.expires_at,
        remaining_seconds=max(
            0, int((ensure_utc(issued.expires_at) - ensure_utc(now)).total_seconds())
        ),
        checkin_url=issued.checkin_url,
        qr_svg_data_uri=issued.svg_data_uri,
    )


@router.post("/sessions/{session_id}/qr/close", response_model=ClassSessionPublic)
async def close_session_qr(
    session_id: UUID,
    db: DbSession,
    actor: TeamStaff,
) -> ClassSessionPublic:
    session = await _get_session_or_404(db, session_id)
    clear_session_qr(session)
    await record_audit(
        db,
        actor_id=actor.id,
        action="academic.qr_closed",
        target=str(session.id),
    )
    await db.commit()
    await db.refresh(session)
    return ClassSessionPublic.model_validate(session)


@router.post("/sessions/{session_id}/close", response_model=SessionCloseResponse)
async def close_class_session(
    session_id: UUID,
    db: DbSession,
    actor: TeamStaff,
) -> SessionCloseResponse:
    session = await _get_session_or_404(db, session_id)
    roster = await _load_enrolled_roster(db, session.course_id)
    existing_ids = set(
        (
            await db.execute(
                select(AttendanceRecord.student_user_id).where(
                    AttendanceRecord.session_id == session.id
                )
            )
        )
        .scalars()
        .all()
    )

    absentees_marked = 0
    for _app, user in roster:
        if user.id not in existing_ids:
            db.add(
                AttendanceRecord(
                    session_id=session.id,
                    student_user_id=user.id,
                    status=AttendanceStatus.FALTA,
                    method=AttendanceMethod.MANUAL,
                    recorded_by_id=actor.id,
                )
            )
            absentees_marked += 1

    session.status = SessionStatus.ENCERRADA
    session.qr_token_hash = None
    session.qr_short_code = None
    session.qr_expires_at = None
    await db.flush()

    roster_ctx, sessions, records_by_student = await _load_course_attendance_context(
        db, session.course_id
    )
    alerts: list[CourseRosterStudent] = []
    for app, user in roster_ctx:
        att = compute_student_attendance_summary(
            sessions, records_by_student.get(user.id, {})
        )
        if att.dropout_alert:
            alerts.append(
                CourseRosterStudent(
                    student_user_id=user.id,
                    full_name=user.full_name,
                    email=user.email,
                    application_id=app.id,
                    total_sessions=att.total_sessions,
                    present_count=att.present_count,
                    justified_count=att.justified_count,
                    absent_count=att.absent_count,
                    frequency_pct=att.frequency_pct,
                    eligible_certificate=att.eligible_certificate,
                    dropout_alert=True,
                )
            )

    await record_audit(
        db,
        actor_id=actor.id,
        action="academic.session_closed",
        target=str(session.id),
        metadata={
            "absentees_marked": absentees_marked,
            "dropout_alerts_count": len(alerts),
        },
    )
    await db.commit()
    await db.refresh(session)
    return SessionCloseResponse(
        session=ClassSessionPublic.model_validate(session),
        absentees_marked=absentees_marked,
        dropout_alerts=alerts,
    )


@router.get("/attendance/me", response_model=StudentAttendanceMeResponse)
async def get_my_attendance(
    db: DbSession,
    student: StudentUser,
) -> StudentAttendanceMeResponse:
    edition = await get_current_edition(db)
    enrolled_courses = (
        await db.execute(
            select(Course)
            .join(Application, enrolled_in(Course.id))
            .where(
                Course.edition_id == edition.id,
                Application.user_id == student.id,
            )
            .order_by(Course.name.asc())
        )
    ).scalars().all()

    course_summaries: list[StudentAttendanceCourseSummary] = []
    for course in enrolled_courses:
        sessions = list(
            (
                await db.execute(
                    select(ClassSession)
                    .where(ClassSession.course_id == course.id)
                    .order_by(
                        ClassSession.session_date.asc(), ClassSession.created_at.asc()
                    )
                )
            )
            .scalars()
            .all()
        )
        recs_by_session: dict[UUID, AttendanceRecord] = {}
        if sessions:
            recs_by_session = {
                rec.session_id: rec
                for rec in (
                    await db.execute(
                        select(AttendanceRecord).where(
                            AttendanceRecord.student_user_id == student.id,
                            AttendanceRecord.session_id.in_([s.id for s in sessions]),
                        )
                    )
                )
                .scalars()
                .all()
            }
        summary = compute_student_attendance_summary(sessions, recs_by_session)
        session_items = [
            StudentAttendanceSessionItem(
                session_id=s.id,
                course_id=course.id,
                course_name=course.name,
                session_date=s.session_date,
                topic=s.topic,
                session_status=s.status,
                attendance_status=(
                    recs_by_session[s.id].status if s.id in recs_by_session else None
                ),
                method=(
                    recs_by_session[s.id].method if s.id in recs_by_session else None
                ),
                note=(
                    recs_by_session[s.id].note if s.id in recs_by_session else None
                ),
            )
            for s in reversed(sessions)
        ]
        course_summaries.append(
            StudentAttendanceCourseSummary(
                course_id=course.id,
                course_name=course.name,
                total_sessions=summary.total_sessions,
                present_count=summary.present_count,
                justified_count=summary.justified_count,
                absent_count=summary.absent_count,
                frequency_pct=summary.frequency_pct,
                eligible_certificate=summary.eligible_certificate,
                dropout_alert=summary.dropout_alert,
                sessions=session_items,
            )
        )

    return StudentAttendanceMeResponse(courses=course_summaries)


def _qr_checkin_limiter_key(student_id: UUID) -> str:
    return f"qr-checkin:{student_id}"


def _note_qr_checkin_failure(student_id: UUID) -> None:
    qr_checkin_failure_limiter.hit(
        _qr_checkin_limiter_key(student_id),
        limit=QR_CHECKIN_MAX_FAILURES,
        window_seconds=QR_CHECKIN_FAILURE_WINDOW_SECONDS,
    )


async def _block_qr_checkin(
    db: DbSession,
    student_id: UUID,
    session_id: UUID,
    existing: AttendanceRecord,
) -> NoReturn:
    """Recusa o check-in de quem a equipe já marcou (falta ou justificada) nesta aula."""
    # Conta como tentativa falha: sem isso, repetir o check-in gravaria uma linha de
    # auditoria por requisição, sem limite.
    _note_qr_checkin_failure(student_id)
    await record_audit(
        db,
        actor_id=student_id,
        action="academic.qr_checkin_blocked",
        target=str(session_id),
        metadata={
            "existing_status": existing.status.value,
            "existing_method": existing.method.value,
        },
    )
    await db.commit()
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=(
            "A equipe já registrou sua situação nesta aula. Se houver engano, "
            "fale com a equipe do projeto."
        ),
    )


@router.post("/attendance/qr-checkin", response_model=StudentAttendanceMeResponse)
async def checkin_with_qr(
    payload: StudentQRCheckinRequest,
    db: DbSession,
    student: StudentUser,
    settings: AppSettings,
) -> StudentAttendanceMeResponse:
    limiter_key = _qr_checkin_limiter_key(student.id)
    limit_state = qr_checkin_failure_limiter.peek(
        limiter_key,
        limit=QR_CHECKIN_MAX_FAILURES,
        window_seconds=QR_CHECKIN_FAILURE_WINDOW_SECONDS,
    )
    if not limit_state.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                "Muitas tentativas de check-in com código inválido. Aguarde alguns "
                "minutos ou peça à equipe para registrar sua presença."
            ),
            headers={"Retry-After": str(max(1, limit_state.retry_after_seconds))},
        )

    now = utc_now()
    secret = settings.jwt_secret_key
    matches: list[ClassSession] = []
    if payload.token:
        parsed = parse_qr_token(payload.token)
        if parsed is not None:
            candidate = await db.get(ClassSession, parsed[0])
            if candidate is not None and verify_qr_token(
                candidate, payload.token, secret=secret, now=now
            ):
                matches.append(candidate)
    elif payload.short_code:
        open_sessions = (
            (
                await db.execute(
                    select(ClassSession).where(
                        ClassSession.status == SessionStatus.ABERTA,
                        ClassSession.qr_token_hash.is_not(None),
                        ClassSession.qr_expires_at.is_not(None),
                    )
                )
            )
            .scalars()
            .all()
        )
        matches = [
            item
            for item in open_sessions
            if verify_qr_short_code(item, payload.short_code, secret=secret, now=now)
        ]

    if not matches:
        _note_qr_checkin_failure(student.id)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="QR Code inválido, expirado ou chamada já encerrada.",
        )

    session: ClassSession | None = None
    for candidate in matches:
        if await is_enrolled(db, student.id, candidate.course_id):
            session = candidate
            break
    if session is None:
        _note_qr_checkin_failure(student.id)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não está matriculado nesta turma.",
        )

    rec = (
        await db.execute(
            select(AttendanceRecord).where(
                AttendanceRecord.session_id == session.id,
                AttendanceRecord.student_user_id == student.id,
            )
        )
    ).scalar_one_or_none()

    if rec is not None:
        # O check-in por QR só cria registro novo: nunca desfaz o que a equipe lançou.
        if rec.status != AttendanceStatus.PRESENTE:
            await _block_qr_checkin(db, student.id, session.id, rec)
        return await get_my_attendance(db, student)

    # Guardados antes do commit: o rollback expira os objetos da sessão e ler `.id` depois
    # faria IO fora do contexto assíncrono (erro 500).
    session_id, student_id = session.id, student.id
    db.add(
        AttendanceRecord(
            session_id=session_id,
            student_user_id=student_id,
            status=AttendanceStatus.PRESENTE,
            method=AttendanceMethod.QR,
            recorded_by_id=student_id,
        )
    )
    await record_audit(
        db,
        actor_id=student_id,
        action="academic.qr_checkin",
        target=str(session_id),
    )
    try:
        await db.commit()
    except IntegrityError:
        # Outra requisição gravou o registro deste aluno nesta aula entre a consulta e o
        # commit. Pode ser um segundo check-in do próprio aluno (já presente: nada a
        # fazer) ou um lançamento da equipe (falta ou justificada), que não pode ser
        # confirmado como presença.
        await db.rollback()
        # O rollback expira os objetos da sessão; sem recarregar o aluno, ler
        # `student.id` em seguida faz IO fora do contexto assíncrono (erro 500).
        await db.refresh(student)
        winner = (
            await db.execute(
                select(AttendanceRecord).where(
                    AttendanceRecord.session_id == session_id,
                    AttendanceRecord.student_user_id == student_id,
                )
            )
        ).scalar_one_or_none()
        if winner is not None and winner.status != AttendanceStatus.PRESENTE:
            await _block_qr_checkin(db, student_id, session_id, winner)
    return await get_my_attendance(db, student)


@router.get("/courses/{course_id}/gradebook", response_model=CourseGradebookResponse)
async def get_course_gradebook(
    course_id: UUID,
    db: DbSession,
    _reader: AcademicReaders,
) -> CourseGradebookResponse:
    course = await _get_course_or_404(db, course_id)
    await settle_activities(db, [course.id])
    summary = await _build_course_summary(db, course)
    roster = await _load_enrolled_roster(db, course.id)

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
    if assessment_ids:
        for grade in (
            await db.execute(
                select(Grade).where(Grade.assessment_id.in_(assessment_ids))
            )
        ).scalars().all():
            grades_by_student[grade.student_user_id][grade.assessment_id] = grade

    student_rows: list[GradebookStudentRow] = []
    for _app, user in roster:
        s_grades = grades_by_student.get(user.id, {})
        avg = compute_weighted_average(assessments, s_grades)
        student_rows.append(
            GradebookStudentRow(
                student_user_id=user.id,
                full_name=user.full_name,
                email=user.email,
                weighted_average=avg,
                grades={
                    str(aid): GradeEntryPublic(
                        assessment_id=aid,
                        student_user_id=user.id,
                        score=grade.score,
                        question_scores_json=dict(grade.question_scores_json or {}),
                        feedback=grade.feedback,
                        updated_at=grade.updated_at,
                    )
                    for aid, grade in s_grades.items()
                },
            )
        )

    return CourseGradebookResponse(
        course=summary,
        assessments=[AssessmentPublic.model_validate(a) for a in assessments],
        students=student_rows,
    )


@router.post(
    "/courses/{course_id}/assessments",
    response_model=AssessmentPublic,
    status_code=status.HTTP_201_CREATED,
)
async def create_assessment(
    course_id: UUID,
    payload: AssessmentCreateRequest,
    db: DbSession,
    actor: TeamStaff,
) -> AssessmentPublic:
    course = await _get_course_or_404(db, course_id)
    assessment = Assessment(
        course_id=course.id,
        title=payload.title,
        kind=payload.kind,
        weight=payload.weight,
        max_score=payload.max_score,
        question_count=payload.question_count,
        due_date=payload.due_date,
        answer_key_url=payload.answer_key_url,
        answer_key_released=payload.answer_key_released,
    )
    db.add(assessment)
    await db.flush()
    await record_audit(
        db,
        actor_id=actor.id,
        action="academic.assessment_created",
        target=str(assessment.id),
        metadata={"course_id": str(course.id), "kind": payload.kind.value},
    )
    await db.commit()
    await db.refresh(assessment)
    return AssessmentPublic.model_validate(assessment)


@router.patch("/assessments/{assessment_id}", response_model=AssessmentPublic)
async def update_assessment(
    assessment_id: UUID,
    payload: AssessmentUpdateRequest,
    db: DbSession,
    actor: TeamStaff,
) -> AssessmentPublic:
    assessment = await _get_assessment_or_404(db, assessment_id)
    if assessment.activity_id is not None and payload.model_fields_set - {
        "answer_key_url",
        "answer_key_released",
    }:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Esta coluna é de uma atividade online. Mude o título, o peso, a nota máxima "
                "e o prazo na própria atividade."
            ),
        )
    for field_name in (
        "title",
        "weight",
        "max_score",
        "question_count",
        "due_date",
        "answer_key_url",
        "answer_key_released",
    ):
        if field_name in payload.model_fields_set:
            value = getattr(payload, field_name)
            if value is not None or field_name in ("due_date", "answer_key_url"):
                setattr(assessment, field_name, value)

    await record_audit(
        db,
        actor_id=actor.id,
        action="academic.assessment_updated",
        target=str(assessment.id),
        metadata={"answer_key_released": assessment.answer_key_released},
    )
    await db.commit()
    await db.refresh(assessment)
    return AssessmentPublic.model_validate(assessment)


@router.put("/assessments/{assessment_id}/grades", response_model=CourseGradebookResponse)
async def upsert_assessment_grades(
    assessment_id: UUID,
    payload: GradeBulkUpdateRequest,
    db: DbSession,
    actor: TeamStaff,
) -> CourseGradebookResponse:
    assessment = await _get_assessment_or_404(db, assessment_id)
    submitted_ids = [item.student_user_id for item in payload.grades]
    if len(set(submitted_ids)) != len(submitted_ids):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Há estudante repetido na lista de notas.",
        )
    roster = await _load_enrolled_roster(db, assessment.course_id)
    enrolled_ids = {user.id for _app, user in roster}

    existing_by_student = {
        g.student_user_id: g
        for g in (
            await db.execute(
                select(Grade).where(Grade.assessment_id == assessment.id)
            )
        )
        .scalars()
        .all()
    }

    audit_changes: list[dict[str, str | float | None]] = []
    for item in payload.grades:
        if item.student_user_id not in enrolled_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Há estudante informado que não está matriculado nesta turma.",
            )
        computed = resolve_grade_score(
            assessment, item.score, item.question_scores_json
        )
        existing = existing_by_student.get(item.student_user_id)
        audit_changes.append(
            {
                "student_user_id": str(item.student_user_id),
                "assessment_id": str(assessment.id),
                "old_score": existing.score if existing is not None else None,
                "new_score": computed,
            }
        )
        if existing is None:
            db.add(
                Grade(
                    assessment_id=assessment.id,
                    student_user_id=item.student_user_id,
                    score=computed,
                    question_scores_json=item.question_scores_json,
                    feedback=item.feedback,
                    updated_by_id=actor.id,
                )
            )
        else:
            if computed != existing.score:
                # Ajustada à mão: a atividade online não a troca mais.
                existing.from_activity = False
            existing.score = computed
            existing.question_scores_json = item.question_scores_json
            if "feedback" in item.model_fields_set:
                existing.feedback = item.feedback
            existing.updated_by_id = actor.id

    await record_audit(
        db,
        actor_id=actor.id,
        action="academic.grades_upserted",
        target=str(assessment.id),
        metadata={"count": len(payload.grades), "changes": audit_changes},
    )
    await db.commit()
    return await get_course_gradebook(assessment.course_id, db, actor)


@router.get("/grades/me", response_model=StudentGradesMeResponse)
async def get_my_grades(
    db: DbSession,
    student: StudentUser,
) -> StudentGradesMeResponse:
    edition = await get_current_edition(db)
    app_course_rows = (
        await db.execute(
            select(Application, Course)
            .join(Course, enrolled_in(Course.id))
            .where(
                Course.edition_id == edition.id,
                Application.user_id == student.id,
            )
            .order_by(Course.name.asc())
        )
    ).all()

    course_ids = [course.id for _app, course in app_course_rows]
    await settle_activities(db, course_ids)
    now = utc_now()
    activities = {
        activity.id: activity
        for activity in await db.scalars(
            select(Activity).where(
                Activity.course_id.in_(course_ids), Activity.published_at.is_not(None)
            )
        )
    }
    # Atividade cuja nota o professor ainda não deixou o aluno ver.
    withheld = {
        activity_id
        for activity_id, activity in activities.items()
        if not feedback_visible(activity, now)
    }

    # O padrão vem do registro da matrícula; sem matrícula não há pedido de CR no certificado.
    include_cr = (
        app_course_rows[0][0].include_cr_in_certificate if app_course_rows else False
    )
    courses_out: list[StudentCourseGradesResponse] = []

    for _app, course in app_course_rows:
        sessions = list(
            (
                await db.execute(
                    select(ClassSession).where(ClassSession.course_id == course.id)
                )
            )
            .scalars()
            .all()
        )
        recs_by_session: dict[UUID, AttendanceRecord] = {}
        if sessions:
            recs_by_session = {
                rec.session_id: rec
                for rec in (
                    await db.execute(
                        select(AttendanceRecord).where(
                            AttendanceRecord.student_user_id == student.id,
                            AttendanceRecord.session_id.in_([s.id for s in sessions]),
                        )
                    )
                )
                .scalars()
                .all()
            }
        att = compute_student_attendance_summary(sessions, recs_by_session)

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
        grades_by_assessment: dict[UUID, Grade] = {}
        if assessments:
            grades_by_assessment = {
                g.assessment_id: g
                for g in (
                    await db.execute(
                        select(Grade).where(
                            Grade.student_user_id == student.id,
                            Grade.assessment_id.in_([a.id for a in assessments]),
                        )
                    )
                )
                .scalars()
                .all()
            }
        for assessment in assessments:
            if assessment.activity_id in withheld:
                grades_by_assessment.pop(assessment.id, None)
        avg = compute_weighted_average(assessments, grades_by_assessment)

        items = []
        for assessment in assessments:
            g = grades_by_assessment.get(assessment.id)
            items.append(
                StudentAssessmentGradeItem(
                    assessment_id=assessment.id,
                    title=assessment.title,
                    kind=assessment.kind,
                    weight=assessment.weight,
                    max_score=assessment.max_score,
                    question_count=assessment.question_count,
                    due_date=assessment.due_date,
                    answer_key_released=assessment.answer_key_released,
                    answer_key_url=(
                        assessment.answer_key_url
                        if assessment.answer_key_released
                        else None
                    ),
                    score=g.score if g else None,
                    question_scores_json=dict(g.question_scores_json or {}) if g else {},
                    feedback=g.feedback if g else None,
                    activity_id=(
                        assessment.activity_id if assessment.activity_id in activities else None
                    ),
                    score_withheld=assessment.activity_id in withheld,
                )
            )

        courses_out.append(
            StudentCourseGradesResponse(
                course_id=course.id,
                course_name=course.name,
                modality=course.modality,
                weighted_average=avg,
                frequency_pct=att.frequency_pct,
                eligible_certificate=att.eligible_certificate,
                assessments=items,
            )
        )

    return StudentGradesMeResponse(
        include_cr_in_certificate=include_cr,
        courses=courses_out,
    )


@router.patch(
    "/grades/me/certificate-preference", response_model=StudentGradesMeResponse
)
async def update_certificate_preference(
    payload: CertificatePreferenceRequest,
    db: DbSession,
    student: StudentUser,
) -> StudentGradesMeResponse:
    edition = await get_current_edition(db)
    apps = (
        await db.execute(
            select(Application).where(
                Application.edition_id == edition.id,
                Application.user_id == student.id,
                Application.status == ApplicationStatus.MATRICULADO,
            )
        )
    ).scalars().all()
    for app in apps:
        app.include_cr_in_certificate = payload.include_cr_in_certificate

    await record_audit(
        db,
        actor_id=student.id,
        action="academic.certificate_preference_updated",
        target=str(student.id),
        metadata={"include_cr": payload.include_cr_in_certificate},
    )
    await db.commit()
    return await get_my_grades(db, student)


@router.get("/courses/{course_id}/materials", response_model=list[CourseMaterialPublic])
async def list_course_materials(
    course_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> list[CourseMaterialPublic]:
    course = await _get_course_or_404(db, course_id)
    query = select(CourseMaterial).where(CourseMaterial.course_id == course.id)

    if current_user.role == UserRole.ALUNO:
        await _ensure_student_enrolled(db, current_user.id, course.id)
        query = query.where(CourseMaterial.is_released.is_(True))
    elif current_user.role not in (UserRole.ADM, UserRole.MEMBRO, UserRole.SUPERVISOR):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso restrito aos materiais da turma.",
        )

    materials = (
        await db.execute(
            query.order_by(CourseMaterial.created_at.desc())
        )
    ).scalars().all()
    return [CourseMaterialPublic.model_validate(item) for item in materials]


@router.post(
    "/courses/{course_id}/materials",
    response_model=CourseMaterialPublic,
    status_code=status.HTTP_201_CREATED,
)
async def create_course_material(
    course_id: UUID,
    payload: CourseMaterialCreateRequest,
    db: DbSession,
    actor: TeamStaff,
) -> CourseMaterialPublic:
    course = await _get_course_or_404(db, course_id)
    default_released = payload.category not in (
        MaterialCategory.PROVA,
        MaterialCategory.GABARITO,
    )
    is_released = (
        payload.is_released if payload.is_released is not None else default_released
    )
    material = CourseMaterial(
        course_id=course.id,
        title=payload.title,
        category=payload.category,
        github_path=payload.github_path,
        external_url=payload.external_url,
        is_released=is_released,
        released_at=utc_now() if is_released else None,
        created_by_id=actor.id,
    )
    db.add(material)
    await db.flush()
    await record_audit(
        db,
        actor_id=actor.id,
        action="academic.material_created",
        target=str(material.id),
        metadata={"category": payload.category.value, "is_released": is_released},
    )
    await db.commit()
    await db.refresh(material)
    return CourseMaterialPublic.model_validate(material)


@router.patch("/materials/{material_id}", response_model=CourseMaterialPublic)
async def update_course_material(
    material_id: UUID,
    payload: CourseMaterialUpdateRequest,
    db: DbSession,
    actor: TeamStaff,
) -> CourseMaterialPublic:
    material = (
        await db.execute(select(CourseMaterial).where(CourseMaterial.id == material_id))
    ).scalar_one_or_none()
    if material is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Material não encontrado.",
        )

    if payload.title is not None:
        material.title = payload.title
    if payload.category is not None:
        material.category = payload.category
    if "github_path" in payload.model_fields_set:
        material.github_path = payload.github_path
    if payload.external_url is not None:
        material.external_url = payload.external_url
    if payload.is_released is not None:
        material.is_released = payload.is_released
        material.released_at = utc_now() if payload.is_released else None

    await record_audit(
        db,
        actor_id=actor.id,
        action="academic.material_updated",
        target=str(material.id),
        metadata={"is_released": material.is_released},
    )
    await db.commit()
    await db.refresh(material)
    return CourseMaterialPublic.model_validate(material)


@router.delete("/materials/{material_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_course_material(
    material_id: UUID,
    db: DbSession,
    actor: TeamStaff,
) -> None:
    material = (
        await db.execute(select(CourseMaterial).where(CourseMaterial.id == material_id))
    ).scalar_one_or_none()
    if material is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Material não encontrado.",
        )
    await db.delete(material)
    await record_audit(
        db,
        actor_id=actor.id,
        action="academic.material_deleted",
        target=str(material_id),
    )
    await db.commit()
