from collections import defaultdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import AppSettings, CurrentUser, DbSession, require_roles
from app.core.rate_limit import application_create_limiter
from app.core.security import ensure_utc
from app.models.base import utc_now
from app.models.edition import Edition
from app.models.selection import (
    Application,
    ApplicationStatus,
    Course,
    CourseModality,
    EnrollmentDocument,
    ExamAnswer,
    ExamQuestion,
)
from app.models.user import User, UserRole
from app.schemas.selection import (
    REGULATION_VERSION,
    AdminApplicationItemResponse,
    AdminApplicationsListResponse,
    AdminApplicationUpdateRequest,
    AdminEditionUpdateRequest,
    AdminExamQuestionResponse,
    AdminExamQuestionUpdateResponse,
    ApplicationCreateRequest,
    ApplicationMeResponse,
    ApplicationResponse,
    CourseDemandResponse,
    CoursePublic,
    ExamQuestionCreateRequest,
    ExamQuestionUpdateRequest,
    ExamRequirementResponse,
    ModalityExamRequirementResponse,
    RankingRunRequest,
    RankingRunResponse,
    ResultsPublicationRequest,
    SelectionCurrentResponse,
    SelectionEditionPublic,
    SupervisorApplicationsListResponse,
)
from app.services.applications_sheets import schedule_applications_sync
from app.services.audit import record_audit
from app.services.exam_grading import finalize_pending_attempts, regrade_edition_attempts
from app.services.ranking import run_edition_ranking
from app.services.selection_helpers import (
    clear_exam_requirement,
    compute_exam_demand,
    disqualify_absent_candidates,
    get_courses_map,
    get_current_edition,
    record_exam_requirement,
    returning_enrollment_verified,
    serialize_admin_application,
    serialize_application,
    serialize_supervisor_application,
)

router = APIRouter(tags=["seleção"])

AdmUser = Annotated[User, Depends(require_roles(UserRole.ADM))]
SelectionReaders = Annotated[
    User, Depends(require_roles(UserRole.ADM, UserRole.SUPERVISOR))
]
Applicants = Annotated[
    User, Depends(require_roles(UserRole.PUBLICO, UserRole.ALUNO, UserRole.ADM))
]

# Limite por conta para `POST /selection/applications`. Uma conta só tem uma inscrição
# por edição; o limite corta automação que martela a rota. Não há limite por IP: escolas
# inscrevem turmas inteiras atrás do mesmo endereço.
APPLICATION_CREATE_LIMIT = 10
APPLICATION_CREATE_WINDOW_SECONDS = 60 * 60


async def _enforce_application_rate_limit(current_user: Applicants) -> User:
    decision = application_create_limiter.hit(
        f"application-create:{current_user.id}",
        limit=APPLICATION_CREATE_LIMIT,
        window_seconds=APPLICATION_CREATE_WINDOW_SECONDS,
    )
    if not decision.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Muitas tentativas de inscrição. Aguarde alguns minutos.",
            headers={"Retry-After": str(max(1, decision.retry_after_seconds))},
        )
    return current_user


RateLimitedApplicant = Annotated[User, Depends(_enforce_application_rate_limit)]


async def _get_edition_or_404(
    db: DbSession, edition_id: UUID, *, lock: bool = False
) -> Edition:
    query = select(Edition).where(Edition.id == edition_id)
    if lock:
        # Abrir a prova, publicar o resultado e classificar conferem o estado um do
        # outro: com a trava, duas dessas mudanças ao mesmo tempo não passam juntas
        # (prova aberta com resultado publicado reabriria o gabarito).
        query = query.with_for_update().execution_options(populate_existing=True)
    res = await db.execute(query)
    edition = res.scalar_one_or_none()
    if edition is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Edição não encontrada.",
        )
    return edition


