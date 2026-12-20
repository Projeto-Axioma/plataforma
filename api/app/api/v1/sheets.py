from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select

from app.api.deps import AppSettings, DbSession, require_roles
from app.models.base import utc_now
from app.models.selection import Course
from app.models.user import User, UserRole
from app.schemas.academic import (
    GradeDiffChangePublic,
    SheetsPullApplyRequest,
    SheetsPullApplyResponse,
    SheetsPullPreviewRequest,
    SheetsPullPreviewResponse,
    SheetsPushResponse,
    SheetsStatusResponse,
)
from app.services.audit import record_audit
from app.services.sheets_sync import (
    apply_grades_import_diff,
    build_course_table,
    build_grades_import_diff,
    export_course_csv,
    parse_csv_rows,
    pull_rows_from_google_sheets,
    push_course_to_google_sheets,
    safe_filename_part,
)

router = APIRouter(prefix="/academic", tags=["google sheets"])

TeamStaff = Annotated[User, Depends(require_roles(UserRole.ADM, UserRole.MEMBRO))]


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


@router.get("/sheets/status", response_model=SheetsStatusResponse)
async def get_sheets_status(
    settings: AppSettings,
    _staff: TeamStaff,
) -> SheetsStatusResponse:
    sa_info = settings.load_service_account_info()
    return SheetsStatusResponse(
        configured=sa_info is not None,
        service_account_email=str(sa_info["client_email"]) if sa_info else None,
    )


@router.get("/courses/{course_id}/sheets/export.csv")
async def export_course_sheets_csv(
    course_id: UUID,
    db: DbSession,
    actor: TeamStaff,
) -> Response:
    course = await _get_course_or_404(db, course_id)
    rows, _ = await build_course_table(db, course)
    csv_body = export_course_csv(rows)
    # O CSV leva e-mail, nome e notas dos alunos: a exportação fica registrada. Só
    # identificadores e contagem, sem o conteúdo (canal padrão da requisição).
    await record_audit(
        db,
        actor_id=actor.id,
        action="sheets.csv_exported",
        target=str(course.id),
        metadata={"students": max(len(rows) - 1, 0), "columns": len(rows[0]) if rows else 0},
    )
    await db.commit()
    filename = safe_filename_part(course.slug, fallback="turma")
    return Response(
        content=csv_body.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="axioma-{filename}.csv"',
            "Cache-Control": "private, no-store",
        },
    )


@router.post("/courses/{course_id}/sheets/push", response_model=SheetsPushResponse)
async def push_course_sheets(
    course_id: UUID,
    db: DbSession,
    actor: TeamStaff,
    settings: AppSettings,
) -> SheetsPushResponse:
    course = await _get_course_or_404(db, course_id)
    rows_written, tab_name, sa_email = await push_course_to_google_sheets(
        db, course, settings
    )

    await record_audit(
        db,
        actor_id=actor.id,
        channel="sync",
        action="sheets.pushed",
        target=str(course.id),
        metadata={"rows_written": rows_written, "tab_name": tab_name},
    )
    await db.commit()
    await db.refresh(course)
    return SheetsPushResponse(
        rows_written=rows_written,
        tab_name=tab_name,
        service_account_email=sa_email,
        last_synced_at=course.last_synced_at or utc_now(),
    )


@router.post(
    "/courses/{course_id}/sheets/pull-preview",
    response_model=SheetsPullPreviewResponse,
)
async def preview_course_sheets_pull(
    course_id: UUID,
    payload: SheetsPullPreviewRequest,
    db: DbSession,
    _staff: TeamStaff,
    settings: AppSettings,
) -> SheetsPullPreviewResponse:
    course = await _get_course_or_404(db, course_id)
    if payload.source == "google_sheets":
        rows = await pull_rows_from_google_sheets(course, settings)
    else:
        rows = parse_csv_rows(payload.csv_content or "")

    preview = await build_grades_import_diff(db, course, rows)
    return SheetsPullPreviewResponse(
        changes=[
            GradeDiffChangePublic(
                student_user_id=c.student_user_id,
                student_email=c.student_email,
                student_name=c.student_name,
                assessment_id=c.assessment_id,
                assessment_title=c.assessment_title,
                old_score=c.old_score,
                new_score=c.new_score,
            )
            for c in preview.changes
        ],
        unchanged_count=preview.unchanged_count,
        warnings=preview.warnings,
    )


@router.post(
    "/courses/{course_id}/sheets/pull-apply",
    response_model=SheetsPullApplyResponse,
)
async def apply_course_sheets_pull(
    course_id: UUID,
    payload: SheetsPullApplyRequest,
    db: DbSession,
    actor: TeamStaff,
) -> SheetsPullApplyResponse:
    course = await _get_course_or_404(db, course_id)
    result = await apply_grades_import_diff(
        db,
        course,
        [
            (item.student_user_id, item.assessment_id, item.new_score)
            for item in payload.changes
        ],
        actor.id,
    )

    await record_audit(
        db,
        actor_id=actor.id,
        channel="sync",
        action="sheets.grades_imported",
        target=str(course.id),
        metadata={
            "applied_count": result.applied_count,
            "changes": result.audit_changes,
        },
    )
    await db.commit()
    await db.refresh(course)
    return SheetsPullApplyResponse(
        applied_count=result.applied_count,
        last_synced_at=course.last_synced_at or utc_now(),
    )
