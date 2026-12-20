from collections import defaultdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.api.deps import AppSettings, CurrentUser, DbSession, require_roles
from app.models.base import utc_now
from app.models.selection import (
    Application,
    ApplicationStatus,
    DocumentReviewStatus,
    EnrollmentDocType,
    EnrollmentDocument,
)
from app.models.user import User, UserRole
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
        application=serialize_application(application, courses_by_id),
        required_doc_types=REQUIRED_ENROLLMENT_DOC_TYPES,
        documents=[EnrollmentDocumentResponse.model_validate(d) for d in docs],
    )


@router.post("/enrollments/me/documents", response_model=EnrollmentDocumentResponse)
async def upload_my_enrollment_document(
    doc_type: Annotated[EnrollmentDocType, Form()],
    file: Annotated[UploadFile, File()],
    db: DbSession,
    current_user: CurrentUser,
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

    if application.status not in (
        ApplicationStatus.CONVOCADO,
        ApplicationStatus.MATRICULADO,
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="O envio de documentos é liberado apenas após a convocação.",
        )

    raw_bytes = await file.read(settings.max_upload_bytes + 1)
    storage_key, safe_name, mime_type, size_bytes = save_enrollment_file(
        raw_bytes, file.filename, settings
    )

    existing_res = await db.execute(
        select(EnrollmentDocument).where(
            EnrollmentDocument.application_id == application.id,
            EnrollmentDocument.doc_type == doc_type,
        )
    )
    document = existing_res.scalar_one_or_none()
    old_storage_key: str | None = None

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


@router.get("/admin/enrollments", response_model=AdminEnrollmentsListResponse)
async def list_admin_enrollments(
    db: DbSession,
    _reviewer: EnrollmentReviewers,
) -> AdminEnrollmentsListResponse:
    edition = await get_current_edition(db)
    rows = (
        await db.execute(
            select(Application, User)
            .join(User, Application.user_id == User.id)
            .where(
                Application.edition_id == edition.id,
                Application.status.in_(
                    [ApplicationStatus.CONVOCADO, ApplicationStatus.MATRICULADO]
                ),
            )
            .order_by(Application.status.asc(), User.full_name.asc())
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
    items: list[AdminEnrollmentItemResponse] = []
    for app, user in rows:
        docs = docs_by_app[app.id]
        items.append(
            AdminEnrollmentItemResponse(
                application=serialize_admin_application(app, user, courses_by_id, docs),
                documents=[EnrollmentDocumentResponse.model_validate(d) for d in docs],
                ready_to_confirm=_is_ready_to_confirm(docs),
            )
        )

    return AdminEnrollmentsListResponse(total=len(items), items=items)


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
    res = await db.execute(
        select(EnrollmentDocument).where(EnrollmentDocument.id == doc_id)
    )
    document = res.scalar_one_or_none()
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Documento não encontrado.",
        )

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
        },
    )
    await db.commit()
    await db.refresh(document)
    return EnrollmentDocumentResponse.model_validate(document)


@router.post(
    "/admin/enrollments/{application_id}/confirm",
    response_model=AdminEnrollmentItemResponse,
)
async def confirm_enrollment(
    application_id: UUID,
    db: DbSession,
    reviewer: EnrollmentReviewers,
) -> AdminEnrollmentItemResponse:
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
    application, target_user = row

    if application.status not in (
        ApplicationStatus.CONVOCADO,
        ApplicationStatus.MATRICULADO,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Apenas inscrições convocadas podem ter matrícula confirmada.",
        )

    docs_res = await db.execute(
        select(EnrollmentDocument)
        .where(EnrollmentDocument.application_id == application.id)
        .order_by(EnrollmentDocument.doc_type.asc())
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
    return AdminEnrollmentItemResponse(
        application=serialize_admin_application(
            application, target_user, courses_by_id, docs
        ),
        documents=[EnrollmentDocumentResponse.model_validate(d) for d in docs],
        ready_to_confirm=True,
    )
