import asyncio
import csv
import io
import math
import re
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx
from fastapi import HTTPException, status
from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2 import service_account
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.academic import Assessment, AttendanceRecord, ClassSession, Grade
from app.models.base import utc_now
from app.models.selection import Application, ApplicationStatus, Course
from app.models.user import User
from app.schemas.academic import is_valid_spreadsheet_id
from app.services.attendance import compute_student_attendance_summary
from app.services.grades import compute_weighted_average

_SHEETS_SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


@dataclass
class GradeDiffItem:
    student_user_id: UUID
    student_email: str
    student_name: str
    assessment_id: UUID
    assessment_title: str
    old_score: float | None
    new_score: float


@dataclass
class GradesImportPreview:
    changes: list[GradeDiffItem]
    unchanged_count: int
    warnings: list[str]


@dataclass
class GradesImportResult:
    applied_count: int
    # Um item por nota gravada: aluno, avaliação, valor anterior e novo (só identificadores
    # e números), para a trilha de auditoria.
    audit_changes: list[dict[str, Any]]


# Teto de avisos devolvidos na prévia: uma planilha cheia de erros não pode gerar uma
# resposta gigante.
_MAX_PREVIEW_WARNINGS = 50

_UNSAFE_FILENAME_CHARS = re.compile(r"[^A-Za-z0-9._-]+")


def safe_filename_part(value: str, *, fallback: str = "arquivo", max_length: int = 64) -> str:
    """Reduz um texto a `[A-Za-z0-9._-]` para uso em nome de arquivo de download.

    `slug` e `code` hoje só vêm do seed, mas um valor com aspas, barras ou quebras de
    linha quebraria o cabeçalho `Content-Disposition`. Sequências de caracteres fora do
    conjunto viram um único hífen; sobrando só pontuação, usa-se o texto padrão.
    """
    cleaned = _UNSAFE_FILENAME_CHARS.sub("-", value).strip("._-")[:max_length].strip("._-")
    return cleaned or fallback


def _column_label(index: int) -> str:
    """Posição de coluna (base 0) no estilo planilha: 0 -> A, 25 -> Z, 26 -> AA."""
    label = ""
    number = index + 1
    while number > 0:
        number, remainder = divmod(number - 1, 26)
        label = chr(ord("A") + remainder) + label
    return label


def require_valid_spreadsheet_id(course: Course) -> str:
    """Devolve o ID da planilha da turma, recusando valor ausente ou fora do padrão.

    O ID entra no caminho da chamada ao Google. Valores gravados antes da validação
    (com `/`, `?` ou `#`) não podem mudar esse caminho.
    """
    if not course.sheets_spreadsheet_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Informe primeiro o ID da planilha do Google Sheets nesta turma.",
        )
    if not is_valid_spreadsheet_id(course.sheets_spreadsheet_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "O ID da planilha vinculado a esta turma é inválido. Peça a um ADM para "
                "corrigi-lo na aba Turmas."
            ),
        )
    return course.sheets_spreadsheet_id


def _refresh_sa_token_sync(sa_info: dict[str, Any], scopes: Sequence[str]) -> str:
    creds = service_account.Credentials.from_service_account_info(
        sa_info,
        scopes=scopes,
    )
    creds.refresh(GoogleAuthRequest())
    if not creds.token:
        raise RuntimeError("Token OAuth não retornado pela Service Account.")
    return str(creds.token)


async def get_sheets_access_token(
    settings: Settings, scopes: Sequence[str] = _SHEETS_SCOPES
) -> tuple[str, str]:
    sa_info = settings.load_service_account_info()
    if sa_info is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Google Sheets ainda não configurado. Defina "
                "GOOGLE_SERVICE_ACCOUNT_JSON_B64 no ambiente da API."
            ),
        )
    client_email = str(sa_info.get("client_email", ""))
    try:
        token = await asyncio.to_thread(_refresh_sa_token_sync, sa_info, scopes)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Não foi possível autenticar a Service Account no Google.",
        ) from exc
    return token, client_email


def _format_score_cell(score: float | None) -> str:
    if score is None:
        return ""
    if float(score).is_integer():
        return str(int(score))
    return f"{score:.2f}".rstrip("0").rstrip(".")


_FORMULA_PREFIXES = ("=", "+", "-", "@")


def neutralize_formula_text(value: str) -> str:
    """Impede que um texto de usuário vire fórmula no Sheets, Excel ou LibreOffice.

    Nome, e-mail e título de avaliação vêm de usuários. Um valor começando por `=`,
    `+`, `-` ou `@` seria interpretado como fórmula ao ser gravado com `USER_ENTERED`
    ou ao abrir o CSV exportado. O apóstrofo inicial força a leitura como texto (no
    Sheets ele não aparece na célula). Caracteres de controle viram espaço.
    """
    cleaned = "".join(ch if ord(ch) >= 32 else " " for ch in value)
    if cleaned.lstrip().startswith(_FORMULA_PREFIXES):
        return "'" + cleaned.lstrip()
    return cleaned


