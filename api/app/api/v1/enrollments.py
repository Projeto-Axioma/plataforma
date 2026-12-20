from collections import defaultdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.deps import AppSettings, CurrentUser, DbSession, require_roles
from app.core.config import Settings
from app.core.rate_limit import document_upload_limiter
from app.models.base import utc_now
from app.models.selection import (
    Application,
    ApplicationStatus,
    Course,
    DocumentReviewStatus,
    EnrollmentDocType,
    EnrollmentDocument,
)
from app.models.user import User, UserRole
from app.schemas.common import StrictSchema
from app.schemas.selection import (
    AdminEnrollmentItemResponse,
    AdminEnrollmentsListResponse,
    EnrollmentDocumentResponse,
    EnrollmentMeResponse,
    ReviewDocumentRequest,
)
from app.services.audit import record_audit
from app.services.selection_helpers import (
    REQUIRED_ENROLLMENT_DOC_TYPES,
    get_courses_map,
    get_current_edition,
    outcome_hidden_from_candidate,
    serialize_admin_application,
    serialize_application,
)
from app.services.storage import (
    delete_enrollment_file,
    download_filename,
    resolve_enrollment_file,
    save_enrollment_file,
)

router = APIRouter(tags=["matrícula"])

EnrollmentReviewers = Annotated[
    User, Depends(require_roles(UserRole.ADM, UserRole.MEMBRO))
]

# O formulário de envio tem um campo de texto (`doc_type`) e um arquivo. Limites baixos
# evitam que alguém mande centenas de partes para gastar memória e disco do servidor.
_UPLOAD_MAX_FILES = 1
_UPLOAD_MAX_FIELDS = 2
_UPLOAD_MAX_FIELD_BYTES = 1024

# Limite por conta para `POST /enrollments/me/documents`. Conferir um PDF ou regravar uma
# imagem gasta processador; três documentos com algumas trocas cabem com folga.
DOCUMENT_UPLOAD_LIMIT = 12
DOCUMENT_UPLOAD_WINDOW_SECONDS = 10 * 60

# Só quem foi convocado (ou já está matriculado) envia documentos.
_UPLOAD_STATUSES = (ApplicationStatus.CONVOCADO, ApplicationStatus.MATRICULADO)

# Fila de matrículas: o que cabe em uma resposta.
_QUEUE_MAX_LIMIT = 200
_QUEUE_STATUSES = [ApplicationStatus.CONVOCADO, ApplicationStatus.MATRICULADO]

# Com a matrícula confirmada, só se troca um documento que a equipe reabriu.
_REOPENED_REVIEW_STATUSES = (
    DocumentReviewStatus.PENDENCIA_CORRECAO,
    DocumentReviewStatus.RECUSADO,
)


class PagedAdminEnrollmentsListResponse(AdminEnrollmentsListResponse):
    """Fila completa (ADM). `total` é o de todas as páginas, não só o desta."""

    limit: int
    offset: int


class ReviewerApplicationResponse(StrictSchema):
    """O que um MEMBRO vê de cada candidato: nome, turma e andamento dos documentos.

    Sem e-mail, data de nascimento, escola, dados do responsável, nota ou anotações.
    """

    id: UUID
    user_name: str
    user_role: UserRole
    assigned_course_name: str | None
    status: ApplicationStatus
    approved_docs_count: int
    total_docs_count: int


class ReviewerEnrollmentItemResponse(StrictSchema):
    application: ReviewerApplicationResponse
    documents: list[EnrollmentDocumentResponse]
    ready_to_confirm: bool


class ReviewerEnrollmentsListResponse(StrictSchema):
    total: int
    limit: int
    offset: int
    items: list[ReviewerEnrollmentItemResponse]


async def _enforce_upload_rate_limit(current_user: CurrentUser) -> User:
    decision = document_upload_limiter.hit(
        f"document-upload:{current_user.id}",
        limit=DOCUMENT_UPLOAD_LIMIT,
        window_seconds=DOCUMENT_UPLOAD_WINDOW_SECONDS,
    )
    if not decision.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Muitos envios de documentos. Aguarde alguns minutos e tente novamente.",
            headers={"Retry-After": str(max(1, decision.retry_after_seconds))},
        )
    return current_user


