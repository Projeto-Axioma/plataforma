"""Sincronização espelho de horas de extensão (PostgreSQL -> Google Sheets)."""

import asyncio
import hashlib
import logging
import time
from collections import defaultdict
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import httpx
from fastapi import BackgroundTasks, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.core.config import Settings
from app.models.base import utc_now
from app.models.edition import Edition
from app.models.operations import ExtensionActivityCategory, ExtensionHourLog
from app.models.user import User
from app.schemas.operations import SPREADSHEET_ID_RE
from app.services.audit import record_audit
from app.services.sheets_sync import (
    _sheet_range,
    _translate_google_error,
    get_sheets_access_token,
)

logger = logging.getLogger(__name__)

DEFAULT_HOURS_TAB_NAME = "Página1"
SUMMARY_TAB_NAME = "Resumo"
ALT_SUMMARY_TAB_NAME = "Resumo Consolidado"

CATEGORY_COLUMNS: list[tuple[ExtensionActivityCategory, str]] = [
    (ExtensionActivityCategory.AULA, "Aula"),
    (ExtensionActivityCategory.MONITORIA, "Monitoria"),
    (ExtensionActivityCategory.PREPARACAO, "Preparação"),
    (ExtensionActivityCategory.REUNIAO, "Reunião"),
    (ExtensionActivityCategory.ADMINISTRATIVO, "Administrativo"),
    (ExtensionActivityCategory.DIVULGACAO, "Divulgação"),
    (ExtensionActivityCategory.TECH, "Tech"),
    (ExtensionActivityCategory.ACOMPANHAMENTO, "Acompanhamento"),
]

_CATEGORY_FULL_LABELS: dict[ExtensionActivityCategory, str] = {
    ExtensionActivityCategory.AULA: "Aula ministrada",
    ExtensionActivityCategory.MONITORIA: "Monitoria",
    ExtensionActivityCategory.PREPARACAO: "Preparação de material e aulas",
    ExtensionActivityCategory.REUNIAO: "Reunião de equipe",
    ExtensionActivityCategory.ADMINISTRATIVO: "Administrativo / CIE",
    ExtensionActivityCategory.DIVULGACAO: "Divulgação e captação",
    ExtensionActivityCategory.TECH: "Tecnologia e plataforma",
    ExtensionActivityCategory.ACOMPANHAMENTO: "Acompanhamento de alunos",
}

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

# O token da conta de serviço vale cerca de 1 hora; guardamos por menos que isso.
_TOKEN_TTL_SECONDS = 45 * 60


class _GoogleTokenRejected(Exception):
    """O Google respondeu 401: o token em cache venceu ou foi revogado."""


@dataclass(frozen=True)
class _CachedToken:
    token: str
    service_account_email: str
    expires_at: float


# Estado só deste processo (a API roda com um único worker). Uma trava por edição impede dois
# envios ao mesmo tempo, e `_auto_sync_*` junta uma rajada de lançamentos em poucos envios.
_token_cache: dict[str, _CachedToken] = {}
_edition_locks: dict[UUID, asyncio.Lock] = {}
_auto_sync_running: set[UUID] = set()
_auto_sync_pending: dict[UUID, UUID | None] = {}


def reset_sheets_runtime_state() -> None:
    """Esquece token, travas e fila de espelhamento (usado nos testes)."""
    _token_cache.clear()
    _edition_locks.clear()
    _auto_sync_running.clear()
    _auto_sync_pending.clear()


def _credential_key(settings: Settings) -> str:
    raw = settings.google_service_account_json_b64 or settings.google_service_account_json or ""
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


async def _access_token(settings: Settings) -> tuple[str, str]:
    """Reaproveita o token da conta de serviço em vez de pedir um novo a cada envio."""
    key = _credential_key(settings)
    cached = _token_cache.get(key)
    if cached is not None and cached.expires_at > time.monotonic():
        return cached.token, cached.service_account_email
    token, sa_email = await get_sheets_access_token(settings)
    _token_cache.clear()
    _token_cache[key] = _CachedToken(token, sa_email, time.monotonic() + _TOKEN_TTL_SECONDS)
    return token, sa_email


