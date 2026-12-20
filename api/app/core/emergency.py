"""Modo de emergência da API (somente leitura ou manutenção) e cabeçalhos de segurança.

O modo vem de duas fontes, e vale o mais restritivo:

- a variável de ambiente `MAINTENANCE_MODE` (para quando o banco estiver fora do ar ou
  comprometido);
- a linha de `security_state` no banco, alterada por `scripts/kill_switch.py`, que
  passa a valer em até `SECURITY_STATE_CACHE_SECONDS` sem novo deploy.
"""

import logging
import time
from collections.abc import AsyncGenerator, Callable
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.session import get_db
from app.services.incident import MAINTENANCE_MODES, get_security_state

logger = logging.getLogger("axioma.security")

_MODE_RANK = {mode: index for index, mode in enumerate(MAINTENANCE_MODES)}
_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
_ALWAYS_ALLOWED_PATHS = frozenset({"/health", "/api/v1/health"})

# Escritas que continuam liberadas em somente leitura: entrar, sair e conter o dano.
_READ_ONLY_WRITE_EXACT = frozenset(
    {
        "/api/v1/auth/login",
        "/api/v1/auth/logout",
        "/api/v1/auth/logout-all",
        "/api/v1/api-keys/revoke-all",
        "/api/v1/api-keys/report-leak",
    }
)

_RETRY_AFTER_SECONDS = "300"

_DOCS_PATHS = frozenset({"/docs", "/redoc", "/docs/oauth2-redirect"})
_API_CONTENT_SECURITY_POLICY = (
    "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
)


def is_write_allowed_in_read_only(path: str) -> bool:
    normalized = path.rstrip("/") or "/"
    if normalized in _READ_ONLY_WRITE_EXACT:
        return True
    if normalized.startswith("/api/v1/api-keys/") and normalized.endswith("/revoke"):
        return normalized.count("/") == 5
    return False


def strictest_mode(*modes: str) -> str:
    return max(modes, key=lambda mode: _MODE_RANK.get(mode, 0))


async def _read_database_mode(app: FastAPI) -> str:
    provider: Callable[[], AsyncGenerator[AsyncSession]] = app.dependency_overrides.get(
        get_db, get_db
    )
    generator = provider()
    try:
        session = await anext(generator)
        state = await get_security_state(session)
        return state.maintenance_mode if state is not None else "off"
    finally:
        await generator.aclose()


async def current_maintenance_mode(app: FastAPI, settings: Settings) -> str:
    """Modo vigente, com cache curto para não consultar o banco a cada requisição."""
    cache: dict[str, Any] = getattr(app.state, "security_state_cache", None) or {}
    now = time.monotonic()
    ttl = settings.security_state_cache_seconds
    database_mode = cache.get("mode", "off")
    if not cache or ttl <= 0 or now - cache.get("read_at", 0.0) >= ttl:
        try:
            database_mode = await _read_database_mode(app)
        except SQLAlchemyError:
            # Sem banco, vale o último modo conhecido; a variável de ambiente continua
            # disponível para forçar manutenção.
            logger.warning("Não foi possível ler o modo de emergência no banco.")
        app.state.security_state_cache = {"mode": database_mode, "read_at": now}
    if database_mode not in _MODE_RANK:
        database_mode = "off"
    return strictest_mode(settings.maintenance_mode, database_mode)


def _unavailable(detail: str, mode: str) -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={"detail": detail, "maintenance_mode": mode},
        headers={"Retry-After": _RETRY_AFTER_SECONDS, "Cache-Control": "no-store"},
    )


async def enforce_maintenance_mode(
    request: Request,
    settings: Settings,
) -> JSONResponse | None:
    """Devolve a resposta 503 quando o modo de emergência barra a requisição."""
    path = request.url.path.rstrip("/") or "/"
    if path in _ALWAYS_ALLOWED_PATHS:
        return None
    mode = await current_maintenance_mode(request.app, settings)
    if mode == "off":
        return None
    method = request.method.upper()
    if mode == "maintenance":
        if method == "OPTIONS":
            return None
        return _unavailable(
            "Plataforma em manutenção de emergência. Tente novamente mais tarde.", mode
        )
    if method in _SAFE_METHODS or is_write_allowed_in_read_only(path):
        return None
    return _unavailable(
        "Plataforma temporariamente em modo somente leitura. Alterações estão suspensas.",
        mode,
    )


def apply_security_headers(request: Request, response: Any, settings: Settings) -> None:
    """Cabeçalhos que não alteram o comportamento de clientes legítimos."""
    headers = response.headers
    headers.setdefault("X-Content-Type-Options", "nosniff")
    headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    # A API só devolve JSON, anexos e imagens. Como o proxy /api/backend a publica na
    # origem do site, esta política impede que qualquer resposta dela (um HTML de erro,
    # um arquivo enviado por terceiros) execute script ou seja emoldurada ali. As
    # páginas de documentação (só em development) ficam de fora, pois carregam scripts.
    if request.url.path not in _DOCS_PATHS:
        headers.setdefault("Content-Security-Policy", _API_CONTENT_SECURITY_POLICY)
    if settings.app_env != "development":
        headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    # Respostas a requisições autenticadas não devem ficar em cache de navegador,
    # proxy ou CDN. Rotas que definem o próprio Cache-Control são respeitadas.
    authenticated = (
        settings.cookie_name in request.cookies
        or "authorization" in request.headers
        or "x-api-key" in request.headers
    )
    if authenticated and request.url.path.startswith("/api/"):
        headers.setdefault("Cache-Control", "no-store")