RateLimitedUploader = Annotated[User, Depends(_enforce_upload_rate_limit)]


def _forbid_upload_outside_convocation() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="O envio de documentos é liberado apenas após a convocação.",
    )


@router.get("/enrollments/me", response_model=EnrollmentMeResponse)
async def get_my_enrollment(
    db: DbSession,
    current_user: CurrentUser,
) -> EnrollmentMeResponse:
    edition = await get_current_edition(db)
    app_res = await db.execute(
        select(Application).where(
            Application.edition_id == edition.id,
            Application.user_id == current_user.id,
        )
    )
    application = app_res.scalar_one_or_none()
    if application is None:
        return EnrollmentMeResponse(
            application=None,
            required_doc_types=REQUIRED_ENROLLMENT_DOC_TYPES,
            documents=[],
        )

    courses_by_id = await get_courses_map(db, edition.id)
    docs_res = await db.execute(
        select(EnrollmentDocument)
        .where(EnrollmentDocument.application_id == application.id)
        .order_by(EnrollmentDocument.doc_type.asc())
    )
    docs = list(docs_res.scalars().all())

    return EnrollmentMeResponse(
        application=serialize_application(
            application, courses_by_id, reveal_results=edition.results_published
        ),
        required_doc_types=REQUIRED_ENROLLMENT_DOC_TYPES,
        documents=[EnrollmentDocumentResponse.model_validate(d) for d in docs],
    )


async def _read_upload_form(
    request: Request, settings: Settings
) -> tuple[EnrollmentDocType, bytes, str | None]:
    """Lê o formulário de envio com limites baixos e devolve tipo, bytes e nome do arquivo.

    O formulário é lido aqui, e não por parâmetros `Form`/`File`, para que a autenticação
    e a conferência da inscrição aconteçam antes de o corpo ser processado.
    """
    try:
        async with request.form(
            max_files=_UPLOAD_MAX_FILES,
            max_fields=_UPLOAD_MAX_FIELDS,
            max_part_size=_UPLOAD_MAX_FIELD_BYTES,
        ) as form:
            raw_doc_type = form.get("doc_type")
            upload = form.get("file")
            if not isinstance(raw_doc_type, str) or not isinstance(upload, UploadFile):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Informe o tipo do documento e envie o arquivo.",
                )
            try:
                doc_type = EnrollmentDocType(raw_doc_type)
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Tipo de documento inválido.",
                ) from exc
            raw_bytes = await upload.read(settings.max_upload_bytes + 1)
            filename = upload.filename
    except StarletteHTTPException as exc:
        if exc.status_code == status.HTTP_400_BAD_REQUEST:
            # Mensagem do Starlette (em inglês): partes demais ou campo grande demais.
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Envio inválido. Envie um único arquivo e o tipo do documento.",
            ) from exc
        raise
    return doc_type, raw_bytes, filename


async def _get_document(
    db: AsyncSession, application_id: UUID, doc_type: EnrollmentDocType, *, lock: bool = False
) -> EnrollmentDocument | None:
    query = select(EnrollmentDocument).where(
        EnrollmentDocument.application_id == application_id,
        EnrollmentDocument.doc_type == doc_type,
    )
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    return (await db.execute(query)).scalar_one_or_none()


def _ensure_can_replace(
    application: Application, document: EnrollmentDocument | None
) -> None:
    """Documento aprovado e matrícula confirmada não se trocam sem a equipe reabrir."""
    if document is not None and document.review_status == DocumentReviewStatus.APROVADO:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Este documento já foi aprovado e não pode ser substituído. Para corrigir, "
                "peça à equipe do projeto que reabra a análise."
            ),
        )
    if application.status == ApplicationStatus.MATRICULADO and (
        document is None or document.review_status not in _REOPENED_REVIEW_STATUSES
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "A matrícula já foi confirmada. Para trocar um documento, peça à equipe "
                "do projeto que reabra a análise."
            ),
        )