def _edition_lock(edition_id: UUID) -> asyncio.Lock:
    lock = _edition_locks.get(edition_id)
    if lock is None:
        lock = _edition_locks[edition_id] = asyncio.Lock()
    return lock


def col_letter(col_index_1based: int) -> str:
    """Converte índice de coluna (1-based) para letra do Sheets (1->A, 27->AA)."""
    if col_index_1based < 1:
        raise ValueError("Índice de coluna precisa ser >= 1.")
    chars: list[str] = []
    n = col_index_1based
    while n > 0:
        n, rem = divmod(n - 1, 26)
        chars.append(chr(ord("A") + rem))
    return "".join(reversed(chars))


def safe_sheet_text(value: str) -> str:
    """Remove caracteres de controle e neutraliza prefixos de fórmula no Sheets."""
    cleaned = "".join(ch if ch == "\n" or ord(ch) >= 32 else " " for ch in value).strip()
    if cleaned.startswith(_FORMULA_PREFIXES):
        return f"'{cleaned}"
    return cleaned


def resolve_hours_tabs(configured_tab: str | None) -> tuple[str, str]:
    """Retorna (aba_principal, aba_resumo) evitando colisão caso a principal seja 'Resumo'."""
    main_tab = (configured_tab or DEFAULT_HOURS_TAB_NAME).strip() or DEFAULT_HOURS_TAB_NAME
    summary_tab = (
        ALT_SUMMARY_TAB_NAME
        if main_tab.casefold() == SUMMARY_TAB_NAME.casefold()
        else SUMMARY_TAB_NAME
    )
    return main_tab, summary_tab


def format_activity_description(entry: ExtensionHourLog) -> str:
    """Monta descrição legível com data para cada lançamento na planilha."""
    notes = (entry.notes or "").strip()
    task_title = entry.task.title.strip() if entry.task else ""
    if task_title and notes:
        base = notes if task_title.casefold() in notes.casefold() else f"{task_title} — {notes}"
    elif notes:
        base = notes
    elif task_title:
        base = task_title
    else:
        base = _CATEGORY_FULL_LABELS.get(entry.category, entry.category.value)
    return safe_sheet_text(f"{base} ({entry.activity_date.strftime('%d/%m/%Y')})")


def build_extension_hours_columns_table(
    entries: list[ExtensionHourLog],
) -> tuple[list[list[Any]], int]:
    """Monta a aba principal em pares de colunas por integrante (padrão 2026.2)."""
    if not entries:
        return ([["Nenhum registro de horas de extensão nesta edição ainda."]], 0)

    grouped: dict[UUID, list[ExtensionHourLog]] = defaultdict(list)
    members_by_id: dict[UUID, User] = {}
    for entry in entries:
        grouped[entry.member_id].append(entry)
        members_by_id[entry.member_id] = entry.member

    ordered_member_ids = sorted(
        grouped,
        key=lambda uid: (members_by_id[uid].full_name.casefold(), str(uid)),
    )
    for uid in ordered_member_ids:
        grouped[uid].sort(
            key=lambda item: (item.activity_date, item.created_at, str(item.id))
        )

    max_entries = max(len(grouped[uid]) for uid in ordered_member_ids)
    header: list[Any] = []
    for uid in ordered_member_ids:
        header.extend(["", safe_sheet_text(members_by_id[uid].full_name)])

    rows: list[list[Any]] = [header]
    for row_idx in range(max_entries):
        row: list[Any] = []
        for uid in ordered_member_ids:
            items = grouped[uid]
            if row_idx < len(items):
                entry = items[row_idx]
                row.extend(
                    [
                        format_activity_description(entry),
                        round(float(entry.hours), 2),
                    ]
                )
            else:
                row.extend(["", ""])
        rows.append(row)

    rows.append([""] * (2 * len(ordered_member_ids)))

    last_data_row = max_entries + 1
    totals_row: list[Any] = []
    for member_idx in range(len(ordered_member_ids)):
        hours_col = col_letter(2 * member_idx + 2)
        totals_row.extend(
            [
                "Total" if member_idx == 0 else "",
                f"=SUM({hours_col}2:{hours_col}{last_data_row})",
            ]
        )
    rows.append(totals_row)
    return rows, len(ordered_member_ids)


