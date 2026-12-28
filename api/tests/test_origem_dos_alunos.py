"""Mapa de onde vêm os alunos: só depois do início das aulas, e sem dado que identifique alguém."""

import json
from datetime import date
from itertools import count

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog
from app.models.edition import Edition
from app.models.selection import (
    Application,
    ApplicationStatus,
    CourseModality,
    GradeLevel,
    SchoolType,
)
from app.models.user import AuthProvider, User, UserRole
from app.services.student_origins import find_place

PUBLIC = "/api/v1/student-origins"
ADMIN = "/api/v1/admin/student-origins"
RIO = "Rio de Janeiro"

_sequence = count(1)


async def _login(client: AsyncClient, role: UserRole) -> None:
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text


async def _edition(db: AsyncSession, code: str = "2027.1") -> Edition:
    return (await db.execute(select(Edition).where(Edition.code == code))).scalar_one()


async def _enroll(
    db: AsyncSession,
    *homes: tuple[str | None, str | None],
    edition: Edition | None = None,
    status: ApplicationStatus = ApplicationStatus.MATRICULADO,
) -> list[Application]:
    """Um aluno por endereço (município, bairro)."""
    edition = edition or await _edition(db)
    applications = []
    for city, neighborhood in homes:
        number = next(_sequence)
        user = User(
            email=f"origem{number}@estudante.example",
            full_name=f"Aluno Privado {number:03}",
            role=UserRole.ALUNO,
            auth_provider=AuthProvider.LOCAL,
            is_active=True,
        )
        db.add(user)
        await db.flush()
        applications.append(
            Application(
                edition_id=edition.id,
                user_id=user.id,
                modality=CourseModality.MINICURSO,
                school_name="Escola Exemplo",
                school_type=SchoolType.PUBLICA,
                grade_level=GradeLevel.EM_1,
                birth_date=date(2010, 5, 10),
                city=city,
                neighborhood=neighborhood,
                status=status,
            )
        )
    db.add_all(applications)
    await db.commit()
    return applications


async def _register_classes(client: AsyncClient, db: AsyncSession, status: str) -> None:
    """O que o botão do painel faz."""
    await _login(client, UserRole.ADM)
    edition = await _edition(db)
    resp = await client.patch(
        f"/api/v1/admin/selection/editions/{edition.id}", json={"status": status}
    )
    assert resp.status_code == 200, resp.text


@pytest.mark.parametrize(
    ("city", "neighborhood", "expected"),
    [
        (RIO, "Tijuca", "Tijuca"),
        ("rio de janeiro - RJ", "  SAO CRISTOVAO ", "São Cristóvão"),
        (RIO, "Vila Izabel", "Vila Isabel"),
        (RIO, "Campo Grande, Rio de Janeiro", "Campo Grande"),
        (RIO, "Recreio", "Recreio dos Bandeirantes"),
        (RIO, "Nova Holanda", "Maré"),
        (RIO, "Morro da Providência", "Gamboa"),
        (RIO, "Freguesia (Jacarepaguá)", "Freguesia (Jacarepaguá)"),
        ("Niterói", "Icaraí", "Niterói"),
        ("sao joao de meriti", None, "São João de Meriti"),
        ("Friburgo", "Centro", "Nova Friburgo"),
        # Dois bairros se chamam Freguesia: quem decide é a coordenação.
        (RIO, "Freguesia", None),
        (RIO, "perto do metrô", None),
        (RIO, None, None),
        (None, None, None),
        ("Juiz de Fora", "Centro", None),
        ("São Paulo", "Tijuca", None),
    ],
)
def test_reconhece_o_lugar_que_o_aluno_escreveu(
    city: str | None, neighborhood: str | None, expected: str | None
) -> None:
    place = find_place(city, neighborhood)
    assert (place.name if place else None) == expected