@router.get("/selection/current", response_model=SelectionCurrentResponse)
async def get_current_selection_info(
    db: DbSession,
    _user: CurrentUser,
) -> SelectionCurrentResponse:
    edition = await get_current_edition(db)
    courses_res = await db.execute(
        select(Course)
        .where(Course.edition_id == edition.id, Course.is_active.is_(True))
        .order_by(Course.modality.asc(), Course.slug.asc())
    )
    courses = list(courses_res.scalars().all())

    q_res = await db.execute(
        select(
            func.count(ExamQuestion.id),
            func.coalesce(func.sum(ExamQuestion.points), 0.0),
        ).where(
            ExamQuestion.edition_id == edition.id,
            ExamQuestion.is_published.is_(True),
        )
    )
    q_count, total_pts = q_res.one()

    return SelectionCurrentResponse(
        edition=SelectionEditionPublic.model_validate(edition),
        courses=[CoursePublic.model_validate(course) for course in courses],
        published_questions_count=int(q_count or 0),
        total_exam_points=round(float(total_pts or 0.0), 2),
    )


@router.get("/selection/applications/me", response_model=ApplicationMeResponse)
async def get_my_application(
    db: DbSession,
    current_user: CurrentUser,
) -> ApplicationMeResponse:
    edition = await get_current_edition(db)
    res = await db.execute(
        select(Application).where(
            Application.edition_id == edition.id,
            Application.user_id == current_user.id,
        )
    )
    application = res.scalar_one_or_none()
    if application is None:
        return ApplicationMeResponse(application=None)

    courses_by_id = await get_courses_map(db, edition.id)
    return ApplicationMeResponse(
        application=serialize_application(
            application,
            courses_by_id,
            reveal_results=edition.results_published,
        )
    )


@router.post(
    "/selection/applications",
    response_model=ApplicationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_application(
    payload: ApplicationCreateRequest,
    db: DbSession,
    current_user: RateLimitedApplicant,
    settings: AppSettings,
    background_tasks: BackgroundTasks,
) -> ApplicationResponse:
    edition = await get_current_edition(db)
    # Trava compartilhada na edição: se o ADM estiver encerrando as inscrições
    # (que conta a demanda sob trava exclusiva para decidir se haverá prova),
    # esta inscrição espera e relê o estado; assim nenhuma inscrição entra depois
    # da contagem nem fica de fora dela.
    edition = (
        await db.execute(
            select(Edition)
            .where(Edition.id == edition.id)
            .with_for_update(read=True)
            .execution_options(populate_existing=True)
        )
    ).scalar_one()
    if not edition.registration_open:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="As inscrições desta edição não estão abertas no momento.",
        )

    existing_res = await db.execute(
        select(Application).where(
            Application.edition_id == edition.id,
            Application.user_id == current_user.id,
        )
    )
    if existing_res.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Você já possui uma inscrição registrada nesta edição.",
        )

    courses_by_id = await get_courses_map(db, edition.id)

    first_choice_id: UUID | None = None
    second_choice_id: UUID | None = None

    if payload.modality == CourseModality.EXTENSIVO:
        first = (
            courses_by_id.get(payload.first_choice_course_id)
            if payload.first_choice_course_id
            else None
        )
        second = (
            courses_by_id.get(payload.second_choice_course_id)
            if payload.second_choice_course_id
            else None
        )
        if (
            first is None
            or not first.is_active
            or first.modality != CourseModality.EXTENSIVO
            or second is None
            or not second.is_active
            or second.modality != CourseModality.EXTENSIVO
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selecione cursos extensivos válidos para 1ª e 2ª opção.",
            )
        first_choice_id = first.id
        second_choice_id = second.id
    else:
        minicurso = next(
            (
                c
                for c in courses_by_id.values()
                if c.is_active and c.modality == CourseModality.MINICURSO
            ),
            None,
        )
        first_choice_id = minicurso.id if minicurso else None
        second_choice_id = None

    # Reingresso é autodeclarado: confere se há matrícula em outra edição e, sem ela,
    # marca como não verificado para a equipe conferir (EXM-04).
    returning_verified: bool | None = None
    if payload.is_returning_student:
        returning_verified = await returning_enrollment_verified(
            db, user_id=current_user.id, edition_id=edition.id
        )

    # As declarações valem a partir deste momento; o servidor registra data e hora.
    declared_at = utc_now()
    application = Application(
        edition_id=edition.id,
        user_id=current_user.id,
        modality=payload.modality,
        is_returning_student=payload.is_returning_student,
        returning_verified=returning_verified,
        first_choice_course_id=first_choice_id,
        second_choice_course_id=second_choice_id,
        wants_both_courses=payload.wants_both_courses,
        school_name=payload.school_name,
        school_type=payload.school_type,
        grade_level=payload.grade_level,
        birth_date=payload.birth_date,
        city=payload.city,
        neighborhood=payload.neighborhood,
        available_saturdays=payload.available_saturdays,
        partner_institution=payload.partner_institution,
        achievements=payload.achievements,
        guardian_name=payload.guardian_name,
        guardian_email=str(payload.guardian_email) if payload.guardian_email else None,
        previous_edition_note=payload.previous_edition_note,
        regulation_accepted_at=declared_at,
        guardian_consent_at=declared_at if payload.is_minor() else None,
        status=ApplicationStatus.INSCRITO,
    )
    db.add(application)
    try:
        await db.flush()
        await record_audit(
            db,
            actor_id=current_user.id,
            action="selection.application_created",
            target=str(application.id),
            metadata={
                "edition_code": edition.code,
                "modality": payload.modality.value,
                "wants_both_courses": payload.wants_both_courses,
                "is_returning_student": payload.is_returning_student,
                "returning_verified": returning_verified,
                "regulation_version": REGULATION_VERSION,
                "regulation_accepted": True,
                "guardian_consent": application.guardian_consent_at is not None,
            },
        )
        await db.commit()
    except IntegrityError:
        # Duas inscrições simultâneas da mesma conta: a inscrição é única por edição.
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Você já possui uma inscrição registrada nesta edição.",
        ) from None
    await db.refresh(application)
    schedule_applications_sync(
        background_tasks, db, edition, settings, actor_id=current_user.id
    )

    return serialize_application(
        application, courses_by_id, reveal_results=edition.results_published
    )