def build_extension_hours_summary_table(
    entries: list[ExtensionHourLog],
) -> list[list[Any]]:
    """Monta a aba Resumo normalizada (1 linha por integrante + totais gerais)."""
    header: list[Any] = [
        "Integrante",
        "E-mail",
        "Status",
        "Total (h)",
        "Registros",
        *[label for _, label in CATEGORY_COLUMNS],
    ]
    if not entries:
        return [header]

    members_by_id: dict[UUID, User] = {}
    totals_by_member: dict[UUID, Decimal] = defaultdict(lambda: Decimal("0"))
    counts_by_member: dict[UUID, int] = defaultdict(int)
    by_category: dict[UUID, dict[ExtensionActivityCategory, Decimal]] = defaultdict(
        lambda: defaultdict(lambda: Decimal("0"))
    )

    for entry in entries:
        members_by_id[entry.member_id] = entry.member
        totals_by_member[entry.member_id] += entry.hours
        counts_by_member[entry.member_id] += 1
        by_category[entry.member_id][entry.category] += entry.hours

    ordered_member_ids = sorted(
        members_by_id,
        key=lambda uid: (-totals_by_member[uid], members_by_id[uid].full_name.casefold()),
    )

    rows: list[list[Any]] = [header]
    for uid in ordered_member_ids:
        member = members_by_id[uid]
        rows.append(
            [
                safe_sheet_text(member.full_name),
                safe_sheet_text(member.email),
                "Ativo" if member.is_active else "Inativo",
                round(float(totals_by_member[uid]), 2),
                counts_by_member[uid],
                *[
                    round(float(by_category[uid][cat]), 2)
                    for cat, _ in CATEGORY_COLUMNS
                ],
            ]
        )

    last_row = 1 + len(ordered_member_ids)
    rows.append(
        [
            "TOTAL GERAL",
            "",
            "",
            f"=SUM(D2:D{last_row})",
            f"=SUM(E2:E{last_row})",
            *[
                f"=SUM({col_letter(6 + idx)}2:{col_letter(6 + idx)}{last_row})"
                for idx in range(len(CATEGORY_COLUMNS))
            ],
        ]
    )
    return rows


@dataclass
class ExtensionHoursSheetsPushResult:
    members_count: int
    entries_count: int
    rows_written: int
    main_tab_name: str
    summary_tab_name: str
    service_account_email: str
    last_synced_at: datetime


@asynccontextmanager
async def _http_session(
    client: httpx.AsyncClient | None,
    timeout: float,
) -> AsyncIterator[httpx.AsyncClient]:
    if client is not None:
        yield client
        return
    async with httpx.AsyncClient(timeout=timeout) as http:
        yield http


def _raise_for_google_status(resp: httpx.Response, *, sa_email: str, tab: str) -> None:
    if resp.status_code == 401:
        raise _GoogleTokenRejected
    if resp.status_code >= 400:
        raise _translate_google_error(resp, sa_email=sa_email, tab=tab)


async def _ensure_tabs_exist(
    http: httpx.AsyncClient,
    *,
    spreadsheet_id: str,
    required_tabs: list[str],
    headers: dict[str, str],
    sa_email: str,
    fallback_tab: str,
) -> None:
    meta_url = (
        f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}"
        "?fields=sheets.properties.title"
    )
    try:
        meta_resp = await http.get(meta_url, headers=headers)
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Falha de rede ao consultar abas da planilha no Google Sheets.",
        ) from exc

    _raise_for_google_status(meta_resp, sa_email=sa_email, tab=fallback_tab)

    existing_titles = {
        str(sheet.get("properties", {}).get("title", "")).strip()
        for sheet in meta_resp.json().get("sheets", [])
    }
    missing = [tab for tab in required_tabs if tab not in existing_titles]
    if not missing:
        return

    batch_url = f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}:batchUpdate"
    try:
        batch_resp = await http.post(
            batch_url,
            headers=headers,
            json={"requests": [{"addSheet": {"properties": {"title": tab}}} for tab in missing]},
        )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Falha de rede ao criar aba na planilha do Google Sheets.",
        ) from exc

    _raise_for_google_status(batch_resp, sa_email=sa_email, tab=missing[0])