async def build_course_table(
    db: AsyncSession,
    course: Course,
) -> tuple[list[list[str]], list[Assessment]]:
    roster_rows = (
        await db.execute(
            select(Application, User)
            .join(User, Application.user_id == User.id)
            .where(
                Application.assigned_course_id == course.id,
                Application.status == ApplicationStatus.MATRICULADO,
            )
            .order_by(User.full_name.asc())
        )
    ).all()

    sessions = list(
        (
            await db.execute(
                select(ClassSession)
                .where(ClassSession.course_id == course.id)
                .order_by(ClassSession.session_date.asc())
            )
        )
        .scalars()
        .all()
    )
    session_ids = [s.id for s in sessions]
    records_by_student: dict[UUID, dict[UUID, AttendanceRecord]] = defaultdict(dict)
    if session_ids:
        recs = (
            await db.execute(
                select(AttendanceRecord).where(
                    AttendanceRecord.session_id.in_(session_ids)
                )
            )
        ).scalars().all()
        for rec in recs:
            records_by_student[rec.student_user_id][rec.session_id] = rec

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
        all_grades = (
            await db.execute(
                select(Grade).where(Grade.assessment_id.in_(assessment_ids))
            )
        ).scalars().all()
        for grade in all_grades:
            grades_by_student[grade.student_user_id][grade.assessment_id] = grade

    header = [
        "email",
        "aluno",
        "frequencia_pct",
        "elegivel_75",
        "media",
        *[neutralize_formula_text(a.title) for a in assessments],
    ]
    rows: list[list[str]] = [header]

    for _app, user in roster_rows:
        att = compute_student_attendance_summary(
            sessions, records_by_student.get(user.id, {})
        )
        student_grades = grades_by_student.get(user.id, {})
        avg = compute_weighted_average(assessments, student_grades)

        row = [
            neutralize_formula_text(user.email),
            neutralize_formula_text(user.full_name),
            _format_score_cell(att.frequency_pct),
            "Sim" if att.eligible_certificate else "Não",
            _format_score_cell(avg),
            *[
                _format_score_cell(
                    student_grades[a.id].score if a.id in student_grades else None
                )
                for a in assessments
            ],
        ]
        rows.append(row)

    return rows, assessments


def export_course_csv(rows: list[list[str]]) -> str:
    buffer = io.StringIO()
    # Todas as células entre aspas: um `;` dentro de um nome não parte a coluna no Excel em
    # português e deixa o resto do texto virar fórmula.
    writer = csv.writer(buffer, quoting=csv.QUOTE_ALL)
    writer.writerows(rows)
    return buffer.getvalue()


def parse_csv_rows(csv_text: str) -> list[list[str]]:
    cleaned = csv_text.lstrip("\ufeff").strip()
    if not cleaned:
        return []
    first_line = cleaned.splitlines()[0]
    delimiter = ";" if first_line.count(";") > first_line.count(",") else ","
    reader = csv.reader(io.StringIO(cleaned), delimiter=delimiter)
    return [[cell.strip() for cell in row] for row in reader if any(c.strip() for c in row)]


def _sheet_range(tab_name: str, suffix: str) -> str:
    safe_tab = tab_name.replace("'", "''")
    return quote(f"'{safe_tab}'!{suffix}", safe="")


def _translate_google_error(
    resp: httpx.Response, *, sa_email: str, tab: str
) -> HTTPException:
    if resp.status_code == 403:
        return HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "A Service Account não tem permissão nesta planilha. "
                f"Compartilhe como Editor com: {sa_email}"
            ),
        )
    if resp.status_code == 404:
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Planilha ou aba '{tab}' não encontrada no Google Sheets.",
        )
    if resp.status_code == 400:
        return HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Verifique o ID da planilha e se existe uma aba chamada '{tab}' "
                "no Google Sheets."
            ),
        )
    return HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail=f"Erro ao comunicar com Google Sheets ({resp.status_code}).",
    )


