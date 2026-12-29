"""Rotas do Bloco 3A: tarefas da equipe e horas de extensão."""

import csv
import io
from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    Request,
    Response,
    status,
)
from sqlalchemy import case, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import AppSettings, DbSession, require_roles
from app.core.config import Settings
from app.models.base import utc_now
from app.models.edition import Edition
from app.models.operations import (
    ExtensionActivityCategory,
    ExtensionHourLog,
    TaskCategory,
    TaskPriority,
    TaskStatus,
    TeamTask,
)
from app.models.user import User, UserRole
from app.schemas.operations import (
    CategoryHoursSummary,
    ExtensionHourCreateRequest,
    ExtensionHourPublic,
    ExtensionHoursListResponse,
    ExtensionHoursSheetsConfigRequest,
    ExtensionHoursSheetsPushResponse,
    ExtensionHoursSheetsStatusResponse,
    ExtensionHoursSummaryResponse,
    MemberHoursSummary,
    StaffMemberSummary,
    TeamTaskCreateRequest,
    TeamTaskPublic,
    TeamTasksListResponse,
    TeamTaskUpdateRequest,
)
from app.services.audit import record_audit
from app.services.extension_hours_sheets import (
    push_extension_hours_to_google_sheets,
    resolve_hours_tabs,
    schedule_auto_sync,
)

tasks_router = APIRouter(prefix="/tasks", tags=["tarefas"])
hours_router = APIRouter(prefix="/extension-hours", tags=["horas de extensão"])

STAFF_ROLES = (UserRole.ADM, UserRole.MEMBRO, UserRole.SUPERVISOR)
ReadStaffUser = Annotated[User, Depends(require_roles(*STAFF_ROLES))]
WriteStaffUser = Annotated[User, Depends(require_roles(UserRole.ADM, UserRole.MEMBRO))]
AdmUser = Annotated[User, Depends(require_roles(UserRole.ADM))]

# As telas do site ainda leem a lista inteira de uma vez; o teto abaixo limita o tamanho da
# resposta sem cortar o que elas mostram hoje. `total` traz a contagem completa.
PAGE_LIMIT_DEFAULT = 1000
PAGE_LIMIT_MAX = 1000
PageLimit = Annotated[int, Query(ge=1, le=PAGE_LIMIT_MAX)]
PageOffset = Annotated[int, Query(ge=0)]

# Horas de extensão que uma pessoa pode ter em um dia, somando todos os registros da data.
DAILY_HOURS_LIMIT = Decimal(12)

# Tamanho máximo de um texto gravado como "valor anterior" na trilha de auditoria.
_AUDIT_TEXT_LIMIT = 120

_PRIORITY_ORDER: dict[TaskPriority, int] = {
    TaskPriority.ALTA: 0,
    TaskPriority.MEDIA: 1,
    TaskPriority.BAIXA: 2,
}

_EXTENSION_CATEGORY_LABELS: dict[ExtensionActivityCategory, str] = {
    ExtensionActivityCategory.AULA: "Aula ministrada",
    ExtensionActivityCategory.MONITORIA: "Monitoria",
    ExtensionActivityCategory.PREPARACAO: "Preparação de material e aulas",
    ExtensionActivityCategory.REUNIAO: "Reunião de equipe",
    ExtensionActivityCategory.ADMINISTRATIVO: "Administrativo / CIE",
    ExtensionActivityCategory.DIVULGACAO: "Divulgação e captação",
    ExtensionActivityCategory.TECH: "Tecnologia e plataforma",
    ExtensionActivityCategory.ACOMPANHAMENTO: "Acompanhamento de alunos",
}


def _is_mcp_channel(request: Request) -> bool:
    """Chamadas feitas com chave de API (agentes via MCP) não recebem e-mail de ninguém."""
    return getattr(request.state, "auth_channel", None) == "mcp"


def _audit_text(value: str | None) -> str | None:
    if value is None or len(value) <= _AUDIT_TEXT_LIMIT:
        return value
    return value[:_AUDIT_TEXT_LIMIT] + "…"


async def _resolve_edition(db: AsyncSession, edition_id: UUID | None) -> Edition:
    if edition_id is not None:
        edition = await db.get(Edition, edition_id)
        if edition is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Edição não encontrada.",
            )
        return edition
    result = await db.execute(select(Edition).order_by(Edition.created_at.desc()).limit(1))
    edition = result.scalar_one_or_none()
    if edition is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Nenhuma edição cadastrada.",
        )
    return edition


