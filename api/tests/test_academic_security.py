"""Segurança do módulo acadêmico e da sincronização com o Google Sheets (T-06).

Cobre AUZ-03, AUZ-04 (parte do aluno), AUZ-05, INJ-03 e INJ-04: identificador de planilha
validado, só ADM vincula a planilha, aluno sem campos internos da turma, avisos da prévia sem
conteúdo de células, auditoria por aluno, limites de entrada e nome de arquivo seguro.
"""

import csv
import io
import json
import math
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.audit import AuditLog
from app.models.base import utc_now
from app.models.selection import Course
from app.models.user import User, UserRole
from app.services import sheets_sync

SHEET_ID = "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789_-aBcD"  # 44 caracteres, como os reais
OTHER_SHEET_ID = "1ZyXwVuTsRqPoNmLkJiHgFeDcBa9876543210_-ZyXw"


async def _dev_login(client: AsyncClient, role: UserRole) -> dict[str, object]:
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


async def _calc_course_id(client: AsyncClient) -> str:
    resp = await client.get("/api/v1/academic/courses")
    assert resp.status_code == 200, resp.text
    return str(next(c["id"] for c in resp.json() if c["slug"] == "calculo-probabilidade"))


async def _audit_rows(db: AsyncSession, action: str) -> list[AuditLog]:
    return list(
        (
            await db.execute(
                select(AuditLog).where(AuditLog.action == action).order_by(AuditLog.created_at)
            )
        )
        .scalars()
        .all()
    )


async def _stored_course_fields(db: AsyncSession, course_id: str) -> tuple[str | None, str | None]:
    row = (
        await db.execute(
            select(Course.sheets_spreadsheet_id, Course.sheets_tab_name).where(
                Course.id == UUID(course_id)
            )
        )
    ).one()
    return row[0], row[1]


# ----------------------------------------------------------------------------
# AUZ-03: identificador da planilha validado e restrito a ADM
# ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_id",
    [
        "curto",  # menos de 20 caracteres
        "a" * 19,
        "a" * 101,
        "1AbCdEfGhIjKlMnOpQrStUv/../../outra",  # barras mudariam o caminho da chamada
        "1AbCdEfGhIjKlMnOpQrStUv?majorDimension=COLUMNS",
        "1AbCdEfGhIjKlMnOpQrStUv#gid=0",
        "1AbCdEfGhIjKlMnOpQrSt Uv",
        "1AbCdEfGhIjKlMnOpQrStUv%2F..%2Fx",
        "1AbCdEfGhIjKlMnOpQrStUv\x00abc",
    ],
)
async def test_course_spreadsheet_id_must_match_the_google_pattern(
    client: AsyncClient,
    db_session: AsyncSession,
    bad_id: str,
) -> None:
    await _dev_login(client, UserRole.ADM)
    course_id = await _calc_course_id(client)

    resp = await client.patch(
        f"/api/v1/academic/courses/{course_id}",
        json={"sheets_spreadsheet_id": bad_id},
    )
    assert resp.status_code == 422, resp.text
    assert (await _stored_course_fields(db_session, course_id))[0] is None