@router.patch(
    "/admin/selection/editions/{edition_id}", response_model=SelectionEditionPublic
)
async def update_edition_settings(
    edition_id: UUID,
    payload: AdminEditionUpdateRequest,
    db: DbSession,
    admin: AdmUser,
) -> SelectionEditionPublic:
    edition = await _get_edition_or_404(db, edition_id, lock=True)

    if payload.exam_open is True and not edition.exam_open and edition.results_published:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "O resultado desta edição já foi publicado. Retire a publicação "
                "antes de reabrir a prova."
            ),
        )

    fields_set = payload.model_fields_set
    new_starts_at = (
        payload.exam_starts_at if "exam_starts_at" in fields_set else edition.exam_starts_at
    )
    new_ends_at = (
        payload.exam_ends_at if "exam_ends_at" in fields_set else edition.exam_ends_at
    )
    if (
        new_starts_at is not None
        and new_ends_at is not None
        and ensure_utc(new_starts_at) >= ensure_utc(new_ends_at)
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="O fim da janela da prova deve ser posterior ao início.",
        )

    changes: dict[str, object] = {}
    if payload.status is not None and payload.status != edition.status:
        changes["status"] = {"from": edition.status, "to": payload.status}
        edition.status = payload.status
    if (
        payload.registration_open is not None
        and payload.registration_open != edition.registration_open
    ):
        changes["registration_open"] = payload.registration_open
        edition.registration_open = payload.registration_open
        if payload.registration_open:
            # Inscrições reabertas: a decisão sobre a prova volta a ficar pendente.
            edition.registration_closed_at = None
            clear_exam_requirement(edition)
        else:
            edition.registration_closed_at = utc_now()
            # Encerrar as inscrições decide, por modalidade, se haverá prova (3.3).
            changes["exam_required"] = await record_exam_requirement(db, edition)
    if payload.exam_open is not None and payload.exam_open != edition.exam_open:
        changes["exam_open"] = payload.exam_open
        edition.exam_open = payload.exam_open
    if (
        payload.exam_duration_minutes is not None
        and payload.exam_duration_minutes != edition.exam_duration_minutes
    ):
        changes["exam_duration_minutes"] = payload.exam_duration_minutes
        edition.exam_duration_minutes = payload.exam_duration_minutes
    for field_name, new_value in (
        ("exam_starts_at", new_starts_at),
        ("exam_ends_at", new_ends_at),
    ):
        current_value = getattr(edition, field_name)
        current_utc = ensure_utc(current_value) if current_value is not None else None
        new_utc = ensure_utc(new_value) if new_value is not None else None
        if new_utc != current_utc:
            changes[field_name] = new_utc.isoformat() if new_utc is not None else None
            setattr(edition, field_name, new_utc)

    if changes.get("exam_open") is False:
        # Fechar a prova encerra as tentativas em curso: as respostas salvas contam.
        changes["attempts_finalized"] = await finalize_pending_attempts(db, edition)

    if changes:
        await record_audit(
            db,
            actor_id=admin.id,
            action="selection.edition_updated",
            target=str(edition.id),
            metadata=changes,
        )
        await db.commit()
        await db.refresh(edition)

    return SelectionEditionPublic.model_validate(edition)