async def push_extension_hours_to_google_sheets(
    db: AsyncSession,
    edition: Edition,
    settings: Settings,
    *,
    timeout: float = 15.0,
    client: httpx.AsyncClient | None = None,
) -> ExtensionHoursSheetsPushResult:
    """Limpa e reescreve as duas abas da planilha espelho de horas da edição.

    Só um envio por edição roda de cada vez: os que chegarem durante outro esperam a vez e
    leem os lançamentos já com o estado mais novo.
    """
    spreadsheet_id = (edition.hours_sheets_spreadsheet_id or "").strip()
    if not spreadsheet_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Vincule primeiro a planilha do Google Sheets desta edição.",
        )
    if SPREADSHEET_ID_RE.fullmatch(spreadsheet_id) is None:
        # O valor entra no caminho da chamada ao Google; um valor salvo antes da validação
        # existir não pode seguir adiante.
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "O identificador da planilha salvo para esta edição é inválido. "
                "Vincule a planilha de novo."
            ),
        )

    async def push_once() -> ExtensionHoursSheetsPushResult:
        return await _push_locked(
            db,
            edition,
            settings,
            spreadsheet_id=spreadsheet_id,
            timeout=timeout,
            client=client,
        )

    async with _edition_lock(edition.id):
        try:
            return await push_once()
        except _GoogleTokenRejected:
            # O Google recusou o token (vencido ou revogado antes dos 45 minutos): descarta
            # o token em cache e refaz o envio uma vez com um token novo. Os demais erros
            # (400, 403, 404, rede) não dizem nada sobre o token e o deixam no cache.
            _token_cache.clear()
        try:
            return await push_once()
        except _GoogleTokenRejected as exc:
            _token_cache.clear()
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Erro ao comunicar com Google Sheets (401).",
            ) from exc


async def _push_locked(
    db: AsyncSession,
    edition: Edition,
    settings: Settings,
    *,
    spreadsheet_id: str,
    timeout: float,
    client: httpx.AsyncClient | None,
) -> ExtensionHoursSheetsPushResult:
    entries = list(
        (
            await db.execute(
                select(ExtensionHourLog)
                .options(
                    selectinload(ExtensionHourLog.member),
                    selectinload(ExtensionHourLog.task),
                    selectinload(ExtensionHourLog.edition),
                )
                .where(ExtensionHourLog.edition_id == edition.id)
                .order_by(ExtensionHourLog.activity_date.asc(), ExtensionHourLog.created_at.asc())
            )
        )
        .scalars()
        .all()
    )

    main_tab, summary_tab = resolve_hours_tabs(edition.hours_sheets_tab_name)
    columns_rows, members_count = build_extension_hours_columns_table(entries)
    summary_rows = build_extension_hours_summary_table(entries)

    token, sa_email = await _access_token(settings)
    headers = {"Authorization": f"Bearer {token}"}

    async with _http_session(client, timeout) as http:
        await _ensure_tabs_exist(
            http,
            spreadsheet_id=spreadsheet_id,
            required_tabs=[main_tab, summary_tab],
            headers=headers,
            sa_email=sa_email,
            fallback_tab=main_tab,
        )

        for tab_name, values in ((main_tab, columns_rows), (summary_tab, summary_rows)):
            clear_url = (
                f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}/values/"
                f"{_sheet_range(tab_name, 'A1:ZZ')}:clear"
            )
            put_url = (
                f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}/values/"
                f"{_sheet_range(tab_name, 'A1')}?valueInputOption=USER_ENTERED"
            )
            try:
                clear_resp = await http.post(clear_url, headers=headers, json={})
                _raise_for_google_status(clear_resp, sa_email=sa_email, tab=tab_name)
                put_resp = await http.put(put_url, headers=headers, json={"values": values})
            except httpx.HTTPError as exc:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Falha de rede ao enviar horas ao Google Sheets.",
                ) from exc

            _raise_for_google_status(put_resp, sa_email=sa_email, tab=tab_name)

    synced_at = utc_now()
    edition.hours_last_synced_at = synced_at
    return ExtensionHoursSheetsPushResult(
        members_count=members_count,
        entries_count=len(entries),
        rows_written=len(columns_rows) + len(summary_rows),
        main_tab_name=main_tab,
        summary_tab_name=summary_tab,
        service_account_email=sa_email,
        last_synced_at=synced_at,
    )