async def push_course_to_google_sheets(
    db: AsyncSession,
    course: Course,
    settings: Settings,
) -> tuple[int, str, str]:
    spreadsheet_id = require_valid_spreadsheet_id(course)

    tab = (course.sheets_tab_name or "Axioma").strip() or "Axioma"
    token, sa_email = await get_sheets_access_token(settings)
    rows, _ = await build_course_table(db, course)

    url = (
        f"https://sheets.googleapis.com/v4/spreadsheets/"
        f"{spreadsheet_id}/values/{_sheet_range(tab, 'A1')}"
        f"?valueInputOption=USER_ENTERED"
    )
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.put(
                url,
                headers={"Authorization": f"Bearer {token}"},
                json={"values": rows},
            )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Falha de rede ao enviar dados ao Google Sheets.",
        ) from exc

    if resp.status_code >= 400:
        raise _translate_google_error(resp, sa_email=sa_email, tab=tab)

    course.last_synced_at = utc_now()
    return len(rows), tab, sa_email


async def pull_rows_from_google_sheets(
    course: Course,
    settings: Settings,
) -> list[list[str]]:
    spreadsheet_id = require_valid_spreadsheet_id(course)

    tab = (course.sheets_tab_name or "Axioma").strip() or "Axioma"
    token, sa_email = await get_sheets_access_token(settings)
    url = (
        f"https://sheets.googleapis.com/v4/spreadsheets/"
        f"{spreadsheet_id}/values/{_sheet_range(tab, 'A1:ZZ')}"
    )
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(url, headers={"Authorization": f"Bearer {token}"})
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Falha de rede ao ler dados do Google Sheets.",
        ) from exc

    if resp.status_code >= 400:
        raise _translate_google_error(resp, sa_email=sa_email, tab=tab)

    values = resp.json().get("values") or []
    return [[str(cell).strip() for cell in row] for row in values]


async def build_grades_import_diff(
    db: AsyncSession,
    course: Course,
    rows: list[list[str]],
) -> GradesImportPreview:
    if len(rows) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A planilha precisa ter cabeçalho e ao menos uma linha de aluno.",
        )

    headers = [h.strip().lower() for h in rows[0]]
    if "email" not in headers:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A primeira linha da planilha precisa conter a coluna 'email'.",
        )
    email_col = headers.index("email")

    assessments = list(
        (
            await db.execute(
                select(Assessment).where(Assessment.course_id == course.id)
            )
        )
        .scalars()
        .all()
    )
    assessment_by_header = {a.title.strip().lower(): a for a in assessments}

    col_to_assessment: dict[int, Assessment] = {}
    first_col_of_assessment: dict[UUID, int] = {}
    repeated_columns: list[tuple[int, int]] = []
    for idx, col_name in enumerate(headers):
        if col_name in assessment_by_header:
            assessment = assessment_by_header[col_name]
            if assessment.id in first_col_of_assessment:
                # Duas colunas com o título da mesma avaliação: vale a primeira.
                repeated_columns.append((idx, first_col_of_assessment[assessment.id]))
                continue
            first_col_of_assessment[assessment.id] = idx
            col_to_assessment[idx] = assessment

    if not col_to_assessment:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Nenhuma coluna da planilha corresponde aos títulos das avaliações "
                "cadastradas nesta turma."
            ),
        )

    roster = (
        await db.execute(
            select(User)
            .join(Application, Application.user_id == User.id)
            .where(
                Application.assigned_course_id == course.id,
                Application.status == ApplicationStatus.MATRICULADO,
            )
        )
    ).scalars().all()
    students_by_email = {u.email.lower(): u for u in roster}

    existing_grades = (
        await db.execute(
            select(Grade).where(
                Grade.assessment_id.in_([a.id for a in assessments])
            )
        )
    ).scalars().all()
    grade_lookup = {
        (g.student_user_id, g.assessment_id): g.score for g in existing_grades
    }

    changes: list[GradeDiffItem] = []
    unchanged_count = 0
    warnings: list[str] = []
    omitted_warnings = 0

    def warn(message: str) -> None:
        # Os avisos citam só linha e coluna: o conteúdo das células não volta na resposta,
        # para a prévia não servir de leitura de uma planilha alheia.
        nonlocal omitted_warnings
        if len(warnings) < _MAX_PREVIEW_WARNINGS:
            warnings.append(message)
        else:
            omitted_warnings += 1

    for repeated, first in repeated_columns:
        warn(
            f"Coluna {_column_label(repeated)}: o título desta avaliação já aparece na "
            f"coluna {_column_label(first)}; a coluna repetida foi ignorada."
        )

    # Aluno e avaliação já lidos (com a linha de origem): o mesmo e-mail em duas linhas
    # não pode propor duas notas para o mesmo par, que a confirmação recusaria.
    seen_cells: dict[tuple[UUID, UUID], int] = {}
    repeated_rows: set[int] = set()
    email_column = _column_label(email_col)
    for row_idx, row in enumerate(rows[1:], start=2):
        if email_col >= len(row):
            continue
        email = row[email_col].strip().lower()
        if not email:
            continue
        student = students_by_email.get(email)
        if student is None:
            warn(
                f"Linha {row_idx}, coluna {email_column}: o e-mail não corresponde "
                "a um aluno matriculado nesta turma."
            )
            continue

        for col_idx, assessment in col_to_assessment.items():
            raw_cell = row[col_idx].strip() if col_idx < len(row) else ""
            if raw_cell == "":
                continue
            column = _column_label(col_idx)
            try:
                parsed = round(float(raw_cell.replace(",", ".")), 2)
            except ValueError:
                warn(f"Linha {row_idx}, coluna {column}: o valor não é um número.")
                continue

            if not math.isfinite(parsed):
                warn(f"Linha {row_idx}, coluna {column}: o valor não é um número válido.")
                continue

            if parsed < 0 or parsed > assessment.max_score:
                warn(
                    f"Linha {row_idx}, coluna {column}: a nota está fora do intervalo "
                    f"permitido (0 a {assessment.max_score})."
                )
                continue

            first_row = seen_cells.setdefault((student.id, assessment.id), row_idx)
            if first_row != row_idx:
                if row_idx not in repeated_rows:
                    repeated_rows.add(row_idx)
                    warn(
                        f"Linha {row_idx}, coluna {email_column}: este aluno já aparece "
                        f"na linha {first_row}; as notas repetidas desta linha foram "
                        "ignoradas."
                    )
                continue

            old_score = grade_lookup.get((student.id, assessment.id))
            if old_score is None or abs(old_score - parsed) > 1e-4:
                changes.append(
                    GradeDiffItem(
                        student_user_id=student.id,
                        student_email=student.email,
                        student_name=student.full_name,
                        assessment_id=assessment.id,
                        assessment_title=assessment.title,
                        old_score=old_score,
                        new_score=parsed,
                    )
                )
            else:
                unchanged_count += 1

    if omitted_warnings:
        warnings.append(f"Mais {omitted_warnings} aviso(s) não foram exibidos.")

    return GradesImportPreview(
        changes=changes,
        unchanged_count=unchanged_count,
        warnings=warnings,
    )