@router.get(
    "/admin/selection/editions/{edition_id}/exam-requirement",
    response_model=ExamRequirementResponse,
)
async def get_exam_requirement(
    edition_id: UUID,
    db: DbSession,
    _viewer: SelectionReaders,
) -> ExamRequirementResponse:
    """Haverá prova em cada modalidade? Mostra a decisão gravada e a conta de agora."""
    edition = await _get_edition_or_404(db, edition_id)
    demand = await compute_exam_demand(db, edition)
    return ExamRequirementResponse(
        registration_open=edition.registration_open,
        modalities=[
            ModalityExamRequirementResponse(
                modality=item.modality,
                applicants=item.applicants,
                vacancies=item.vacancies,
                exam_required_now=item.exam_required,
                exam_required=(
                    edition.minicurso_exam_required
                    if item.modality == CourseModality.MINICURSO
                    else edition.extensivo_exam_required
                ),
                has_attempts=item.has_attempts,
                courses=[
                    CourseDemandResponse(
                        course_id=cd.course.id,
                        slug=cd.course.slug,
                        name=cd.course.name,
                        capacity=cd.course.capacity,
                        demand=cd.demand,
                    )
                    for cd in item.courses
                ],
            )
            for item in demand.values()
        ],
    )


@router.post(
    "/admin/selection/editions/{edition_id}/results",
    response_model=SelectionEditionPublic,
)
async def publish_edition_results(
    edition_id: UUID,
    payload: ResultsPublicationRequest,
    db: DbSession,
    admin: AdmUser,
    settings: AppSettings,
    background_tasks: BackgroundTasks,
) -> SelectionEditionPublic:
    """Publica (ou retira) nota e classificação para os candidatos da edição."""
    edition = await _get_edition_or_404(db, edition_id, lock=True)

    if payload.published and edition.exam_open:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Feche a prova antes de publicar o resultado.",
        )

    if payload.published != edition.results_published:
        edition.results_published = payload.published
        metadata: dict[str, object] = {"edition_code": edition.code}
        if payload.published:
            # Ausente na prova vira "não selecionado" (seção 3.3).
            metadata["attempts_finalized"] = await finalize_pending_attempts(db, edition)
            metadata["absent_disqualified"] = await disqualify_absent_candidates(
                db, edition
            )
        await record_audit(
            db,
            actor_id=admin.id,
            action=(
                "selection.results_published"
                if payload.published
                else "selection.results_unpublished"
            ),
            target=str(edition.id),
            metadata=metadata,
        )
        await db.commit()
        await db.refresh(edition)
        schedule_applications_sync(background_tasks, db, edition, settings, actor_id=admin.id)

    return SelectionEditionPublic.model_validate(edition)