async def _resolve_assignees(
    db: AsyncSession,
    assignee_ids: list[UUID],
    *,
    existing_ids: set[UUID] | None = None,
) -> list[User]:
    unique_ids = list(dict.fromkeys(assignee_ids))
    if not unique_ids:
        return []
    result = await db.execute(select(User).where(User.id.in_(unique_ids)))
    by_id = {user.id: user for user in result.scalars().all()}
    preserved = existing_ids or set()
    resolved: list[User] = []
    for uid in unique_ids:
        candidate = by_id.get(uid)
        if candidate is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Um dos responsáveis selecionados não foi encontrado.",
            )
        if candidate.role not in STAFF_ROLES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Apenas integrantes da equipe (Membro, Supervisor ou ADM) "
                    "podem assumir tarefas."
                ),
            )
        if not candidate.is_active and uid not in preserved:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"A conta de {candidate.full_name} está desativada e não pode "
                    "receber novas tarefas."
                ),
            )
        resolved.append(candidate)
    return resolved


async def _load_task(db: AsyncSession, task_id: UUID) -> TeamTask:
    result = await db.execute(
        select(TeamTask)
        .options(
            selectinload(TeamTask.assignees),
            selectinload(TeamTask.edition),
            selectinload(TeamTask.created_by),
        )
        .where(TeamTask.id == task_id)
    )
    task = result.scalar_one_or_none()
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tarefa não encontrada.",
        )
    return task


async def _task_hours_totals(db: AsyncSession, task_ids: list[UUID]) -> dict[UUID, float]:
    if not task_ids:
        return {}
    rows = await db.execute(
        select(ExtensionHourLog.task_id, func.coalesce(func.sum(ExtensionHourLog.hours), 0))
        .where(ExtensionHourLog.task_id.in_(task_ids))
        .group_by(ExtensionHourLog.task_id)
    )
    return {
        tid: round(float(total), 2)
        for tid, total in rows.all()
        if tid is not None
    }


def _to_member_summary(member: User, *, include_email: bool) -> StaffMemberSummary:
    summary = StaffMemberSummary.model_validate(member)
    return summary if include_email else summary.model_copy(update={"email": None})


def _to_task_public(
    task: TeamTask, logged_hours: float = 0.0, *, include_email: bool
) -> TeamTaskPublic:
    return TeamTaskPublic(
        id=task.id,
        edition_id=task.edition_id,
        edition_code=task.edition.code,
        title=task.title,
        description=task.description,
        category=task.category,
        status=task.status,
        priority=task.priority,
        due_date=task.due_date,
        external_url=task.external_url,
        created_by_id=task.created_by_id,
        created_by_name=task.created_by.full_name if task.created_by else None,
        completed_at=task.completed_at,
        created_at=task.created_at,
        updated_at=task.updated_at,
        assignees=[
            _to_member_summary(member, include_email=include_email)
            for member in sorted(task.assignees, key=lambda item: item.full_name.casefold())
        ],
        logged_hours_total=round(float(logged_hours), 2),
    )


def _to_hour_public(entry: ExtensionHourLog, *, include_email: bool) -> ExtensionHourPublic:
    return ExtensionHourPublic(
        id=entry.id,
        edition_id=entry.edition_id,
        edition_code=entry.edition.code,
        member_id=entry.member_id,
        member_name=entry.member.full_name,
        member_email=entry.member.email if include_email else None,
        member_is_active=entry.member.is_active,
        task_id=entry.task_id,
        task_title=entry.task.title if entry.task else None,
        category=entry.category,
        hours=round(float(entry.hours), 2),
        activity_date=entry.activity_date,
        notes=entry.notes,
        recorded_by_id=entry.recorded_by_id,
        created_at=entry.created_at,
    )


def _sanitize_csv_cell(value: str) -> str:
    """Impede que o texto vire fórmula na planilha (o CSV todo sai entre aspas, à parte)."""
    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r")):
        return "'" + value
    return value


# --- Tarefas da equipe -----------------------------------------------------------


