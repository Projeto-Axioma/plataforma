"""Presença marcada pelo celular do aluno."""

import enum
from datetime import datetime
from typing import Any

from pydantic import Field

from app.schemas.common import StrictSchema

# Bilhetes assinados pela API: o maior tem cerca de 400 caracteres.
_TICKET = Field(max_length=2000)


class ScanRequest(StrictSchema):
    code: str = Field(max_length=100)


class ScanResponse(StrictSchema):
    course_name: str
    topic: str
    ticket: str
    # Pedido de assinatura para o navegador (`navigator.credentials.get`).
    options: dict[str, Any]


class SignedRequest(StrictSchema):
    """O bilhete de um pedido e a resposta do celular a ele."""

    ticket: str = _TICKET
    credential: dict[str, Any]


class CheckinStatus(enum.StrEnum):
    PRESENTE = "presente"
    # A equipe ainda precisa confirmar o celular. A presença entra junto.
    AGUARDANDO = "aguardando"


class CheckinResult(StrictSchema):
    status: CheckinStatus
    student_name: str
    course_name: str
    # Com ele o celular acompanha a confirmação, mesmo sem login.
    receipt: str


class TicketRequest(StrictSchema):
    ticket: str = _TICKET


class PhonePublic(StrictSchema):
    label: str
    registered_at: datetime


class MyPhones(StrictSchema):
    confirmed: PhonePublic | None
    waiting: PhonePublic | None


class PhoneOptions(StrictSchema):
    ticket: str
    # Pedido de criação da chave para o navegador (`navigator.credentials.create`).
    options: dict[str, Any]