@router.get(
    "/admin/selection/applications",
    response_model=AdminApplicationsListResponse | SupervisorApplicationsListResponse,
)
async def list_admin_applications(
    db: DbSession,
    viewer: SelectionReaders,
    modality: CourseModality | None = None,
    status_filter: Annotated[ApplicationStatus | None, Query(alias="status")] = None,
    returning_only: bool | None = None,
) -> AdminApplicationsListResponse | SupervisorApplicationsListResponse:
    edition = await get_current_edition(db)
    query = select(Application, User).join(User, Application.user_id == User.id).where(
        Application.edition_id == edition.id
    )
    if modality is not None:
        query = query.where(Application.modality == modality)
    if status_filter is not None:
        query = query.where(Application.status == status_filter)
    if returning_only is True:
        query = query.where(Application.is_returning_student.is_(True))

    query = query.order_by(
        Application.ranking_position.asc().nulls_last(),
        Application.exam_score.desc().nulls_last(),
        Application.created_at.asc(),
    )
    rows = (await db.execute(query)).all()
    courses_by_id = await get_courses_map(db, edition.id)

    # Dados pessoais e documentos só para a coordenação (Regulamento, seção 10).
    if viewer.role != UserRole.ADM:
        reduced = [
            serialize_supervisor_application(app, user, courses_by_id)
            for app, user in rows
        ]
        return SupervisorApplicationsListResponse(total=len(reduced), items=reduced)

    app_ids = [app.id for app, _ in rows]
    docs_by_app: dict[UUID, list[EnrollmentDocument]] = defaultdict(list)
    if app_ids:
        docs_res = await db.execute(
            select(EnrollmentDocument).where(
                EnrollmentDocument.application_id.in_(app_ids)
            )
        )
        for doc in docs_res.scalars().all():
            docs_by_app[doc.application_id].append(doc)

    items = [
        serialize_admin_application(app, user, courses_by_id, docs_by_app[app.id])
        for app, user in rows
    ]
    return AdminApplicationsListResponse(total=len(items), items=items)


@router.patch(
    "/admin/selection/applications/{application_id}",
    response_model=AdminApplicationItemResponse,
)
async def update_admin_application(
    application_id: UUID,
    payload: AdminApplicationUpdateRequest,
    db: DbSession,
    admin: AdmUser,
    settings: AppSettings,
    background_tasks: BackgroundTasks,
) -> AdminApplicationItemResponse:
    res = await db.execute(
        select(Application, User)
        .join(User, Application.user_id == User.id)
        .where(Application.id == application_id)
    )
    row = res.first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inscrição não encontrada.",
        )
    application, user = row
    # Trava a edição (a mesma trava da classificação) e relê a inscrição, para que
    # uma alteração manual não seja sobrescrita por uma reexecução simultânea.
    edition = await _get_edition_or_404(db, application.edition_id, lock=True)
    application = (
        await db.execute(
            select(Application)
            .where(Application.id == application.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one()
    courses_by_id = await get_courses_map(db, application.edition_id)

    if payload.assigned_course_id is not None:
        course = courses_by_id.get(payload.assigned_course_id)
        if course is None or not course.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Curso selecionado não pertence a esta edição.",
            )
        application.assigned_course_id = course.id

    if "assigned_second_course_id" in payload.model_fields_set:
        second_id = payload.assigned_second_course_id
        if second_id is not None:
            second = courses_by_id.get(second_id)
            if (
                second is None
                or not second.is_active
                or second.modality != CourseModality.EXTENSIVO
                or second.id == application.assigned_course_id
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        "O segundo curso deve ser um curso longo desta edição, "
                        "diferente da turma atribuída."
                    ),
                )
        application.assigned_second_course_id = second_id

    if payload.status is not None:
        if payload.status == ApplicationStatus.CONVOCADO and application.assigned_course_id is None:
            if application.first_choice_course_id in courses_by_id:
                application.assigned_course_id = application.first_choice_course_id
                # Reingressante que pediu dois cursos longos: ocupa vagas à parte e
                # não está sujeito ao limite de cada curso (seção 3.7).
                if (
                    application.is_returning_student
                    and application.wants_both_courses
                    and application.assigned_second_course_id is None
                    and application.second_choice_course_id in courses_by_id
                ):
                    application.assigned_second_course_id = (
                        application.second_choice_course_id
                    )
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Informe a turma atribuída ao convocar o candidato.",
                )
        application.status = payload.status

    if (
        application.assigned_second_course_id is not None
        and application.assigned_second_course_id == application.assigned_course_id
    ):
        application.assigned_second_course_id = None

    if "admin_notes" in payload.model_fields_set:
        application.admin_notes = payload.admin_notes

    if payload.city is not None:
        application.city = payload.city
    if payload.neighborhood is not None:
        application.neighborhood = payload.neighborhood

    await record_audit(
        db,
        actor_id=admin.id,
        action="selection.application_updated",
        target=str(application.id),
        metadata={
            # Só que houve a correção: o lugar é dado pessoal e fica fora da auditoria.
            "origin_corrected": bool(payload.city or payload.neighborhood),
            "status": application.status.value,
            "assigned_course_id": (
                str(application.assigned_course_id)
                if application.assigned_course_id
                else None
            ),
            "assigned_second_course_id": (
                str(application.assigned_second_course_id)
                if application.assigned_second_course_id
                else None
            ),
            "is_returning_student": application.is_returning_student,
        },
    )
    await db.commit()
    await db.refresh(application)
    schedule_applications_sync(background_tasks, db, edition, settings, actor_id=admin.id)

    docs_res = await db.execute(
        select(EnrollmentDocument).where(
            EnrollmentDocument.application_id == application.id
        )
    )
    return serialize_admin_application(
        application, user, courses_by_id, list(docs_res.scalars().all())
    )