@tasks_router.get("/members", response_model=list[StaffMemberSummary])
async def list_staff_members(
    db: DbSession,
    _staff: ReadStaffUser,
) -> list[StaffMemberSummary]:
    result = await db.execute(
        select(User)
        .where(User.role.in_(STAFF_ROLES))
        .order_by(User.is_active.desc(), User.full_name.asc())
    )
    return [StaffMemberSummary.model_validate(user) for user in result.scalars().all()]


@tasks_router.get("", response_model=TeamTasksListResponse)
async def list_tasks(
    request: Request,
    db: DbSession,
    user: ReadStaffUser,
    edition_id: UUID | None = None,
    status_filter: Annotated[TaskStatus | None, Query(alias="status")] = None,
    category: TaskCategory | None = None,
    assignee_id: UUID | None = None,
    only_mine: bool = False,
    include_completed: bool = True,
    limit: PageLimit = PAGE_LIMIT_DEFAULT,
    offset: PageOffset = 0,
) -> TeamTasksListResponse:
    conditions = []
    if edition_id is not None:
        conditions.append(TeamTask.edition_id == edition_id)
    if status_filter is not None:
        conditions.append(TeamTask.status == status_filter)
    elif not include_completed:
        conditions.append(TeamTask.status != TaskStatus.CONCLUIDO)
    if category is not None:
        conditions.append(TeamTask.category == category)
    target_assignee = user.id if only_mine else assignee_id
    if target_assignee is not None:
        conditions.append(TeamTask.assignees.any(User.id == target_assignee))

    # Abertas antes das concluídas; com prazo antes das sem prazo; prazo mais próximo,
    # prioridade mais alta e criação mais recente primeiro. O `id` fecha o desempate para
    # que as páginas não repitam nem pulem tarefas.
    priority_rank = case(
        *((TeamTask.priority == priority, rank) for priority, rank in _PRIORITY_ORDER.items()),
        else_=len(_PRIORITY_ORDER),
    )
    total = (
        await db.execute(select(func.count(TeamTask.id)).where(*conditions))
    ).scalar_one()
    tasks = list(
        (
            await db.execute(
                select(TeamTask)
                .options(
                    selectinload(TeamTask.assignees),
                    selectinload(TeamTask.edition),
                    selectinload(TeamTask.created_by),
                )
                .where(*conditions)
                .order_by(
                    case((TeamTask.status == TaskStatus.CONCLUIDO, 1), else_=0),
                    case((TeamTask.due_date.is_(None), 1), else_=0),
                    TeamTask.due_date.asc(),
                    priority_rank,
                    TeamTask.created_at.desc(),
                    TeamTask.id,
                )
                .limit(limit)
                .offset(offset)
            )
        )
        .scalars()
        .all()
    )
    totals = await _task_hours_totals(db, [item.id for item in tasks])
    include_email = not _is_mcp_channel(request)
    return TeamTasksListResponse(
        total=total,
        items=[
            _to_task_public(item, totals.get(item.id, 0.0), include_email=include_email)
            for item in tasks
        ],
    )


@tasks_router.post("", response_model=TeamTaskPublic, status_code=status.HTTP_201_CREATED)
async def create_task(
    payload: TeamTaskCreateRequest,
    request: Request,
    db: DbSession,
    user: WriteStaffUser,
) -> TeamTaskPublic:
    edition = await _resolve_edition(db, payload.edition_id)
    assignees = await _resolve_assignees(db, payload.assignee_ids)
    now = utc_now()
    task = TeamTask(
        edition_id=edition.id,
        title=payload.title,
        description=payload.description.strip(),
        category=payload.category,
        status=payload.status,
        priority=payload.priority,
        due_date=payload.due_date,
        external_url=payload.external_url,
        created_by_id=user.id,
        completed_at=now if payload.status == TaskStatus.CONCLUIDO else None,
        assignees=assignees,
    )
    db.add(task)
    await db.flush()
    await record_audit(
        db,
        actor_id=user.id,
        action="tarefas.criada",
        target=str(task.id),
        metadata={
            "edition_id": str(edition.id),
            "category": task.category.value,
            "status": task.status.value,
            "assignees": [str(member.id) for member in assignees],
        },
    )
    await db.commit()
    loaded = await _load_task(db, task.id)
    return _to_task_public(loaded, 0.0, include_email=not _is_mcp_channel(request))


