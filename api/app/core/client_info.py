"""Identificação da origem de uma requisição (IP e user-agent) para auditoria e limites."""

import ipaddress

from fastapi import Request

from app.core.config import Settings

UNKNOWN_IP = "desconhecido"
_MAX_USER_AGENT_LENGTH = 255


def _clean_ip(candidate: str | None) -> str | None:
    if not candidate:
        return None
    value = candidate.strip()
    if value.startswith("[") and "]" in value:
        value = value[1 : value.index("]")]
    elif value.count(":") == 1 and "." in value:
        # IPv4 com porta ("203.0.113.7:51234").
        value = value.split(":", 1)[0]
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        return None


def get_client_ip(request: Request, settings: Settings) -> str:
    """Devolve o IP do cliente, confiando em `X-Forwarded-For` só até `trusted_proxy_hops`.

    Com `trusted_proxy_hops = 0` (padrão) usa-se o endereço da conexão TCP, que atrás
    de um proxy é o IP do próprio proxy. Com `n > 0`, usa-se a n-ésima entrada do
    `X-Forwarded-For` contada da direita: é o endereço anotado pelo proxy confiável mais
    externo e, por isso, não pode ser forjado pelo cliente. Entradas mais à esquerda são
    controladas por quem faz a requisição e nunca são usadas.
    """
    peer = _clean_ip(request.client.host if request.client else None)
    hops = settings.trusted_proxy_hops
    if hops > 0:
        forwarded = request.headers.get("x-forwarded-for", "")
        parts = [item.strip() for item in forwarded.split(",") if item.strip()]
        if len(parts) >= hops:
            candidate = _clean_ip(parts[-hops])
            if candidate is not None:
                return candidate
    return peer or UNKNOWN_IP


def get_user_agent(request: Request) -> str:
    raw = request.headers.get("user-agent", "")
    cleaned = "".join(ch for ch in raw if ch.isprintable()).strip()
    return cleaned[:_MAX_USER_AGENT_LENGTH]


def network_prefix(ip: str) -> str:
    """Agrupa IPs por rede (/16 em IPv4, /32 em IPv6) como aproximação grosseira de região."""
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    prefix_length = 16 if address.version == 4 else 32
    return str(ipaddress.ip_network(f"{address}/{prefix_length}", strict=False))
