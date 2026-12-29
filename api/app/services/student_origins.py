"""De onde vêm os alunos matriculados, em números que podem ir a público.

O município e o bairro são escritos pelo próprio aluno. Cada resposta vira um lugar conhecido
(`app/data/lugares.json`, gerado por `scripts/gerar-mapa.ts`) ou fica fora do mapa até um ADM
corrigi-la. A versão pública traz só o nome da lista oficial, nunca o texto digitado, e conta os
alunos de cada lugar em faixas. Também não informa o total geral: com ele, daria para descobrir
por subtração o número que uma região com um ou dois alunos deixa de mostrar.
"""

import difflib
import json
import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.edition import Edition
from app.models.selection import Application, ApplicationStatus
from app.models.user import User
from app.schemas.origins import (
    OriginPlace,
    OriginRange,
    OriginRegion,
    OriginRegionTotal,
    StudentOriginsResponse,
)

# Com menos alunos que isso no mapa, ele não é publicado (o mesmo piso do dashboard).
MIN_STUDENTS_ON_MAP = 5
# Total de uma região abaixo disso sai como "1 ou 2", sem o número.
_MIN_EXACT_COUNT = 3

# Situação da edição depois que um ADM registra o início das aulas.
STARTED_STATUSES = ("em_andamento", "encerrada")

_RIO = "rio de janeiro"
# Semelhança mínima para corrigir erro de digitação ("Vila Izabel", "Osvaldo Cruz").
_TYPO_CUTOFF = 0.88
# Outros nomes dos bairros do Rio e favelas conhecidas, cada uma no bairro em que fica.
_NICKNAMES = {
    "barra": "Barra da Tijuca",
    "borel": "Tijuca",
    "cantagalo": "Ipanema",
    "cdd": "Cidade de Deus",
    "cidade alta": "Cordovil",
    "complexo da mare": "Maré",
    "complexo da penha": "Penha",
    "freguesia da ilha": "Freguesia (Ilha do Governador)",
    "freguesia de jacarepagua": "Freguesia (Jacarepaguá)",
    "fundao": "Cidade Universitária",
    "ilha do fundao": "Cidade Universitária",
    "lins": "Lins de Vasconcelos",
    "morro da providencia": "Gamboa",
    "morro do alemao": "Complexo do Alemão",
    "muzema": "Itanhangá",
    "nova holanda": "Maré",
    "parque uniao": "Maré",
    "pavao pavaozinho": "Copacabana",
    "providencia": "Gamboa",
    "quintino": "Quintino Bocaiuva",
    "recreio": "Recreio dos Bandeirantes",
    "rio das pedras": "Jacarepaguá",
    "salgueiro": "Tijuca",
    "santa marta": "Botafogo",
    "sulacap": "Jardim Sulacap",
    "valqueire": "Vila Valqueire",
    "vila alianca": "Bangu",
    "vila cruzeiro": "Penha",
    "vila do joao": "Maré",
}
_MUNICIPALITY_NICKNAMES = {
    "buzios": "Armação dos Búzios",
    "campos": "Campos dos Goytacazes",
    "caxias": "Duque de Caxias",
    "friburgo": "Nova Friburgo",
    "parati": "Paraty",
}


@dataclass(frozen=True)
class Place:
    name: str
    region: OriginRegion
    # Quilômetros a partir do IMPA Tech: x para leste, y para o sul.
    x: float
    y: float
    in_rio: bool


@dataclass(frozen=True)
class EnrolledStudent:
    application_id: UUID
    name: str
    city: str | None
    neighborhood: str | None
    place: Place | None


def _key(text: str) -> str:
    """ "São Cristóvão" e "sao cristovao, RJ" viram a mesma chave."""
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return " ".join(re.findall(r"[a-z0-9]+", plain)).removesuffix(" rj")


def _load_places() -> tuple[dict[str, Place], dict[str, Place]]:
    source = Path(__file__).parents[1] / "data" / "lugares.json"
    data = json.loads(source.read_text(encoding="utf-8"))

    def places(group: str, *, in_rio: bool) -> dict[str, Place]:
        return {
            _key(item["nome"]): Place(
                item["nome"], OriginRegion(item["regiao"]), item["x"], item["y"], in_rio
            )
            for item in data[group]
        }

    return places("bairros_do_rio", in_rio=True), places("municipios", in_rio=False)


_NEIGHBORHOODS, _MUNICIPALITIES = _load_places()


def _closest(key: str, places: dict[str, Place]) -> Place | None:
    if key in places:
        return places[key]
    match = difflib.get_close_matches(key, places, n=1, cutoff=_TYPO_CUTOFF)
    return places[match[0]] if match else None


def find_place(city: str | None, neighborhood: str | None) -> Place | None:
    """Lugar do mapa para o que o aluno escreveu, ou `None` se não deu para reconhecer."""
    city_key = _key(city or "")
    if city_key != _RIO:
        return _closest(_key(_MUNICIPALITY_NICKNAMES.get(city_key, city_key)), _MUNICIPALITIES)
    key = _key(neighborhood or "").removesuffix(f" {_RIO}")
    return _closest(_key(_NICKNAMES.get(key, key)), _NEIGHBORHOODS)


async def enrolled_students(db: AsyncSession, edition_id: UUID) -> list[EnrolledStudent]:
    rows = await db.execute(
        select(Application.id, User.full_name, Application.city, Application.neighborhood)
        .join(User, Application.user_id == User.id)
        .where(
            Application.edition_id == edition_id,
            Application.status == ApplicationStatus.MATRICULADO,
        )
        .order_by(User.full_name, Application.id)
    )
    return [
        EnrolledStudent(app_id, name, city, neighborhood, find_place(city, neighborhood))
        for app_id, name, city, neighborhood in rows
    ]


def _range(count: int) -> OriginRange:
    if count < _MIN_EXACT_COUNT:
        return OriginRange.ONE_OR_TWO
    return OriginRange.THREE_TO_FIVE if count <= 5 else OriginRange.SIX_OR_MORE


def summarize(edition: Edition, students: list[EnrolledStudent]) -> StudentOriginsResponse | None:
    """O que o site publica. `None` se há alunos de menos no mapa."""
    located = [student.place for student in students if student.place is not None]
    if len(located) < MIN_STUDENTS_ON_MAP:
        return None
    by_place = Counter(located)
    by_region = Counter(place.region for place in located)
    return StudentOriginsResponse(
        edition_code=edition.code,
        rio_neighborhoods=sum(place.in_rio for place in by_place),
        other_municipalities=sum(not place.in_rio for place in by_place),
        average_km=round(sum(math.hypot(p.x, p.y) for p in located) / len(located)),
        regions=[
            OriginRegionTotal(region=region, students=count if count >= _MIN_EXACT_COUNT else None)
            for region, count in sorted(by_region.items(), key=lambda item: (-item[1], item[0]))
        ],
        places=[
            OriginPlace(
                name=place.name, region=place.region, x=place.x, y=place.y, students=_range(count)
            )
            for place, count in sorted(by_place.items(), key=lambda item: item[0].name)
        ],
    )


async def published_origins(db: AsyncSession) -> StudentOriginsResponse | None:
    """Origens do ciclo mais recente com aulas iniciadas, ou `None` se nenhum começou."""
    edition = await db.scalar(
        select(Edition)
        .where(Edition.status.in_(STARTED_STATUSES))
        .order_by(Edition.code.desc())
        .limit(1)
    )
    if edition is None:
        return None
    return summarize(edition, await enrolled_students(db, edition.id))