@tasks_router.patch("/{task_id}", response_model=TeamTaskPublic)
async def update_task(
    task_id: UUID,
    payload: TeamTaskUpdateRequest,
    request: Request,
    db: DbSession,
    user: WriteStaffUser,
) -> TeamTaskPublic:
    task = await _load_task(db, task_id)
    changes: list[str] = []
    # Valor que o campo tinha antes da edição (textos truncados), para a trilha de auditoria.
    previous: dict[str, str | list[str] | None] = {}

    if "title" in payload.model_fields_set and payload.title is not None:
        if task.title != payload.title:
            previous["title"] = _audit_text(task.title)
            task.title = payload.title
            changes.append("title")
    if "description" in payload.model_fields_set and payload.description is not None:
        cleaned_desc = payload.description.strip()
        if task.description != cleaned_desc:
            previous["description"] = _audit_text(task.description)
            task.description = cleaned_desc
            changes.append("description")
    if "category" in payload.model_fields_set and payload.category is not None:
        if task.category != payload.category:
            previous["category"] = task.category.value
            task.category = payload.category
            changes.append("category")
    if "priority" in payload.model_fields_set and payload.priority is not None:
        if task.priority != payload.priority:
            previous["priority"] = task.priority.value
            task.priority = payload.priority
            changes.append("priority")
    if "due_date" in payload.model_fields_set:
        if task.due_date != payload.due_date:
            previous["due_date"] = task.due_date.isoformat() if task.due_date else None
            task.due_date = payload.due_date
            changes.append("due_date")
    if "external_url" in payload.model_fields_set:
        if task.external_url != payload.external_url:
            previous["external_url"] = _audit_text(task.external_url)
            task.external_url = payload.external_url
            changes.append("external_url")
    if "status" in payload.model_fields_set and payload.status is not None:
        if task.status != payload.status:
            was_done = task.status == TaskStatus.CONCLUIDO
            now_done = payload.status == TaskStatus.CONCLUIDO
            previous["status"] = task.status.value
            task.status = payload.status
            if not was_done and now_done:
                task.completed_at = utc_now()
            elif was_done and not now_done:
                task.completed_at = None
            changes.append("status")
    if "assignee_ids" in payload.model_fields_set and payload.assignee_ids is not None:
        existing_ids = {member.id for member in task.assignees}
        new_assignees = await _resolve_assignees(
            db, payload.assignee_ids, existing_ids=existing_ids
        )
        if {m.id for m in new_assignees} != existing_ids:
            previous["assignees"] = sorted(str(member_id) for member_id in existing_ids)
            task.assignees = new_assignees
            changes.append("assignees")

    if changes:
        await record_audit(
            db,
            actor_id=user.id,
            action="tarefas.atualizada",
            target=str(task.id),
            metadata={"campos": changes, "anteriores": previous},
        )
        await db.commit()

    loaded = await _load_task(db, task.id)
    totals = await _task_hours_totals(db, [loaded.id])
    return _to_task_public(
        loaded, totals.get(loaded.id, 0.0), include_email=not _is_mcp_channel(request)
    )


@tasks_router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    task_id: UUID,
    db: DbSession,
    user: WriteStaffUser,
) -> Response:
    task = await db.get(TeamTask, task_id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tarefa não encontrada.",
        )
    if user.role != UserRole.ADM and task.created_by_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas o criador da tarefa ou um ADM pode excluí-la.",
        )
    title = task.title
    # Garante remoção do vínculo nas horas registradas também em SQLite.
    await db.execute(
        update(ExtensionHourLog)
        .where(ExtensionHourLog.task_id == task_id)
        .values(task_id=None)
    )
    await db.delete(task)
    await record_audit(
        db,
        actor_id=user.id,
        action="tarefas.excluida",
        target=str(task_id),
        metadata={"title": title},
    )
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Horas de extensão -----------------------------------------------------------


