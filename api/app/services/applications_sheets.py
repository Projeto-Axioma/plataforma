"""Espelho das inscrições em uma planilha do Drive (PostgreSQL -> Google Sheets).

A planilha leva dados pessoais de candidatos, inclusive menores. Por isso ela é separada
das outras, só a coordenação a vincula, e o envio confere antes com quem ela está
compartilhada: aberta ao domínio inteiro ou a qualquer pessoa com o link, é recusada.

O site é a fonte. A aba é reescrita a cada envio, então anotações da equipe vão em outra
aba da mesma planilha.
"""

import asyncio
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any
from uuid import UUID

import httpx
from fastapi import BackgroundTasks, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.security import ensure_utc
from app.models.base import utc_now
from app.models.edition import Edition
from app.models.selection import (
    Application,
    ApplicationStatus,
    Course,
    CourseModality,
    GradeLevel,
    SchoolType,
)
from app.models.user import User
from app.schemas.operations import SPREADSHEET_ID_RE
from app.services.audit import record_audit
from app.services.extension_hours_sheets import (
    _TOKEN_TTL_SECONDS,
    _CachedToken,
    _credential_key,
    _GoogleTokenRejected,
    _http_session,
    _raise_for_google_status,
    col_letter,
)
from app.services.selection_helpers import get_courses_map
from app.services.sheets_sync import _sheet_range, get_sheets_access_token

logger = logging.getLogger(__name__)

APPLICATIONS_TAB_NAME = "Inscrições"
_NEW_TAB_ROWS = 1000

# Escrever na planilha é da API do Sheets; ver com quem ela está compartilhada, da do Drive.
_SCOPES = (
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.metadata.readonly",
)

# Brasília, sem horário de verão desde 2019.
_BRASILIA = timezone(timedelta(hours=-3))

_MODALITY_LABELS = {
    CourseModality.MINICURSO: "Minicursos",
    CourseModality.EXTENSIVO: "Curso longo",
}
_SCHOOL_TYPE_LABELS = {
    SchoolType.PUBLICA: "Escola pública",
    SchoolType.PRIVADA: "Escola privada",
}
_GRADE_LABELS = {
    GradeLevel.EF_8: "8º ano (ensino fundamental)",
    GradeLevel.EF_9: "9º ano (ensino fundamental)",
    GradeLevel.EM_1: "1º ano (ensino médio)",
    GradeLevel.EM_2: "2º ano (ensino médio)",
    GradeLevel.EM_3: "3º ano (ensino médio)",
}
_STATUS_LABELS = {
    ApplicationStatus.INSCRITO: "Inscrito",
    ApplicationStatus.CONVOCADO: "Convocado",
    ApplicationStatus.LISTA_ESPERA: "Lista de espera",
    ApplicationStatus.NAO_SELECIONADO: "Não selecionado",
    ApplicationStatus.MATRICULADO: "Matriculado",
    ApplicationStatus.DESISTENTE: "Desistente",
}


# --- Tabela -------------------------------------------------------------------------


@dataclass(frozen=True)
class _Entry:
    app: Application
    user: User
    courses: dict[UUID, Course]

    @property
    def is_long(self) -> bool:
        return self.app.modality == CourseModality.EXTENSIVO

    def course_name(self, course_id: UUID | None) -> str:
        """Nome do curso pedido; vazio nos minicursos, que não têm 1ª e 2ª opção."""
        course = self.courses.get(course_id) if course_id and self.is_long else None
        return course.name if course else ""


def _day(value: date) -> str:
    return value.strftime("%d/%m/%Y")


def _moment(value: datetime | None) -> str:
    if value is None:
        return ""
    return ensure_utc(value).astimezone(_BRASILIA).strftime("%d/%m/%Y %H:%M")


def _age_when_applied(app: Application) -> int:
    applied = ensure_utc(app.created_at).astimezone(_BRASILIA).date()
    born = app.birth_date
    return applied.year - born.year - ((applied.month, applied.day) < (born.month, born.day))