async def try_auto_sync_extension_hours(
    db: AsyncSession,
    edition: Edition,
    settings: Settings,
    *,
    actor_id: UUID | None,
    client: httpx.AsyncClient | None = None,
) -> bool:
    """Dispara espelhamento automático sem falhar a gravação principal no banco."""
    if not mirror_is_configured(edition, settings):
        return False
    try:
        result = await push_extension_hours_to_google_sheets(
            db, edition, settings, timeout=8.0, client=client
        )
        await record_audit(
            db,
            actor_id=actor_id,
            channel="sync",
            action="extension_hours.sheets_auto_pushed",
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
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Falha no auto-sync de horas de extensão para Google Sheets (edition=%s): %s",
            edition.code,
            exc,
        )
        await db.rollback()
        return False


def mirror_is_configured(edition: Edition, settings: Settings) -> bool:
    return bool(edition.hours_sheets_spreadsheet_id) and settings.google_sheets_enabled


async def run_auto_sync_in_background(
    session_factory: async_sessionmaker[AsyncSession],
    edition_id: UUID,
    settings: Settings,
    *,
    actor_id: UUID | None,
    client: httpx.AsyncClient | None = None,
) -> None:
    """Espelha as horas da edição no Sheets depois que a resposta já foi enviada.

    Usa uma sessão própria (a da requisição já não é do chamador) e nunca levanta erro. Se
    chegar outro pedido para a mesma edição enquanto um envio roda, ele só deixa um aviso:
    o envio em andamento repete a passada ao terminar. Uma rajada de lançamentos vira, no
    máximo, dois envios, e o último já enxerga todos os lançamentos.
    """
    if edition_id in _auto_sync_running:
        _auto_sync_pending[edition_id] = actor_id
        return
    _auto_sync_running.add(edition_id)
    try:
        current_actor = actor_id
        while True:
            _auto_sync_pending.pop(edition_id, None)
            try:
                async with session_factory() as session:
                    edition = await session.get(Edition, edition_id)
                    if edition is not None:
                        await try_auto_sync_extension_hours(
                            session, edition, settings, actor_id=current_actor, client=client
                        )
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Falha no espelhamento em segundo plano das horas (edition_id=%s): %s",
                    edition_id,
                    exc,
                )
            if edition_id not in _auto_sync_pending:
                return
            current_actor = _auto_sync_pending[edition_id]
    finally:
        _auto_sync_running.discard(edition_id)
        _auto_sync_pending.pop(edition_id, None)


def schedule_auto_sync(
    background_tasks: BackgroundTasks,
    db: AsyncSession,
    edition: Edition,
    settings: Settings,
    *,
    actor_id: UUID | None,
) -> bool:
    """Agenda o espelhamento para depois da resposta, se a edição tiver planilha vinculada."""
    if not mirror_is_configured(edition, settings):
        return False
    bind = db.bind
    if bind is None:
        return False
    session_factory = async_sessionmaker(
        bind=bind,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    background_tasks.add_task(
        run_auto_sync_in_background,
        session_factory,
        edition.id,
        settings,
        actor_id=actor_id,
    )
    return True