async def test_mapa_so_vai_ao_ar_depois_do_inicio_das_aulas(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _enroll(db_session, *[(RIO, "Tijuca")] * 6)
    assert (await client.get(PUBLIC)).json() is None

    await _register_classes(client, db_session, "em_andamento")
    client.cookies.clear()
    public = await client.get(PUBLIC)
    assert public.status_code == 200
    assert public.json() == {
        "edition_code": "2027.1",
        "rio_neighborhoods": 1,
        "other_municipalities": 0,
        "average_km": 5,
        "regions": [{"region": "zona-norte", "students": 6}],
        "places": [
            {"name": "Tijuca", "region": "zona-norte", "x": -3.5, "y": 3.9, "students": "6+"}
        ],
    }

    await _register_classes(client, db_session, "planejada")
    assert (await client.get(PUBLIC)).json() is None


async def test_poucos_alunos_nao_formam_mapa(client: AsyncClient, db_session: AsyncSession) -> None:
    await _register_classes(client, db_session, "em_andamento")
    await _enroll(db_session, *[(RIO, "Tijuca")] * 4, (RIO, "Freguesia"))
    # Quem ainda não se matriculou não conta.
    await _enroll(db_session, *[(RIO, "Méier")] * 9, status=ApplicationStatus.CONVOCADO)
    assert (await client.get(PUBLIC)).json() is None

    await _enroll(db_session, ("Niterói", "Icaraí"))
    origins = (await client.get(PUBLIC)).json()
    assert [place["name"] for place in origins["places"]] == ["Niterói", "Tijuca"]


async def test_versao_publica_usa_faixas_e_nao_repete_o_texto_do_aluno(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _register_classes(client, db_session, "em_andamento")
    await _enroll(
        db_session,
        *[(RIO, "Tijuca")] * 6,
        *[(RIO, "Méier")] * 3,
        *[("Niterói", "Rua dos Fulanos, 10")] * 2,
        ("Petrópolis", "Quarteirão Secreto"),
        (RIO, "casa da minha avó"),
    )
    origins = (await client.get(PUBLIC)).json()
    assert {place["name"]: place["students"] for place in origins["places"]} == {
        "Tijuca": "6+",
        "Méier": "3-5",
        "Niterói": "1-2",
        "Petrópolis": "1-2",
    }
    # Região com um ou dois alunos sai sem o número, e nada na resposta permite calculá-lo.
    assert origins["regions"] == [
        {"region": "zona-norte", "students": 9},
        {"region": "leste", "students": None},
        {"region": "interior", "students": None},
    ]
    assert set(origins) == {
        "edition_code",
        "rio_neighborhoods",
        "other_municipalities",
        "average_km",
        "regions",
        "places",
    }
    text = json.dumps(origins, ensure_ascii=False)
    for private in ("Fulanos", "Secreto", "avó", "Aluno Privado", "@", "Escola"):
        assert private not in text


async def test_conferencia_e_do_adm(client: AsyncClient) -> None:
    assert (await client.get(ADMIN)).status_code == 401
    for role in (UserRole.MEMBRO, UserRole.SUPERVISOR, UserRole.ALUNO):
        await _login(client, role)
        assert (await client.get(ADMIN)).status_code == 403


async def test_adm_ve_a_previa_e_corrige_o_lugar(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    # O banco de desenvolvimento já nasce com um aluno matriculado, sem endereço.
    await db_session.execute(delete(Application))
    await _enroll(db_session, *[(RIO, "Tijuca")] * 5)
    [unknown] = await _enroll(db_session, (RIO, "Freguesia"))
    await _login(client, UserRole.ADM)

    before = (await client.get(ADMIN)).json()
    assert before["classes_started"] is False
    assert before["enrolled"] == 6
    assert [item["application_id"] for item in before["unplaced"]] == [str(unknown.id)]
    assert before["unplaced"][0]["neighborhood"] == "Freguesia"
    assert [place["name"] for place in before["preview"]["places"]] == ["Tijuca"]

    resp = await client.patch(
        f"/api/v1/admin/selection/applications/{unknown.id}",
        json={"city": RIO, "neighborhood": "  Freguesia   (Jacarepaguá) "},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "matriculado"
    after = (await client.get(ADMIN)).json()
    assert after["unplaced"] == []

    # A auditoria registra que houve correção, sem dizer onde o aluno mora.
    log = (
        await db_session.scalars(
            select(AuditLog).where(AuditLog.action == "selection.application_updated")
        )
    ).one()
    assert log.metadata_json["origin_corrected"] is True
    assert "Freguesia" not in json.dumps(log.metadata_json, ensure_ascii=False)

    await _register_classes(client, db_session, "em_andamento")
    assert (await client.get(PUBLIC)).json() == after["preview"]
    assert (await client.get(ADMIN)).json()["classes_started"] is True


async def test_mapa_e_do_ciclo_mais_recente_com_aulas(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    past = Edition(code="2026.2", title="Ciclo 2026.2", status="encerrada")
    db_session.add(past)
    await db_session.commit()
    await _enroll(db_session, *[("Niterói", "Centro")] * 5, edition=past)
    await _enroll(db_session, *[(RIO, "Tijuca")] * 5)
    assert (await client.get(PUBLIC)).json()["edition_code"] == "2026.2"

    await _register_classes(client, db_session, "em_andamento")
    assert (await client.get(PUBLIC)).json()["edition_code"] == "2027.1"