def _hours_conditions(
    *,
    edition_id: UUID | None = None,
    member_id: UUID | None = None,
    category: ExtensionActivityCategory | None = None,
    task_id: UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> list:
    conditions = []
    if edition_id is not None:
        conditions.append(ExtensionHourLog.edition_id == edition_id)
    if member_id is not None:
        conditions.append(ExtensionHourLog.member_id == member_id)
    if category is not None:
        conditions.append(ExtensionHourLog.category == category)
    if task_id is not None:
        conditions.append(ExtensionHourLog.task_id == task_id)
    if date_from is not None:
        conditions.append(ExtensionHourLog.activity_date >= date_from)
    if date_to is not None:
        conditions.append(ExtensionHourLog.activity_date <= date_to)
    return conditions


def _hours_query(
    *,
    edition_id: UUID | None = None,
    member_id: UUID | None = None,
    category: ExtensionActivityCategory | None = None,
    task_id: UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int | None = None,
    offset: int = 0,
):
    query = (
        select(ExtensionHourLog)
        .options(
            selectinload(ExtensionHourLog.member),
            selectinload(ExtensionHourLog.task),
            selectinload(ExtensionHourLog.edition),
        )
        .where(
            *_hours_conditions(
                edition_id=edition_id,
                member_id=member_id,
                category=category,
                task_id=task_id,
                date_from=date_from,
                date_to=date_to,
            )
        )
        .order_by(
            ExtensionHourLog.activity_date.desc(),
            ExtensionHourLog.created_at.desc(),
            ExtensionHourLog.id,
        )
    )
    if limit is not None:
        query = query.limit(limit).offset(offset)
    return query


def _visible_member_id(user: User, requested: UUID | None) -> UUID | None:
    """MEMBRO só enxerga as próprias horas, qualquer que seja o filtro pedido."""
    return user.id if user.role == UserRole.MEMBRO else requested


@hours_router.get("", response_model=ExtensionHoursListResponse)
async def list_extension_hours(
    request: Request,
    db: DbSession,
    user: ReadStaffUser,
    edition_id: UUID | None = None,
    member_id: UUID | None = None,
    category: ExtensionActivityCategory | None = None,
    task_id: UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: PageLimit = PAGE_LIMIT_DEFAULT,
    offset: PageOffset = 0,
) -> ExtensionHoursListResponse:
    filters = {
        "edition_id": edition_id,
        "member_id": _visible_member_id(user, member_id),
        "category": category,
        "task_id": task_id,
        "date_from": date_from,
        "date_to": date_to,
    }
    count, total_dec = (
        await db.execute(
            select(
                func.count(ExtensionHourLog.id),
                func.coalesce(func.sum(ExtensionHourLog.hours), 0),
            ).where(*_hours_conditions(**filters))
        )
    ).one()
    entries = list(
        (await db.execute(_hours_query(**filters, limit=limit, offset=offset))).scalars().all()
    )
    include_email = not _is_mcp_channel(request)
    return ExtensionHoursListResponse(
        total=count,
        total_hours=round(float(total_dec), 2),
        items=[_to_hour_public(item, include_email=include_email) for item in entries],
    )


def _hours_text(hours: Decimal) -> str:
    return f"{hours.normalize():f}".replace(".", ",")


async def _enforce_daily_limit(
    db: AsyncSession, member_id: UUID, activity_date: date, hours: Decimal
) -> None:
    # A trava na conta faz dois registros simultâneos somarem um depois do outro.
    await db.execute(select(User.id).where(User.id == member_id).with_for_update(key_share=True))
    logged = await db.scalar(
        select(func.coalesce(func.sum(ExtensionHourLog.hours), 0)).where(
            *_hours_conditions(
                member_id=member_id, date_from=activity_date, date_to=activity_date
            )
        )
    )
    if logged + hours <= DAILY_HOURS_LIMIT:
        return
    if logged:
        room = DAILY_HOURS_LIMIT - logged
        hint = f"Em {activity_date:%d/%m/%Y} já há {_hours_text(logged)} h registradas"
        hint += f" (espaço para mais {_hours_text(room)} h)." if room > 0 else "."
    else:
        hint = "Se o trabalho tomou vários dias, registre cada um na sua data."
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"O limite é de {DAILY_HOURS_LIMIT} horas de extensão por dia. {hint}",
    )