@router.post(
    "/admin/selection/editions/{edition_id}/run-ranking",
    response_model=RankingRunResponse,
)
async def execute_ranking(
    edition_id: UUID,
    db: DbSession,
    admin: AdmUser,
    settings: AppSettings,
    background_tasks: BackgroundTasks,
    payload: RankingRunRequest | None = None,
) -> RankingRunResponse:
    edition = await _get_edition_or_404(db, edition_id, lock=True)

    if edition.exam_open:
        # Com a prova aberta ainda há quem esteja fazendo a prova: o ranking sairia
        # incompleto e as tentativas em andamento seriam corrigidas no meio.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Feche a prova antes de executar a classificação.",
        )

    summary = await run_edition_ranking(db, edition)

    await record_audit(
        db,
        actor_id=admin.id,
        action="selection.ranking_executed",
        target=str(edition.id),
        metadata={
            "convocados_minicurso": summary.convocados_minicurso,
            "convocados_extensivo": summary.convocados_extensivo,
            "lista_espera": summary.lista_espera,
            "course_allocations": summary.course_allocations,
            "attempts_finalized": summary.attempts_finalized,
            "seat_holders_kept": summary.seat_holders_kept,
            "double_course_allocations": summary.double_course_allocations,
            "exam_required": summary.exam_required,
            # Sorteio de desempate: com a semente, qualquer pessoa refaz a ordem
            # (SHA-256 de "<semente>:<id da inscrição>", do menor para o maior).
            "tiebreak_method": "sha256(seed:application_id)",
            "tiebreak_seeds": summary.tiebreak_seeds,
            "tiebreak_seeds_created": summary.seeds_created,
        },
    )
    await db.commit()
    schedule_applications_sync(background_tasks, db, edition, settings, actor_id=admin.id)

    return RankingRunResponse(
        convocados_minicurso=summary.convocados_minicurso,
        convocados_extensivo=summary.convocados_extensivo,
        lista_espera=summary.lista_espera,
        course_allocations=summary.course_allocations,
        attempts_finalized=summary.attempts_finalized,
        tiebreak_seeds=summary.tiebreak_seeds,
        seat_holders_kept=summary.seat_holders_kept,
        double_course_allocations=summary.double_course_allocations,
        exam_required=summary.exam_required,
    )