async def apply_grades_import_diff(
    db: AsyncSession,
    course: Course,
    changes: list[tuple[UUID, UUID, float]],
    actor_id: UUID,
) -> GradesImportResult:
    seen_pairs: set[tuple[UUID, UUID]] = set()
    for student_user_id, assessment_id, _score in changes:
        pair = (student_user_id, assessment_id)
        if pair in seen_pairs:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Há alteração repetida para o mesmo aluno e a mesma avaliação.",
            )
        seen_pairs.add(pair)

    roster_ids = set(
        (
            await db.execute(
                select(Application.user_id).where(
                    Application.assigned_course_id == course.id,
                    Application.status == ApplicationStatus.MATRICULADO,
                )
            )
        )
        .scalars()
        .all()
    )
    assessments_by_id = {
        a.id: a
        for a in (
            await db.execute(
                select(Assessment).where(Assessment.course_id == course.id)
            )
        )
        .scalars()
        .all()
    }

    audit_changes: list[dict[str, Any]] = []
    for student_user_id, assessment_id, new_score in changes:
        if student_user_id not in roster_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Há estudante na alteração que não pertence a esta turma.",
            )
        assessment = assessments_by_id.get(assessment_id)
        if assessment is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Há avaliação na alteração que não pertence a esta turma.",
            )
        if not math.isfinite(new_score):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Há nota inválida na alteração.",
            )
        rounded = round(new_score, 2)
        if rounded < 0 or rounded > assessment.max_score:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Nota {rounded} inválida para '{assessment.title}' "
                    f"(máximo {assessment.max_score})."
                ),
            )

        existing = (
            await db.execute(
                select(Grade).where(
                    Grade.assessment_id == assessment.id,
                    Grade.student_user_id == student_user_id,
                )
            )
        ).scalar_one_or_none()
        old_score = existing.score if existing is not None else None
        if existing is None:
            db.add(
                Grade(
                    assessment_id=assessment.id,
                    student_user_id=student_user_id,
                    score=rounded,
                    question_scores_json={},
                    updated_by_id=actor_id,
                )
            )
        else:
            existing.score = rounded
            existing.updated_by_id = actor_id
        audit_changes.append(
            {
                "student_user_id": str(student_user_id),
                "assessment_id": str(assessment.id),
                "old_score": old_score,
                "new_score": rounded,
            }
        )

    course.last_synced_at = utc_now()
    return GradesImportResult(applied_count=len(audit_changes), audit_changes=audit_changes)