@hours_router.post("", response_model=ExtensionHourPublic, status_code=status.HTTP_201_CREATED)
async def create_extension_hour(
    payload: ExtensionHourCreateRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: DbSession,
    user: WriteStaffUser,
    settings: AppSettings,
) -> ExtensionHourPublic:
    target_member_id = payload.member_id or user.id
    if user.role != UserRole.ADM and target_member_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas ADMs podem registrar horas em nome de outro integrante.",
        )

    target_member = await db.get(User, target_member_id)
    if target_member is None or target_member.role not in STAFF_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Integrante inválido para lançamento de horas de extensão.",
        )

    linked_task: TeamTask | None = None
    if payload.task_id is not None:
        linked_task = await db.get(TeamTask, payload.task_id)
        if linked_task is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Tarefa vinculada não encontrada.",
            )
        if payload.edition_id is not None and payload.edition_id != linked_task.edition_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A edição informada não corresponde à edição da tarefa vinculada.",
            )

    resolved_edition_id = (
        payload.edition_id or (linked_task.edition_id if linked_task else None)
    )
    edition = await _resolve_edition(db, resolved_edition_id)
    await _enforce_daily_limit(db, target_member.id, payload.activity_date, payload.hours)

    entry = ExtensionHourLog(
        edition_id=edition.id,
        member_id=target_member.id,
        task_id=linked_task.id if linked_task else None,
        category=payload.category,
        hours=payload.hours,
        activity_date=payload.activity_date,
        notes=payload.notes.strip(),
        recorded_by_id=user.id,
    )
    db.add(entry)
    await db.flush()
    await record_audit(
        db,
        actor_id=user.id,
        action="horas_extensao.registrada",
        target=str(entry.id),
        metadata={
            "member_id": str(target_member.id),
            "edition_id": str(edition.id),
            "task_id": str(linked_task.id) if linked_task else None,
            "category": entry.category.value,
            "hours": float(entry.hours),
        },
    )
    actor_id = user.id
    target_edition_id = edition.id
    await db.commit()

    result = await db.execute(
        select(ExtensionHourLog)
        .options(
            selectinload(ExtensionHourLog.member),
            selectinload(ExtensionHourLog.task),
            selectinload(ExtensionHourLog.edition),
        )
        .where(ExtensionHourLog.id == entry.id)
    )
    created_public = _to_hour_public(
        result.scalar_one(), include_email=not _is_mcp_channel(request)
    )
    # O espelhamento no Sheets roda depois da resposta: a gravação não espera o Google.
    refreshed_edition = await db.get(Edition, target_edition_id)
    if refreshed_edition is not None:
        schedule_auto_sync(background_tasks, db, refreshed_edition, settings, actor_id=actor_id)
    return created_public