@router.get(
    "/admin/selection/questions", response_model=list[AdminExamQuestionResponse]
)
async def list_admin_questions(
    db: DbSession,
    _admin: AdmUser,
) -> list[AdminExamQuestionResponse]:
    edition = await get_current_edition(db)
    res = await db.execute(
        select(ExamQuestion)
        .where(ExamQuestion.edition_id == edition.id)
        .order_by(ExamQuestion.order_index.asc(), ExamQuestion.created_at.asc())
    )
    return [AdminExamQuestionResponse.model_validate(q) for q in res.scalars().all()]


@router.post(
    "/admin/selection/questions",
    response_model=AdminExamQuestionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_admin_question(
    payload: ExamQuestionCreateRequest,
    db: DbSession,
    admin: AdmUser,
) -> AdminExamQuestionResponse:
    edition = await get_current_edition(db)
    question = ExamQuestion(
        edition_id=edition.id,
        order_index=payload.order_index,
        statement=payload.statement,
        options_json=payload.options_json,
        correct_option=payload.correct_option,
        points=payload.points,
        is_published=payload.is_published,
        is_annulled=False,
    )
    db.add(question)
    await db.flush()

    await record_audit(
        db,
        actor_id=admin.id,
        action="selection.question_created",
        target=str(question.id),
        metadata={"edition_code": edition.code, "order_index": question.order_index},
    )
    await db.commit()
    await db.refresh(question)
    return AdminExamQuestionResponse.model_validate(question)


@router.patch(
    "/admin/selection/questions/{question_id}",
    response_model=AdminExamQuestionUpdateResponse,
)
async def update_admin_question(
    question_id: UUID,
    payload: ExamQuestionUpdateRequest,
    db: DbSession,
    admin: AdmUser,
) -> AdminExamQuestionUpdateResponse:
    res = await db.execute(select(ExamQuestion).where(ExamQuestion.id == question_id))
    question = res.scalar_one_or_none()
    if question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Questão não encontrada.",
        )

    affects_scores = False
    for field_name in ("correct_option", "points", "is_annulled", "is_published"):
        new_value = getattr(payload, field_name)
        if new_value is not None and new_value != getattr(question, field_name):
            affects_scores = True

    if payload.order_index is not None:
        question.order_index = payload.order_index
    if payload.statement is not None:
        question.statement = payload.statement
    if payload.options_json is not None:
        question.options_json = payload.options_json
    if payload.correct_option is not None:
        question.correct_option = payload.correct_option
    if payload.points is not None:
        question.points = payload.points
    if payload.is_annulled is not None:
        question.is_annulled = payload.is_annulled
    if payload.is_published is not None:
        question.is_published = payload.is_published

    regraded_count = 0
    if affects_scores:
        regraded_count = await regrade_edition_attempts(db, question.edition_id)

    await record_audit(
        db,
        actor_id=admin.id,
        action="selection.question_updated",
        target=str(question.id),
        metadata={
            "is_annulled": question.is_annulled,
            "is_published": question.is_published,
            "regraded_attempts": regraded_count,
        },
    )
    await db.commit()
    await db.refresh(question)

    base = AdminExamQuestionResponse.model_validate(question)
    return AdminExamQuestionUpdateResponse(
        **base.model_dump(),
        regraded_attempts=regraded_count,
    )


@router.delete(
    "/admin/selection/questions/{question_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_admin_question(
    question_id: UUID,
    db: DbSession,
    admin: AdmUser,
) -> None:
    res = await db.execute(select(ExamQuestion).where(ExamQuestion.id == question_id))
    question = res.scalar_one_or_none()
    if question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Questão não encontrada.",
        )

    ans_res = await db.execute(
        select(ExamAnswer.id).where(ExamAnswer.question_id == question.id).limit(1)
    )
    if ans_res.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Não é possível excluir uma questão que já possui respostas enviadas. "
                "Use a opção de anular questão."
            ),
        )

    await db.delete(question)
    await record_audit(
        db,
        actor_id=admin.id,
        action="selection.question_deleted",
        target=str(question.id),
    )
    await db.commit()