async def test_course_spreadsheet_id_accepts_id_and_full_link_and_clearing(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await _dev_login(client, UserRole.ADM)
    course_id = await _calc_course_id(client)
    url = f"/api/v1/academic/courses/{course_id}"

    plain = await client.patch(url, json={"sheets_spreadsheet_id": SHEET_ID})
    assert plain.status_code == 200, plain.text
    assert plain.json()["sheets_spreadsheet_id"] == SHEET_ID

    link = await client.patch(
        url,
        json={
            "sheets_spreadsheet_id": (
                f"https://docs.google.com/spreadsheets/d/{OTHER_SHEET_ID}/edit?gid=0#gid=0"
            )
        },
    )
    assert link.status_code == 200, link.text
    assert link.json()["sheets_spreadsheet_id"] == OTHER_SHEET_ID

    cleared = await client.patch(url, json={"sheets_spreadsheet_id": None})
    assert cleared.status_code == 200
    assert cleared.json()["sheets_spreadsheet_id"] is None
    assert (await _stored_course_fields(db_session, course_id))[0] is None


async def test_only_adm_can_change_the_course_spreadsheet_and_tab(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await _dev_login(client, UserRole.ADM)
    course_id = await _calc_course_id(client)
    url = f"/api/v1/academic/courses/{course_id}"
    assert (
        await client.patch(
            url, json={"sheets_spreadsheet_id": SHEET_ID, "sheets_tab_name": "Notas"}
        )
    ).status_code == 200

    await _dev_login(client, UserRole.MEMBRO)
    for forbidden in (
        {"sheets_spreadsheet_id": OTHER_SHEET_ID},
        {"sheets_spreadsheet_id": None},
        {"sheets_tab_name": "Outra aba"},
        {"sheets_spreadsheet_id": OTHER_SHEET_ID, "sheets_tab_name": "Notas"},
    ):
        resp = await client.patch(url, json=forbidden)
        assert resp.status_code == 403, (forbidden, resp.text)
        assert "ADM" in resp.json()["detail"]
    # Nada mudou depois das tentativas.
    assert await _stored_course_fields(db_session, course_id) == (SHEET_ID, "Notas")

    # Reenviar os valores atuais não altera nada: o formulário atual da equipe segue funcionando.
    same = await client.patch(
        url, json={"sheets_spreadsheet_id": SHEET_ID, "sheets_tab_name": "Notas"}
    )
    assert same.status_code == 200, same.text

    # SUPERVISOR e ALUNO nunca mudam a configuração da turma.
    for role in (UserRole.SUPERVISOR, UserRole.ALUNO):
        await _dev_login(client, role)
        assert (
            await client.patch(url, json={"sheets_spreadsheet_id": OTHER_SHEET_ID})
        ).status_code == 403
    assert await _stored_course_fields(db_session, course_id) == (SHEET_ID, "Notas")


async def test_course_config_audit_records_old_and_new_values(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await _dev_login(client, UserRole.ADM)
    course_id = await _calc_course_id(client)
    url = f"/api/v1/academic/courses/{course_id}"
    await client.patch(url, json={"sheets_spreadsheet_id": SHEET_ID, "sheets_tab_name": "Notas"})
    await client.patch(url, json={"sheets_spreadsheet_id": OTHER_SHEET_ID})

    rows = await _audit_rows(db_session, "academic.course_config_updated")
    assert len(rows) == 2
    first, second = rows[0].metadata_json["changes"], rows[1].metadata_json["changes"]
    assert first["sheets_spreadsheet_id"] == {"old": None, "new": SHEET_ID}
    assert first["sheets_tab_name"] == {"old": "Axioma", "new": "Notas"}
    assert second == {"sheets_spreadsheet_id": {"old": SHEET_ID, "new": OTHER_SHEET_ID}}


async def test_course_patch_without_changes_neither_writes_nor_audits(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await _dev_login(client, UserRole.MEMBRO)
    course_id = await _calc_course_id(client)
    course = (
        await db_session.execute(select(Course).where(Course.id == UUID(course_id)))
    ).scalar_one()
    course.sheets_tab_name = None
    await db_session.commit()
    url = f"/api/v1/academic/courses/{course_id}"

    # MEMBRO manda corpo vazio e o texto padrão da aba (que equivale a "sem aba"): nada
    # muda, então nada é gravado, nem a aba (de vazio para "Axioma"), nem a auditoria.
    for body in ({}, {"sheets_tab_name": "Axioma"}, {"sheets_tab_name": ""}):
        resp = await client.patch(url, json=body)
        assert resp.status_code == 200, (body, resp.text)
    assert (await _stored_course_fields(db_session, course_id))[1] is None
    assert await _audit_rows(db_session, "academic.course_config_updated") == []

    # ADM com uma mudança real continua gravando e auditando.
    await _dev_login(client, UserRole.ADM)
    changed = await client.patch(url, json={"sheets_tab_name": "Notas"})
    assert changed.status_code == 200, changed.text
    assert (await _stored_course_fields(db_session, course_id))[1] == "Notas"
    rows = await _audit_rows(db_session, "academic.course_config_updated")
    assert len(rows) == 1
    assert rows[0].metadata_json["changes"] == {
        "sheets_tab_name": {"old": None, "new": "Notas"}
    }


async def test_stored_spreadsheet_id_outside_the_pattern_never_reaches_google(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Valor gravado antes da validação (com `/`, `?` ou `#`) não pode virar caminho de chamada."""
    await _dev_login(client, UserRole.MEMBRO)
    course_id = await _calc_course_id(client)
    course = (
        await db_session.execute(select(Course).where(Course.id == UUID(course_id)))
    ).scalar_one()
    course.sheets_spreadsheet_id = "abc/../../outra-planilha?x=1#frag"
    await db_session.commit()

    async def fail_token(_settings: Settings) -> tuple[str, str]:
        raise AssertionError("não deveria pedir token ao Google com ID inválido")

    monkeypatch.setattr(sheets_sync, "get_sheets_access_token", fail_token)

    push = await client.post(f"/api/v1/academic/courses/{course_id}/sheets/push")
    assert push.status_code == 400, push.text
    assert "ADM" in push.json()["detail"]
    pull = await client.post(
        f"/api/v1/academic/courses/{course_id}/sheets/pull-preview",
        json={"source": "google_sheets"},
    )
    assert pull.status_code == 400, pull.text


# ----------------------------------------------------------------------------
# AUZ-04 (parte do aluno): resposta de turma sem campos internos
# ----------------------------------------------------------------------------

_INTERNAL_COURSE_FIELDS = {
    "github_path",
    "sheets_spreadsheet_id",
    "sheets_tab_name",
    "last_synced_at",
}


async def test_student_course_list_has_no_github_or_sheets_fields(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await _dev_login(client, UserRole.ADM)
    course_id = await _calc_course_id(client)
    await client.patch(
        f"/api/v1/academic/courses/{course_id}",
        json={"sheets_spreadsheet_id": SHEET_ID, "sheets_tab_name": "Notas"},
    )
    course = (
        await db_session.execute(select(Course).where(Course.id == UUID(course_id)))
    ).scalar_one()
    course.last_synced_at = utc_now()
    await db_session.commit()

    await _dev_login(client, UserRole.ALUNO)
    student_list = await client.get("/api/v1/academic/courses")
    assert student_list.status_code == 200
    assert student_list.json(), "o aluno matriculado deve ver a própria turma"
    for item in student_list.json():
        assert _INTERNAL_COURSE_FIELDS.isdisjoint(item), item
        assert {"id", "slug", "name", "modality", "enrolled_count"} <= set(item)
    assert SHEET_ID not in student_list.text

    # A equipe continua vendo tudo, na lista, no roster e no diário.
    for role in (UserRole.MEMBRO, UserRole.SUPERVISOR, UserRole.ADM):
        await _dev_login(client, role)
        staff_list = await client.get("/api/v1/academic/courses")
        calc = next(c for c in staff_list.json() if c["id"] == course_id)
        assert _INTERNAL_COURSE_FIELDS <= set(calc)
        assert calc["sheets_spreadsheet_id"] == SHEET_ID
        assert calc["sheets_tab_name"] == "Notas"
        assert calc["last_synced_at"] is not None
        assert calc["github_path"]
        roster = await client.get(f"/api/v1/academic/courses/{course_id}/roster")
        assert roster.json()["course"]["sheets_spreadsheet_id"] == SHEET_ID
        gradebook = await client.get(f"/api/v1/academic/courses/{course_id}/gradebook")
        assert gradebook.json()["course"]["sheets_spreadsheet_id"] == SHEET_ID


# ----------------------------------------------------------------------------
# AUZ-03: a prévia da importação não devolve conteúdo de células
# ----------------------------------------------------------------------------


async def test_pull_preview_warnings_never_echo_cell_contents(client: AsyncClient) -> None:
    await _dev_login(client, UserRole.MEMBRO)
    course_id = await _calc_course_id(client)

    csv_payload = (
        "email;Lista 1;Prova 1\n"
        "segredo.alheio@exemplo.org;7;7\n"
        "aluno@dev.axioma.example;texto-secreto-xyz;nan\n"
        "aluno@dev.axioma.example;42;inf\n"
        "aluno@dev.axioma.example;-5;-inf\n"
    )
    resp = await client.post(
        f"/api/v1/academic/courses/{course_id}/sheets/pull-preview",
        json={"source": "csv", "csv_content": csv_payload},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()

    # Nenhuma nota inválida ("nan", "inf") vira alteração proposta.
    assert body["changes"] == []
    assert len(body["warnings"]) == 7
    for warning in body["warnings"]:
        assert warning.startswith("Linha "), warning
        assert ", coluna " in warning, warning
    for leaked in ("segredo.alheio", "exemplo.org", "texto-secreto-xyz", "42", "-5", "inf", "nan"):
        assert leaked not in resp.text, leaked
    assert body["warnings"][0].startswith("Linha 2, coluna A:")
    assert any(w.startswith("Linha 3, coluna B:") for w in body["warnings"])
    assert any(w.startswith("Linha 3, coluna C:") for w in body["warnings"])


async def test_pull_preview_caps_the_number_of_warnings(client: AsyncClient) -> None:
    await _dev_login(client, UserRole.MEMBRO)
    course_id = await _calc_course_id(client)
    rows = "\n".join(f"intruso{i}@exemplo.org;5" for i in range(80))
    resp = await client.post(
        f"/api/v1/academic/courses/{course_id}/sheets/pull-preview",
        json={"source": "csv", "csv_content": f"email;Lista 1\n{rows}\n"},
    )
    assert resp.status_code == 200, resp.text
    warnings = resp.json()["warnings"]
    assert len(warnings) == 51
    assert warnings[-1] == "Mais 30 aviso(s) não foram exibidos."


async def test_pull_preview_flags_repeated_rows_and_columns_without_duplicate_changes(
    client: AsyncClient,
) -> None:
    await _dev_login(client, UserRole.MEMBRO)
    course_id = await _calc_course_id(client)

    # "Lista 1" em duas colunas e o mesmo aluno em duas linhas.
    csv_payload = (
        "email;Lista 1;Lista 1;Prova 1\n"
        "aluno@dev.axioma.example;9,25;8,75;7,5\n"
        "aluno@dev.axioma.example;6,5;5,5;4,5\n"
    )
    resp = await client.post(
        f"/api/v1/academic/courses/{course_id}/sheets/pull-preview",
        json={"source": "csv", "csv_content": csv_payload},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()

    # Vale a primeira coluna e a primeira linha; nada repetido chega às alterações.
    pairs = [(c["student_user_id"], c["assessment_id"]) for c in body["changes"]]
    assert len(pairs) == len(set(pairs))
    assert {c["assessment_title"]: c["new_score"] for c in body["changes"]} == {
        "Lista 1": 9.25,
        "Prova 1": 7.5,
    }
    # Os avisos dizem onde está a repetição, sem repetir o conteúdo das células.
    assert body["warnings"] == [
        "Coluna C: o título desta avaliação já aparece na coluna B; a coluna repetida "
        "foi ignorada.",
        "Linha 3, coluna A: este aluno já aparece na linha 2; as notas repetidas desta "
        "linha foram ignoradas.",
    ]
    assert "aluno@dev.axioma.example" not in " ".join(body["warnings"])

    # A confirmação das alterações da prévia não esbarra mais na checagem de repetição.
    applied = await client.post(
        f"/api/v1/academic/courses/{course_id}/sheets/pull-apply",
        json={
            "changes": [
                {
                    "student_user_id": c["student_user_id"],
                    "assessment_id": c["assessment_id"],
                    "new_score": c["new_score"],
                }
                for c in body["changes"]
            ]
        },
    )
    assert applied.status_code == 200, applied.text


# ----------------------------------------------------------------------------
# AUZ-05: auditoria por aluno em notas, frequência, importação e exportação
# ----------------------------------------------------------------------------


async def test_grades_audit_records_student_assessment_old_and_new_score(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    aluno = await _dev_login(client, UserRole.ALUNO)
    aluno_id = str(aluno["id"])
    await _dev_login(client, UserRole.MEMBRO)
    course_id = await _calc_course_id(client)
    gradebook = (await client.get(f"/api/v1/academic/courses/{course_id}/gradebook")).json()
    lista1 = next(a for a in gradebook["assessments"] if a["title"] == "Lista 1")
    prova1 = next(a for a in gradebook["assessments"] if a["title"] == "Prova 1")

    resp = await client.put(
        f"/api/v1/academic/assessments/{lista1['id']}/grades",
        json={"grades": [{"student_user_id": aluno_id, "score": 9.0}]},
    )
    assert resp.status_code == 200, resp.text
    resp = await client.put(
        f"/api/v1/academic/assessments/{prova1['id']}/grades",
        json={"grades": [{"student_user_id": aluno_id, "score": 6.5}]},
    )
    assert resp.status_code == 200, resp.text

    rows = await _audit_rows(db_session, "academic.grades_upserted")
    assert len(rows) == 2
    assert rows[0].metadata_json["count"] == 1
    assert rows[0].metadata_json["changes"] == [
        {
            "student_user_id": aluno_id,
            "assessment_id": lista1["id"],
            "old_score": 8.5,
            "new_score": 9.0,
        }
    ]
    assert rows[1].metadata_json["changes"] == [
        {
            "student_user_id": aluno_id,
            "assessment_id": prova1["id"],
            "old_score": None,
            "new_score": 6.5,
        }
    ]


async def test_attendance_audit_records_student_old_and_new_status(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    aluno = await _dev_login(client, UserRole.ALUNO)
    aluno_id = str(aluno["id"])
    await _dev_login(client, UserRole.MEMBRO)
    course_id = await _calc_course_id(client)
    session = (
        await client.post(
            f"/api/v1/academic/courses/{course_id}/sessions",
            json={"session_date": "2027-05-08", "topic": "Aula de auditoria"},
        )
    ).json()
    url = f"/api/v1/academic/sessions/{session['id']}/attendance"

    assert (
        await client.put(url, json={"records": [{"student_user_id": aluno_id, "status": "falta"}]})
    ).status_code == 200
    assert (
        await client.put(
            url, json={"records": [{"student_user_id": aluno_id, "status": "justificada"}]}
        )
    ).status_code == 200

    rows = await _audit_rows(db_session, "academic.attendance_updated")
    assert [r.metadata_json["changes"] for r in rows] == [
        [
            {
                "student_user_id": aluno_id,
                "old_status": None,
                "old_method": None,
                "new_status": "falta",
            }
        ],
        [
            {
                "student_user_id": aluno_id,
                "old_status": "falta",
                "old_method": "manual",
                "new_status": "justificada",
            }
        ],
    ]


async def test_sheets_import_and_csv_export_leave_an_audit_trail(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    aluno = await _dev_login(client, UserRole.ALUNO)
    aluno_id = str(aluno["id"])
    await _dev_login(client, UserRole.MEMBRO)
    course_id = await _calc_course_id(client)
    gradebook = (await client.get(f"/api/v1/academic/courses/{course_id}/gradebook")).json()
    lista1 = next(a for a in gradebook["assessments"] if a["title"] == "Lista 1")

    export = await client.get(f"/api/v1/academic/courses/{course_id}/sheets/export.csv")
    assert export.status_code == 200
    export_rows = await _audit_rows(db_session, "sheets.csv_exported")
    assert len(export_rows) == 1
    assert export_rows[0].target == course_id
    assert export_rows[0].metadata_json == {"students": 1, "columns": 7}
    assert "@" not in json.dumps(export_rows[0].metadata_json)

    apply_resp = await client.post(
        f"/api/v1/academic/courses/{course_id}/sheets/pull-apply",
        json={
            "changes": [
                {"student_user_id": aluno_id, "assessment_id": lista1["id"], "new_score": 9.25}
            ]
        },
    )
    assert apply_resp.status_code == 200, apply_resp.text
    import_rows = await _audit_rows(db_session, "sheets.grades_imported")
    assert len(import_rows) == 1
    assert import_rows[0].channel == "sync"
    assert import_rows[0].metadata_json["applied_count"] == 1
    assert import_rows[0].metadata_json["changes"] == [
        {
            "student_user_id": aluno_id,
            "assessment_id": lista1["id"],
            "old_score": 8.5,
            "new_score": 9.25,
        }
    ]


# ----------------------------------------------------------------------------
# INJ-03: tetos de entrada, duplicatas e valores não finitos
# ----------------------------------------------------------------------------


async def test_duplicate_students_are_rejected_with_400_not_500(client: AsyncClient) -> None:
    aluno = await _dev_login(client, UserRole.ALUNO)
    aluno_id = str(aluno["id"])
    await _dev_login(client, UserRole.MEMBRO)
    course_id = await _calc_course_id(client)
    gradebook = (await client.get(f"/api/v1/academic/courses/{course_id}/gradebook")).json()
    lista1 = next(a for a in gradebook["assessments"] if a["title"] == "Lista 1")
    prova1 = next(a for a in gradebook["assessments"] if a["title"] == "Prova 1")

    dup_grades = await client.put(
        f"/api/v1/academic/assessments/{prova1['id']}/grades",
        json={
            "grades": [
                {"student_user_id": aluno_id, "score": 5.0},
                {"student_user_id": aluno_id, "score": 6.0},
            ]
        },
    )
    assert dup_grades.status_code == 400, dup_grades.text

    session = (
        await client.post(
            f"/api/v1/academic/courses/{course_id}/sessions",
            json={"session_date": "2027-05-15", "topic": "Aula com repetição"},
        )
    ).json()
    dup_attendance = await client.put(
        f"/api/v1/academic/sessions/{session['id']}/attendance",
        json={
            "records": [
                {"student_user_id": aluno_id, "status": "presente"},
                {"student_user_id": aluno_id, "status": "falta"},
            ]
        },
    )
    assert dup_attendance.status_code == 400, dup_attendance.text

    change = {"student_user_id": aluno_id, "assessment_id": lista1["id"], "new_score": 7.0}
    dup_import = await client.post(
        f"/api/v1/academic/courses/{course_id}/sheets/pull-apply",
        json={"changes": [change, {**change, "new_score": 8.0}]},
    )
    assert dup_import.status_code == 400, dup_import.text

    # Nada foi gravado pelas listas recusadas.
    after = (await client.get(f"/api/v1/academic/courses/{course_id}/gradebook")).json()
    assert after["students"][0]["grades"][lista1["id"]]["score"] == 8.5
    assert prova1["id"] not in after["students"][0]["grades"]


async def test_list_and_text_inputs_have_size_limits(client: AsyncClient) -> None:
    aluno = await _dev_login(client, UserRole.ALUNO)
    aluno_id = str(aluno["id"])
    await _dev_login(client, UserRole.MEMBRO)
    course_id = await _calc_course_id(client)
    gradebook = (await client.get(f"/api/v1/academic/courses/{course_id}/gradebook")).json()
    prova1 = next(a for a in gradebook["assessments"] if a["title"] == "Prova 1")
    grades_url = f"/api/v1/academic/assessments/{prova1['id']}/grades"

    too_many_students = [{"student_user_id": str(uuid4()), "score": 1.0} for _ in range(501)]
    assert (await client.put(grades_url, json={"grades": too_many_students})).status_code == 422

    too_many_questions = {f"Q{i}": 0.1 for i in range(41)}
    resp = await client.put(
        grades_url,
        json={
            "grades": [{"student_user_id": aluno_id, "question_scores_json": too_many_questions}]
        },
    )
    assert resp.status_code == 422, resp.text

    long_key = {"Q" * 33: 1.0}
    resp = await client.put(
        grades_url,
        json={"grades": [{"student_user_id": aluno_id, "question_scores_json": long_key}]},
    )
    assert resp.status_code == 422, resp.text

    # No limite, ainda passa: 40 questões de 0,25 somam 10.
    at_limit = {f"Q{i}": 0.25 for i in range(40)}
    resp = await client.put(
        grades_url,
        json={"grades": [{"student_user_id": aluno_id, "question_scores_json": at_limit}]},
    )
    assert resp.status_code == 200, resp.text

    too_many_records = [{"student_user_id": str(uuid4()), "status": "presente"} for _ in range(501)]
    session = (
        await client.post(
            f"/api/v1/academic/courses/{course_id}/sessions",
            json={"session_date": "2027-05-22", "topic": "Aula com lista longa"},
        )
    ).json()
    assert (
        await client.put(
            f"/api/v1/academic/sessions/{session['id']}/attendance",
            json={"records": too_many_records},
        )
    ).status_code == 422

    huge_csv = "email;Lista 1\n" + ("a@exemplo.org;1\n" * 70_000)  # cerca de 1,1 MB
    assert len(huge_csv) > 1_000_000
    assert (
        await client.post(
            f"/api/v1/academic/courses/{course_id}/sheets/pull-preview",
            json={"source": "csv", "csv_content": huge_csv},
        )
    ).status_code == 422

    too_many_changes = [
        {"student_user_id": str(uuid4()), "assessment_id": prova1["id"], "new_score": 1.0}
        for _ in range(2001)
    ]
    assert (
        await client.post(
            f"/api/v1/academic/courses/{course_id}/sheets/pull-apply",
            json={"changes": too_many_changes},
        )
    ).status_code == 422


async def test_non_finite_numbers_are_rejected(client: AsyncClient) -> None:
    aluno = await _dev_login(client, UserRole.ALUNO)
    aluno_id = str(aluno["id"])
    await _dev_login(client, UserRole.MEMBRO)
    course_id = await _calc_course_id(client)
    gradebook = (await client.get(f"/api/v1/academic/courses/{course_id}/gradebook")).json()
    lista1 = next(a for a in gradebook["assessments"] if a["title"] == "Lista 1")
    headers = {"content-type": "application/json"}

    for literal in ("NaN", "Infinity", "-Infinity"):
        body = f'{{"grades":[{{"student_user_id":"{aluno_id}","score":{literal}}}]}}'
        resp = await client.put(
            f"/api/v1/academic/assessments/{lista1['id']}/grades",
            content=body.encode(),
            headers=headers,
        )
        assert resp.status_code == 400, (literal, resp.text)

        body = (
            f'{{"grades":[{{"student_user_id":"{aluno_id}",'
            f'"question_scores_json":{{"Q1":{literal}}}}}]}}'
        )
        resp = await client.put(
            f"/api/v1/academic/assessments/{lista1['id']}/grades",
            content=body.encode(),
            headers=headers,
        )
        assert resp.status_code == 400, (literal, resp.text)

        body = (
            f'{{"changes":[{{"student_user_id":"{aluno_id}",'
            f'"assessment_id":"{lista1["id"]}","new_score":{literal}}}]}}'
        )
        resp = await client.post(
            f"/api/v1/academic/courses/{course_id}/sheets/pull-apply",
            content=body.encode(),
            headers=headers,
        )
        assert resp.status_code == 400, (literal, resp.text)

    after = (await client.get(f"/api/v1/academic/courses/{course_id}/gradebook")).json()
    score = after["students"][0]["grades"][lista1["id"]]["score"]
    assert math.isfinite(score) and score == 8.5


# ----------------------------------------------------------------------------
# INJ-04: nome de arquivo de download
# ----------------------------------------------------------------------------


def test_safe_filename_part_keeps_only_the_safe_alphabet() -> None:
    from app.services.sheets_sync import safe_filename_part

    assert safe_filename_part("calculo-probabilidade") == "calculo-probabilidade"
    assert safe_filename_part("2027.1") == "2027.1"
    assert safe_filename_part("a/b\\c") == "a-b-c"
    assert safe_filename_part('x"; filename=evil.exe') == "x-filename-evil.exe"
    assert safe_filename_part("linha1\r\nlinha2") == "linha1-linha2"
    assert safe_filename_part("../../etc/passwd") == "etc-passwd"
    assert safe_filename_part("Cálculo é bom") == "C-lculo-bom"
    assert safe_filename_part("") == "arquivo"
    assert safe_filename_part("...", fallback="turma") == "turma"
    assert safe_filename_part("///") == "arquivo"
    assert len(safe_filename_part("a" * 500)) == 64


async def test_csv_download_filename_cannot_carry_header_injection(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await _dev_login(client, UserRole.MEMBRO)
    course_id = await _calc_course_id(client)
    course = (
        await db_session.execute(select(Course).where(Course.id == UUID(course_id)))
    ).scalar_one()
    course.slug = 'evil"; filename=x\r\nSet-Cookie: a=b'
    await db_session.commit()

    resp = await client.get(f"/api/v1/academic/courses/{course_id}/sheets/export.csv")
    assert resp.status_code == 200
    disposition = resp.headers["content-disposition"]
    assert disposition == 'attachment; filename="axioma-evil-filename-x-Set-Cookie-a-b.csv"'
    assert "set-cookie" not in resp.headers


async def test_course_csv_export_quotes_every_field(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    aluno = await _dev_login(client, UserRole.ALUNO)
    nome = 'Maria;=HYPERLINK("https://atacante.example","ver")'
    user = (
        await db_session.execute(select(User).where(User.id == UUID(str(aluno["id"]))))
    ).scalar_one()
    user.full_name = nome
    await db_session.commit()

    await _dev_login(client, UserRole.MEMBRO)
    course_id = await _calc_course_id(client)
    resp = await client.get(f"/api/v1/academic/courses/{course_id}/sheets/export.csv")
    assert resp.status_code == 200, resp.text
    assert resp.headers["cache-control"] == "private, no-store"

    raw = resp.content.decode("utf-8")
    lines = [line for line in raw.splitlines() if line]
    assert len(lines) == 2
    for line in lines:
        assert line.startswith('"') and line.endswith('"'), line
    # O `;` do nome fica dentro de um campo entre aspas: o Excel em português não o parte.
    assert '"Maria;=HYPERLINK(""https://atacante.example"",""ver"")"' in raw
    rows = list(csv.reader(io.StringIO(raw)))
    assert all(len(row) == len(rows[0]) for row in rows)
    assert nome in {row[1] for row in rows[1:]}