@hours_router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_extension_hour(
    entry_id: UUID,
    background_tasks: BackgroundTasks,
    db: DbSession,
    user: WriteStaffUser,
    settings: AppSettings,
) -> Response:
    entry = await db.get(ExtensionHourLog, entry_id)
    if entry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Registro de horas não encontrado.",
        )
    if user.role != UserRole.ADM and entry.member_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você só pode excluir registros de horas da sua própria conta.",
        )
    actor_id = user.id
    entry_edition_id = entry.edition_id
    metadata = {"member_id": str(entry.member_id), "hours": float(entry.hours)}
    await db.delete(entry)
    await record_audit(
        db,
        actor_id=actor_id,
        action="horas_extensao.excluida",
        target=str(entry_id),
        metadata=metadata,
    )
    await db.commit()
    refreshed_edition = await db.get(Edition, entry_edition_id)
    if refreshed_edition is not None:
        schedule_auto_sync(background_tasks, db, refreshed_edition, settings, actor_id=actor_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _resolve_summary_edition(
    db: AsyncSession, edition_id: UUID | None, all_editions: bool
) -> Edition | None:
    if all_editions:
        return None
    if edition_id is not None:
        return await _resolve_edition(db, edition_id)
    result = await db.execute(select(Edition).order_by(Edition.created_at.desc()).limit(1))
    return result.scalar_one_or_none()


@hours_router.get("/summary", response_model=ExtensionHoursSummaryResponse)
async def summarize_extension_hours(
    request: Request,
    db: DbSession,
    user: ReadStaffUser,
    edition_id: UUID | None = None,
    all_editions: bool = False,
) -> ExtensionHoursSummaryResponse:
    edition = await _resolve_summary_edition(db, edition_id, all_editions)
    if not all_editions and edition is None:
        return ExtensionHoursSummaryResponse(
            edition_id=None,
            edition_code=None,
            total_hours=0.0,
            entries_count=0,
            by_member=[],
            by_category=[],
        )

    entries = list(
        (
            await db.execute(
                _hours_query(
                    edition_id=edition.id if edition else None,
                    member_id=_visible_member_id(user, None),
                )
            )
        )
        .scalars()
        .all()
    )

    total_hours_dec = Decimal("0")
    member_totals: dict[UUID, Decimal] = defaultdict(lambda: Decimal("0"))
    member_counts: dict[UUID, int] = defaultdict(int)
    member_categories: dict[UUID, dict[str, Decimal]] = defaultdict(
        lambda: defaultdict(lambda: Decimal("0"))
    )
    members_meta: dict[UUID, User] = {}

    cat_totals: dict[ExtensionActivityCategory, Decimal] = defaultdict(lambda: Decimal("0"))
    cat_counts: dict[ExtensionActivityCategory, int] = defaultdict(int)

    for entry in entries:
        total_hours_dec += entry.hours
        members_meta[entry.member_id] = entry.member
        member_totals[entry.member_id] += entry.hours
        member_counts[entry.member_id] += 1
        member_categories[entry.member_id][entry.category.value] += entry.hours
        cat_totals[entry.category] += entry.hours
        cat_counts[entry.category] += 1

    include_email = not _is_mcp_channel(request)
    by_member = [
        MemberHoursSummary(
            member_id=uid,
            full_name=members_meta[uid].full_name,
            email=members_meta[uid].email if include_email else None,
            role=members_meta[uid].role,
            is_active=members_meta[uid].is_active,
            total_hours=round(float(member_totals[uid]), 2),
            entries_count=member_counts[uid],
            by_category={
                cat_key: round(float(cat_val), 2)
                for cat_key, cat_val in sorted(member_categories[uid].items())
            },
        )
        for uid in sorted(
            member_totals,
            key=lambda item: (-member_totals[item], members_meta[item].full_name.casefold()),
        )
    ]

    by_category = [
        CategoryHoursSummary(
            category=cat,
            total_hours=round(float(cat_totals[cat]), 2),
            entries_count=cat_counts[cat],
        )
        for cat in sorted(cat_totals, key=lambda item: (-cat_totals[item], item.value))
    ]

    return ExtensionHoursSummaryResponse(
        edition_id=edition.id if edition else None,
        edition_code=edition.code if edition else None,
        total_hours=round(float(total_hours_dec), 2),
        entries_count=len(entries),
        by_member=by_member,
        by_category=by_category,
    )


@hours_router.get("/export.csv")
async def export_extension_hours_csv(
    db: DbSession,
    user: ReadStaffUser,
    edition_id: UUID | None = None,
    member_id: UUID | None = None,
    category: ExtensionActivityCategory | None = None,
    all_editions: bool = False,
) -> Response:
    resolved_edition = await _resolve_summary_edition(db, edition_id, all_editions)
    target_member_id = _visible_member_id(user, member_id)

    if not all_editions and resolved_edition is None:
        entries: list[ExtensionHourLog] = []
    else:
        entries = list(
            (
                await db.execute(
                    _hours_query(
                        edition_id=resolved_edition.id if resolved_edition else None,
                        member_id=target_member_id,
                        category=category,
                    )
                )
            )
            .scalars()
            .all()
        )

    buffer = io.StringIO()
    # Todas as células entre aspas: um `;` dentro de uma observação não parte a coluna no
    # Excel em português.
    writer = csv.writer(buffer, quoting=csv.QUOTE_ALL)
    writer.writerow(
        [
            "Edição",
            "Integrante",
            "E-mail",
            "Status da Conta",
            "Data",
            "Categoria",
            "Horas",
            "Tarefa Vinculada",
            "Observações",
        ]
    )
    for entry in entries:
        category_label = _EXTENSION_CATEGORY_LABELS.get(
            entry.category, entry.category.value
        )
        writer.writerow(
            [
                _sanitize_csv_cell(entry.edition.code),
                _sanitize_csv_cell(entry.member.full_name),
                _sanitize_csv_cell(entry.member.email),
                "Ativo" if entry.member.is_active else "Inativo",
                entry.activity_date.isoformat(),
                _sanitize_csv_cell(category_label),
                f"{float(entry.hours):.2f}",
                _sanitize_csv_cell(entry.task.title if entry.task else ""),
                _sanitize_csv_cell(entry.notes),
            ]
        )

    await record_audit(
        db,
        actor_id=user.id,
        action="horas_extensao.exportar_csv",
        target=str(resolved_edition.id) if resolved_edition else "todas_edicoes",
        metadata={"registros": len(entries)},
    )
    await db.commit()

    csv_content = "\ufeff" + buffer.getvalue()
    return Response(
        content=csv_content.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="horas-extensao.csv"',
            "Cache-Control": "private, no-store",
        },
    )


