"""De onde vêm os alunos: a versão pública (só faixas e totais) e a do ADM."""

import enum
from uuid import UUID

from app.schemas.common import StrictSchema


class OriginRegion(enum.StrEnum):
    CENTRO = "centro"
    ZONA_SUL = "zona-sul"
    ZONA_NORTE = "zona-norte"
    ZONA_SUDOESTE = "zona-sudoeste"
    ZONA_OESTE = "zona-oeste"
    BAIXADA = "baixada"
    LESTE = "leste"
    INTERIOR = "interior"


class OriginRange(enum.StrEnum):
    """Quantos alunos vêm de um lugar, em faixas."""

    ONE_OR_TWO = "1-2"
    THREE_TO_FIVE = "3-5"
    SIX_OR_MORE = "6+"


class OriginPlace(StrictSchema):
    # Bairro do Rio ou outro município, sempre com o nome da lista oficial.
    name: str
    region: OriginRegion
    # Quilômetros a partir do IMPA Tech: x para leste, y para o sul.
    x: float
    y: float
    students: OriginRange


class OriginRegionTotal(StrictSchema):
    region: OriginRegion
    # Nulo quando são um ou dois.
    students: int | None


class StudentOriginsResponse(StrictSchema):
    edition_code: str
    rio_neighborhoods: int
    other_municipalities: int
    # Média, em linha reta, até o IMPA Tech.
    average_km: int
    # Da região com mais alunos para a que tem menos.
    regions: list[OriginRegionTotal]
    places: list[OriginPlace]


class UnplacedStudent(StrictSchema):
    """Matriculado cujo lugar não foi reconhecido e precisa da correção de um ADM."""

    application_id: UUID
    name: str
    city: str | None
    neighborhood: str | None


class AdminStudentOriginsResponse(StrictSchema):
    edition_id: UUID
    edition_code: str
    classes_started: bool
    enrolled: int
    unplaced: list[UnplacedStudent]
    # O que o site mostra (ou vai mostrar) com os matriculados de agora.
    preview: StudentOriginsResponse | None