@router.post("/enrollments/me/documents", response_model=EnrollmentDocumentResponse)
async def upload_my_enrollment_document(
    request: Request,
    db: DbSession,
    current_user: RateLimitedUploader,
    settings: AppSettings,
) -> EnrollmentDocumentResponse:
    edition = await get_current_edition(db)
    app_res = await db.execute(
        select(Application).where(
            Application.edition_id == edition.id,
            Application.user_id == current_user.id,
        )
    )
    application = app_res.scalar_one_or_none()
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inscrição não encontrada nesta edição.",
        )

    if application.status not in _UPLOAD_STATUSES:
        raise _forbid_upload_outside_convocation()
    # Antes da publicação, a convocação não aparece para o candidato: a resposta é a
    # mesma de quem não foi convocado, para o envio não servir de consulta ao resultado.
    if outcome_hidden_from_candidate(
        application, results_published=edition.results_published
    ):
        raise _forbid_upload_outside_convocation()

    doc_type, raw_bytes, filename = await _read_upload_form(request, settings)

    # Recusa cedo, sem processar o arquivo; a conferência vale de novo sob trava abaixo.
    _ensure_can_replace(application, await _get_document(db, application.id, doc_type))

    # Validar e regravar a imagem gasta processador: fora do laço de eventos.
    storage_key, safe_name, mime_type, size_bytes = await run_in_threadpool(
        save_enrollment_file, raw_bytes, filename, settings
    )

    old_storage_key: str | None = None
    try:
        # Trava a inscrição e o documento: envio, revisão e confirmação não se cruzam.
        application = (
            await db.execute(
                select(Application)
                .where(Application.id == application.id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one()
        # O status pode ter mudado enquanto o arquivo era conferido (desistência, por
        # exemplo): vale o que está no banco agora.
        if application.status not in _UPLOAD_STATUSES or outcome_hidden_from_candidate(
            application, results_published=edition.results_published
        ):
            raise _forbid_upload_outside_convocation()
        document = await _get_document(db, application.id, doc_type, lock=True)
        _ensure_can_replace(application, document)

        if document is None:
            document = EnrollmentDocument(
                application_id=application.id,
                doc_type=doc_type,
                storage_key=storage_key,
                original_filename=safe_name,
                content_type=mime_type,
                size_bytes=size_bytes,
                review_status=DocumentReviewStatus.PENDENTE,
            )
            db.add(document)
        else:
            old_storage_key = document.storage_key
            document.storage_key = storage_key
            document.original_filename = safe_name
            document.content_type = mime_type
            document.size_bytes = size_bytes
            document.review_status = DocumentReviewStatus.PENDENTE
            document.review_note = None
            document.reviewed_by_id = None
            document.reviewed_at = None

        await db.flush()
        await record_audit(
            db,
            actor_id=current_user.id,
            action="enrollment.document_uploaded",
            target=str(document.id),
            metadata={
                "doc_type": doc_type.value,
                "content_type": mime_type,
                "size_bytes": size_bytes,
            },
        )
        await db.commit()
    except IntegrityError as exc:
        # Dois envios do mesmo documento ao mesmo tempo: o outro chegou primeiro.
        await db.rollback()
        delete_enrollment_file(storage_key, settings)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Outro envio deste documento estava em andamento. Tente novamente.",
        ) from exc
    except BaseException:
        # Qualquer falha antes do commit (inclusive cancelamento): o arquivo novo sobra.
        delete_enrollment_file(storage_key, settings)
        raise

    await db.refresh(document)

    if old_storage_key and old_storage_key != storage_key:
        delete_enrollment_file(old_storage_key, settings)

    return EnrollmentDocumentResponse.model_validate(document)


@router.get("/enrollments/documents/{doc_id}/download")
async def download_enrollment_document(
    doc_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
    settings: AppSettings,
) -> FileResponse:
    res = await db.execute(
        select(EnrollmentDocument, Application)
        .join(Application, EnrollmentDocument.application_id == Application.id)
        .where(EnrollmentDocument.id == doc_id)
    )
    row = res.first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Documento não encontrado.",
        )
    document, application = row

    is_owner = application.user_id == current_user.id
    is_reviewer = current_user.role in (UserRole.ADM, UserRole.MEMBRO)
    if not is_owner and not is_reviewer:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não tem permissão para acessar este documento.",
        )

    file_path = resolve_enrollment_file(document.storage_key, settings)

    # Só identificadores: o conteúdo e os nomes ficam fora da trilha de auditoria.
    await record_audit(
        db,
        actor_id=current_user.id,
        action="enrollment.document_downloaded",
        target=str(document.id),
        metadata={
            "application_id": str(application.id),
            "student_user_id": str(application.user_id),
            "doc_type": document.doc_type.value,
            "as_owner": is_owner,
        },
    )
    await db.commit()

    return FileResponse(
        path=file_path,
        media_type=document.content_type,
        filename=download_filename(document.original_filename, document.content_type),
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


def _is_ready_to_confirm(docs: list[EnrollmentDocument]) -> bool:
    docs_by_type = {doc.doc_type: doc for doc in docs}
    return all(
        doc_type in docs_by_type
        and docs_by_type[doc_type].review_status == DocumentReviewStatus.APROVADO
        for doc_type in REQUIRED_ENROLLMENT_DOC_TYPES
    )


def _admin_item(
    application: Application,
    user: User,
    courses_by_id: dict[UUID, Course],
    docs: list[EnrollmentDocument],
) -> AdminEnrollmentItemResponse:
    return AdminEnrollmentItemResponse(
        application=serialize_admin_application(application, user, courses_by_id, docs),
        documents=[EnrollmentDocumentResponse.model_validate(d) for d in docs],
        ready_to_confirm=_is_ready_to_confirm(docs),
    )


def _reviewer_item(
    application: Application,
    user: User,
    courses_by_id: dict[UUID, Course],
    docs: list[EnrollmentDocument],
) -> ReviewerEnrollmentItemResponse:
    assigned_course = (
        courses_by_id.get(application.assigned_course_id)
        if application.assigned_course_id
        else None
    )
    return ReviewerEnrollmentItemResponse(
        application=ReviewerApplicationResponse(
            id=application.id,
            user_name=user.full_name,
            user_role=user.role,
            assigned_course_name=assigned_course.name if assigned_course else None,
            status=application.status,
            approved_docs_count=sum(
                1 for doc in docs if doc.review_status == DocumentReviewStatus.APROVADO
            ),
            total_docs_count=len(docs),
        ),
        documents=[EnrollmentDocumentResponse.model_validate(d) for d in docs],
        ready_to_confirm=_is_ready_to_confirm(docs),
    )


@router.get(
    "/admin/enrollments",
    response_model=PagedAdminEnrollmentsListResponse | ReviewerEnrollmentsListResponse,
)
async def list_admin_enrollments(
    db: DbSession,
    reviewer: EnrollmentReviewers,
    limit: Annotated[int, Query(ge=1, le=_QUEUE_MAX_LIMIT)] = _QUEUE_MAX_LIMIT,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PagedAdminEnrollmentsListResponse | ReviewerEnrollmentsListResponse:
    edition = await get_current_edition(db)
    in_queue = (
        Application.edition_id == edition.id,
        Application.status.in_(_QUEUE_STATUSES),
    )
    total = (
        await db.execute(select(func.count()).select_from(Application).where(*in_queue))
    ).scalar_one()
    rows = (
        await db.execute(
            select(Application, User)
            .join(User, Application.user_id == User.id)
            .where(*in_queue)
            .order_by(Application.status.asc(), User.full_name.asc(), Application.id.asc())
            .limit(limit)
            .offset(offset)
        )
    ).all()

    app_ids = [app.id for app, _ in rows]
    docs_by_app: dict[UUID, list[EnrollmentDocument]] = defaultdict(list)
    if app_ids:
        docs_res = await db.execute(
            select(EnrollmentDocument)
            .where(EnrollmentDocument.application_id.in_(app_ids))
            .order_by(EnrollmentDocument.doc_type.asc())
        )
        for doc in docs_res.scalars().all():
            docs_by_app[doc.application_id].append(doc)

    courses_by_id = await get_courses_map(db, edition.id)

    # A lista mostra dados de menores: quem olhou, quantos e com qual nível de detalhe.
    is_admin = reviewer.role == UserRole.ADM
    await record_audit(
        db,
        actor_id=reviewer.id,
        action="enrollment.listed",
        target=str(edition.id),
        metadata={
            "view": "full" if is_admin else "reduced",
            "total": total,
            "returned": len(rows),
            "limit": limit,
            "offset": offset,
        },
    )
    await db.commit()

    if is_admin:
        return PagedAdminEnrollmentsListResponse(
            total=total,
            limit=limit,
            offset=offset,
            items=[
                _admin_item(app, user, courses_by_id, docs_by_app[app.id])
                for app, user in rows
            ],
        )
    return ReviewerEnrollmentsListResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[
            _reviewer_item(app, user, courses_by_id, docs_by_app[app.id])
            for app, user in rows
        ],
    )


@router.patch(
    "/admin/enrollments/documents/{doc_id}",
    response_model=EnrollmentDocumentResponse,
)
async def review_enrollment_document(
    doc_id: UUID,
    payload: ReviewDocumentRequest,
    db: DbSession,
    reviewer: EnrollmentReviewers,
) -> EnrollmentDocumentResponse:
    application_id = (
        await db.execute(
            select(EnrollmentDocument.application_id).where(EnrollmentDocument.id == doc_id)
        )
    ).scalar_one_or_none()
    document = None
    if application_id is not None:
        # Mesma ordem de travas do envio e da confirmação: inscrição, depois documento.
        # Assim a confirmação não lê um parecer antigo enquanto este é gravado.
        await db.execute(
            select(Application.id).where(Application.id == application_id).with_for_update()
        )
        res = await db.execute(
            select(EnrollmentDocument)
            .where(EnrollmentDocument.id == doc_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        document = res.scalar_one_or_none()
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Documento não encontrado.",
        )

    previous_status = document.review_status
    next_status = DocumentReviewStatus(payload.review_status)
    document.review_status = next_status
    document.review_note = payload.review_note
    document.reviewed_by_id = reviewer.id
    document.reviewed_at = utc_now()

    await record_audit(
        db,
        actor_id=reviewer.id,
        action="enrollment.document_reviewed",
        target=str(document.id),
        metadata={
            "doc_type": document.doc_type.value,
            "review_status": next_status.value,
            "previous_review_status": previous_status.value,
        },
    )
    await db.commit()
    await db.refresh(document)
    return EnrollmentDocumentResponse.model_validate(document)


@router.post(
    "/admin/enrollments/{application_id}/confirm",
    response_model=AdminEnrollmentItemResponse | ReviewerEnrollmentItemResponse,
)
async def confirm_enrollment(
    application_id: UUID,
    db: DbSession,
    reviewer: EnrollmentReviewers,
) -> AdminEnrollmentItemResponse | ReviewerEnrollmentItemResponse:
    # Trava a inscrição: um envio de documento em andamento termina antes da conferência.
    res = await db.execute(
        select(Application, User)
        .join(User, Application.user_id == User.id)
        .where(Application.id == application_id)
        .with_for_update(of=Application)
        .execution_options(populate_existing=True)
    )
    row = res.first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inscrição não encontrada.",
        )
    application, target_user = row

    if application.status not in (
        ApplicationStatus.CONVOCADO,
        ApplicationStatus.MATRICULADO,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Apenas inscrições convocadas podem ter matrícula confirmada.",
        )

    # Os documentos também travados (depois da inscrição, como no envio e na revisão):
    # um parecer gravado agora termina antes, e a conferência lê o estado atual.
    docs_res = await db.execute(
        select(EnrollmentDocument)
        .where(EnrollmentDocument.application_id == application.id)
        .order_by(EnrollmentDocument.doc_type.asc())
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    docs = list(docs_res.scalars().all())
    if not _is_ready_to_confirm(docs):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Aprove todos os 3 documentos obrigatórios (identidade, comprovante escolar "
                "e termo assinado) antes de confirmar a matrícula."
            ),
        )

    previous_role = target_user.role
    application.status = ApplicationStatus.MATRICULADO
    if target_user.role == UserRole.PUBLICO:
        target_user.role = UserRole.ALUNO

    await record_audit(
        db,
        actor_id=reviewer.id,
        action="enrollment.confirmed",
        target=str(application.id),
        metadata={
            "student_user_id": str(target_user.id),
            "previous_role": previous_role.value,
            "new_role": target_user.role.value,
        },
    )
    await db.commit()
    await db.refresh(application)
    await db.refresh(target_user)

    courses_by_id = await get_courses_map(db, application.edition_id)
    if reviewer.role == UserRole.ADM:
        return _admin_item(application, target_user, courses_by_id, docs)
    return _reviewer_item(application, target_user, courses_by_id, docs)