def _build_hours_sheets_status(
    edition: Edition, settings: Settings
) -> ExtensionHoursSheetsStatusResponse:
    sa_info = settings.load_service_account_info()
    main_tab, summary_tab = resolve_hours_tabs(edition.hours_sheets_tab_name)
    spreadsheet_id = edition.hours_sheets_spreadsheet_id
    return ExtensionHoursSheetsStatusResponse(
        edition_id=edition.id,
        edition_code=edition.code,
        configured=sa_info is not None,
        service_account_email=str(sa_info["client_email"]) if sa_info else None,
        spreadsheet_id=spreadsheet_id,
        spreadsheet_url=(
            f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit"
            if spreadsheet_id
            else None
        ),
        tab_name=main_tab,
        summary_tab_name=summary_tab,
        last_synced_at=edition.hours_last_synced_at,
    )


@hours_router.get("/sheets", response_model=ExtensionHoursSheetsStatusResponse)
async def get_extension_hours_sheets_status(
    db: DbSession,
    _staff: ReadStaffUser,
    settings: AppSettings,
    edition_id: UUID | None = None,
) -> ExtensionHoursSheetsStatusResponse:
    edition = await _resolve_edition(db, edition_id)
    return _build_hours_sheets_status(edition, settings)


@hours_router.patch("/sheets", response_model=ExtensionHoursSheetsStatusResponse)
async def configure_extension_hours_sheets(
    payload: ExtensionHoursSheetsConfigRequest,
    db: DbSession,
    admin: AdmUser,
    settings: AppSettings,
    edition_id: UUID | None = None,
) -> ExtensionHoursSheetsStatusResponse:
    edition = await _resolve_edition(db, edition_id)
    if "spreadsheet_id" in payload.model_fields_set:
        edition.hours_sheets_spreadsheet_id = payload.spreadsheet_id
    if "tab_name" in payload.model_fields_set:
        edition.hours_sheets_tab_name = payload.tab_name

    await record_audit(
        db,
        actor_id=admin.id,
        action="extension_hours.sheets_configured",
        target=str(edition.id),
        metadata={
            "edition_code": edition.code,
            "spreadsheet_id": edition.hours_sheets_spreadsheet_id,
            "tab_name": edition.hours_sheets_tab_name,
        },
    )
    await db.commit()
    await db.refresh(edition)
    return _build_hours_sheets_status(edition, settings)


@hours_router.post("/sheets/push", response_model=ExtensionHoursSheetsPushResponse)
async def push_extension_hours_sheets(
    db: DbSession,
    actor: WriteStaffUser,
    settings: AppSettings,
    edition_id: UUID | None = None,
) -> ExtensionHoursSheetsPushResponse:
    edition = await _resolve_edition(db, edition_id)
    result = await push_extension_hours_to_google_sheets(db, edition, settings)
    await record_audit(
        db,
        actor_id=actor.id,
        channel="sync",
        action="extension_hours.sheets_pushed",
        target=str(edition.id),
        metadata={
            "edition_code": edition.code,
            "members_count": result.members_count,
            "entries_count": result.entries_count,
            "main_tab": result.main_tab_name,
            "summary_tab": result.summary_tab_name,
        },
    )
    await db.commit()
    return ExtensionHoursSheetsPushResponse(
        edition_id=edition.id,
        edition_code=edition.code,
        members_count=result.members_count,
        entries_count=result.entries_count,
        rows_written=result.rows_written,
        main_tab_name=result.main_tab_name,
        summary_tab_name=result.summary_tab_name,
        service_account_email=result.service_account_email,
        last_synced_at=result.last_synced_at,
    )