def _cell(value: str | int | bool | None) -> str | int:
    """Valor de uma célula. Vazio vai como texto vazio: o Sheets ignora `null`."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "Sim" if value else "Não"
    if isinstance(value, int):
        return value
    return "".join(ch if ch == "\n" or ord(ch) >= 32 else " " for ch in value).strip()


_COLUMNS: tuple[tuple[str, Callable[[_Entry], str | int | bool | None]], ...] = (
    ("Inscrição em", lambda e: _moment(e.app.created_at)),
    ("Nome", lambda e: e.user.full_name),
    ("E-mail", lambda e: e.user.email),
    ("Modalidade", lambda e: _MODALITY_LABELS[e.app.modality]),
    ("1ª opção", lambda e: e.course_name(e.app.first_choice_course_id)),
    ("2ª opção", lambda e: e.course_name(e.app.second_choice_course_id)),
    ("Quer os dois ao mesmo tempo", lambda e: e.app.wants_both_courses if e.is_long else None),
    ("Reingresso", lambda e: e.app.is_returning_student),
    ("Edição anterior", lambda e: e.app.previous_edition_note),
    ("Escola", lambda e: e.app.school_name),
    ("Rede de ensino", lambda e: _SCHOOL_TYPE_LABELS[e.app.school_type]),
    ("Série no início das aulas", lambda e: _GRADE_LABELS[e.app.grade_level]),
    ("Data de nascimento", lambda e: _day(e.app.birth_date)),
    ("Idade na inscrição", lambda e: _age_when_applied(e.app)),
    ("Município", lambda e: e.app.city),
    ("Bairro", lambda e: e.app.neighborhood),
    ("Pode vir aos sábados", lambda e: e.app.available_saturdays),
    ("Instituição parceira", lambda e: e.app.partner_institution),
    ("Conquistas", lambda e: e.app.achievements),
    ("Responsável legal", lambda e: e.app.guardian_name),
    ("E-mail do responsável", lambda e: e.app.guardian_email),
    ("Aceite do Regulamento", lambda e: _moment(e.app.regulation_accepted_at)),
    ("Ciência do responsável", lambda e: _moment(e.app.guardian_consent_at)),
    ("Situação", lambda e: _STATUS_LABELS[e.app.status]),
)
_LAST_COLUMN = col_letter(len(_COLUMNS))


def build_applications_table(
    rows: list[tuple[Application, User]], courses_by_id: dict[UUID, Course]
) -> list[list[str | int]]:
    """Cabeçalho e uma linha por inscrição, na ordem recebida."""
    table: list[list[str | int]] = [[header for header, _ in _COLUMNS]]
    for app, user in rows:
        entry = _Entry(app=app, user=user, courses=courses_by_id)
        table.append([_cell(value(entry)) for _, value in _COLUMNS])
    return table


# --- Google -------------------------------------------------------------------------

# Estado só deste processo (a API roda com um único worker), como no espelho de horas.
_token_cache: dict[str, _CachedToken] = {}
_locks: dict[UUID, asyncio.Lock] = {}
_sync_running: set[UUID] = set()
_sync_pending: dict[UUID, UUID | None] = {}


def reset_applications_sheets_state() -> None:
    """Esquece token, travas e fila (usado nos testes)."""
    _token_cache.clear()
    _locks.clear()
    _sync_running.clear()
    _sync_pending.clear()


async def _access_token(settings: Settings) -> tuple[str, str]:
    key = _credential_key(settings)
    cached = _token_cache.get(key)
    if cached is not None and cached.expires_at > time.monotonic():
        return cached.token, cached.service_account_email
    token, sa_email = await get_sheets_access_token(settings, _SCOPES)
    _token_cache.clear()
    _token_cache[key] = _CachedToken(token, sa_email, time.monotonic() + _TOKEN_TTL_SECONDS)
    return token, sa_email


async def _is_restricted(
    http: httpx.AsyncClient, spreadsheet_id: str, headers: dict[str, str]
) -> bool | None:
    """A planilha só está aberta a pessoas e grupos escolhidos?

    `None` quando não deu para conferir (por exemplo, API do Drive desligada no projeto do
    Google): o envio segue e a tela pede que a coordenação confira à mão.
    """
    try:
        resp = await http.get(
            f"https://www.googleapis.com/drive/v3/files/{spreadsheet_id}/permissions",
            params={
                "fields": "nextPageToken,permissions(type)",
                "pageSize": "100",
                "supportsAllDrives": "true",
            },
            headers=headers,
        )
    except httpx.HTTPError:
        return None
    if resp.status_code == 401:
        raise _GoogleTokenRejected
    if resp.status_code != 200:
        return None
    body = resp.json()
    kinds = {permission.get("type") for permission in body.get("permissions", [])}
    if kinds & {"anyone", "domain"}:
        return False
    return None if body.get("nextPageToken") else True


async def _prepare_tab(
    http: httpx.AsyncClient,
    spreadsheet_id: str,
    *,
    rows_needed: int,
    headers: dict[str, str],
    sa_email: str,
) -> int:
    """Garante a aba com linhas e colunas suficientes; devolve quantas linhas ela tem."""
    base_url = f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}"
    meta = await http.get(
        base_url,
        params={
            "fields": (
                "sheets.properties.sheetId,sheets.properties.title,"
                "sheets.properties.gridProperties"
            )
        },
        headers=headers,
    )
    _raise_for_google_status(meta, sa_email=sa_email, tab=APPLICATIONS_TAB_NAME)

    tab = next(
        (
            sheet["properties"]
            for sheet in meta.json().get("sheets", [])
            if sheet.get("properties", {}).get("title") == APPLICATIONS_TAB_NAME
        ),
        None,
    )
    requests: list[dict[str, Any]] = []
    if tab is None:
        rows = max(_NEW_TAB_ROWS, rows_needed)
        grid = {"rowCount": rows, "columnCount": len(_COLUMNS), "frozenRowCount": 1}
        requests.append(
            {"addSheet": {"properties": {"title": APPLICATIONS_TAB_NAME, "gridProperties": grid}}}
        )
    else:
        grid = tab.get("gridProperties", {})
        rows = max(int(grid.get("rowCount", 0)), rows_needed)
        for dimension, have, need in (
            ("ROWS", int(grid.get("rowCount", 0)), rows_needed),
            ("COLUMNS", int(grid.get("columnCount", 0)), len(_COLUMNS)),
        ):
            if have < need:
                requests.append(
                    {
                        "appendDimension": {
                            "sheetId": tab["sheetId"],
                            "dimension": dimension,
                            "length": need - have,
                        }
                    }
                )
    if requests:
        resp = await http.post(
            f"{base_url}:batchUpdate", headers=headers, json={"requests": requests}
        )
        _raise_for_google_status(resp, sa_email=sa_email, tab=APPLICATIONS_TAB_NAME)
    return rows


@dataclass(frozen=True)
class ApplicationsPushResult:
    applications_count: int
    # Falso quando o Google não deixou ver com quem a planilha está compartilhada.
    sharing_checked: bool
    last_synced_at: datetime


def _bad_request(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


async def _ensure_exclusive(db: AsyncSession, spreadsheet_id: str) -> None:
    """A planilha de horas ou de notas é vista por mais gente: não serve para inscrições."""
    in_use = await db.scalar(
        select(Edition.id).where(Edition.hours_sheets_spreadsheet_id == spreadsheet_id).limit(1)
    ) or await db.scalar(
        select(Course.id).where(Course.sheets_spreadsheet_id == spreadsheet_id).limit(1)
    )
    if in_use:
        raise _bad_request(
            "Esta planilha já recebe as horas ou as notas, que mais gente da equipe vê. "
            "Use uma planilha só para as inscrições."
        )


async def push_applications_to_google_sheets(
    db: AsyncSession,
    edition: Edition,
    settings: Settings,
    *,
    timeout: float = 15.0,
    client: httpx.AsyncClient | None = None,
) -> ApplicationsPushResult:
    """Reescreve a aba de inscrições da planilha vinculada à edição.

    Um envio por edição de cada vez: quem chega durante outro espera e já lê o estado novo.
    """
    spreadsheet_id = (edition.applications_sheets_spreadsheet_id or "").strip()
    if not spreadsheet_id:
        raise _bad_request("Vincule primeiro a planilha de inscrições desta edição.")
    if SPREADSHEET_ID_RE.fullmatch(spreadsheet_id) is None:
        # O valor entra no caminho da chamada ao Google.
        raise _bad_request("O identificador da planilha é inválido. Vincule a planilha de novo.")
    await _ensure_exclusive(db, spreadsheet_id)

    async def push_once() -> ApplicationsPushResult:
        return await _push_locked(
            db, edition, settings, spreadsheet_id, timeout=timeout, client=client
        )

    async with _locks.setdefault(edition.id, asyncio.Lock()):
        try:
            try:
                return await push_once()
            except _GoogleTokenRejected:
                # Token vencido ou revogado: descarta e tenta uma vez com um novo.
                _token_cache.clear()
            return await push_once()
        except _GoogleTokenRejected as exc:
            _token_cache.clear()
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Erro ao comunicar com Google Sheets (401).",
            ) from exc
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Falha de rede ao enviar as inscrições ao Google Sheets.",
            ) from exc


async def _push_locked(
    db: AsyncSession,
    edition: Edition,
    settings: Settings,
    spreadsheet_id: str,
    *,
    timeout: float,
    client: httpx.AsyncClient | None,
) -> ApplicationsPushResult:
    token, sa_email = await _access_token(settings)
    headers = {"Authorization": f"Bearer {token}"}

    async with _http_session(client, timeout) as http:
        restricted = await _is_restricted(http, spreadsheet_id, headers)
        if restricted is False:
            raise _bad_request(
                "Esta planilha está aberta a todo o domínio ou a qualquer pessoa com o "
                "link, e as inscrições têm dados de menores. No Drive, deixe o acesso "
                "geral como Restrito e tente de novo."
            )

        rows = (
            await db.execute(
                select(Application, User)
                .join(User, Application.user_id == User.id)
                .where(Application.edition_id == edition.id)
                .order_by(Application.created_at.asc(), Application.id.asc())
                .execution_options(populate_existing=True)
            )
        ).all()
        table = build_applications_table(
            [(app, user) for app, user in rows], await get_courses_map(db, edition.id)
        )

        tab_rows = await _prepare_tab(
            http,
            spreadsheet_id,
            rows_needed=len(table),
            headers=headers,
            sa_email=sa_email,
        )
        values_url = f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}/values"
        # RAW: o que o candidato digitou entra como texto e nunca vira fórmula.
        written = await http.put(
            f"{values_url}/{_sheet_range(APPLICATIONS_TAB_NAME, 'A1')}?valueInputOption=RAW",
            headers=headers,
            json={"values": table},
        )
        _raise_for_google_status(written, sa_email=sa_email, tab=APPLICATIONS_TAB_NAME)
        if tab_rows > len(table):
            # Só depois de escrever, para a aba nunca ficar vazia no meio do envio.
            leftover = f"A{len(table) + 1}:{_LAST_COLUMN}{tab_rows}"
            cleared = await http.post(
                f"{values_url}/{_sheet_range(APPLICATIONS_TAB_NAME, leftover)}:clear",
                headers=headers,
                json={},
            )
            _raise_for_google_status(cleared, sa_email=sa_email, tab=APPLICATIONS_TAB_NAME)

    synced_at = utc_now()
    edition.applications_last_synced_at = synced_at
    return ApplicationsPushResult(
        applications_count=len(rows),
        sharing_checked=restricted is True,
        last_synced_at=synced_at,
    )


# --- Envio automático ---------------------------------------------------------------


def _mirror_is_configured(edition: Edition, settings: Settings) -> bool:
    return bool(edition.applications_sheets_spreadsheet_id) and settings.google_sheets_enabled


async def run_applications_sync_in_background(
    session_factory: async_sessionmaker[AsyncSession],
    edition_id: UUID,
    settings: Settings,
    *,
    actor_id: UUID | None,
    client: httpx.AsyncClient | None = None,
) -> None:
    """Espelha as inscrições depois que a resposta já saiu. Nunca levanta erro.

    Se chega outro pedido para a mesma edição durante um envio, ele só deixa um aviso e o
    envio em andamento repete a passada: uma turma inteira se inscrevendo junto vira dois
    ou três envios, e o último já enxerga todo mundo.
    """
    if edition_id in _sync_running:
        _sync_pending[edition_id] = actor_id
        return
    _sync_running.add(edition_id)
    try:
        current_actor = actor_id
        while True:
            _sync_pending.pop(edition_id, None)
            try:
                async with session_factory() as session:
                    edition = await session.get(Edition, edition_id)
                    if edition is not None and _mirror_is_configured(edition, settings):
                        result = await push_applications_to_google_sheets(
                            session, edition, settings, timeout=8.0, client=client
                        )
                        await record_audit(
                            session,
                            actor_id=current_actor,
                            channel="sync",
                            action="selection.sheets_auto_pushed",
                            target=str(edition.id),
                            metadata={
                                "edition_code": edition.code,
                                "applications_count": result.applications_count,
                            },
                        )
                        await session.commit()
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Falha ao espelhar as inscrições no Google Sheets (edition_id=%s): %s",
                    edition_id,
                    exc,
                )
            if edition_id not in _sync_pending:
                return
            current_actor = _sync_pending[edition_id]
    finally:
        _sync_running.discard(edition_id)
        _sync_pending.pop(edition_id, None)


def schedule_applications_sync(
    background_tasks: BackgroundTasks,
    db: AsyncSession,
    edition: Edition,
    settings: Settings,
    *,
    actor_id: UUID | None,
) -> None:
    """Agenda o espelho para depois da resposta, se a edição tem planilha vinculada."""
    if not _mirror_is_configured(edition, settings) or db.bind is None:
        return
    session_factory = async_sessionmaker(
        bind=db.bind, class_=AsyncSession, expire_on_commit=False, autoflush=False
    )
    background_tasks.add_task(
        run_applications_sync_in_background,
        session_factory,
        edition.id,
        settings,
        actor_id=actor_id,
    )
