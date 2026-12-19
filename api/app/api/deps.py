from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.security import (
    API_KEY_PREFIX,
    decode_access_token,
    ensure_utc,
    hash_api_key,
)
from app.db.session import get_db
from app.models.api_key import ApiKey, ApiKeyScope
from app.models.base import utc_now
from app.models.user import User, UserRole
from app.services.audit import set_audit_channel

DbSession = Annotated[AsyncSession, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]

_ALLOWED_API_KEY_GET_EXACT = frozenset(
    {
        "/api/v1/auth/me",
        "/api/v1/editions",
        "/api/v1/analytics/dashboard",
        "/api/v1/tasks",
        "/api/v1/extension-hours",
        "/api/v1/extension-hours/summary",
    }
)
_ALLOWED_API_KEY_POST_EXACT = frozenset(
    {
        "/api/v1/tasks",
        "/api/v1/extension-hours",
    }
)


def _is_api_key_route_allowed(method: str, path: str) -> bool:
    normalized = path.rstrip("/") or "/"
    upper_method = method.upper()
    if upper_method in ("GET", "HEAD"):
        if normalized in _ALLOWED_API_KEY_GET_EXACT:
            return True
        if normalized == "/api/v1/mcp" or normalized.startswith("/api/v1/mcp/"):
            return True
        return False
    if upper_method == "POST":
        return normalized in _ALLOWED_API_KEY_POST_EXACT
    if upper_method == "PATCH" and normalized.startswith("/api/v1/tasks/"):
        remainder = normalized.removeprefix("/api/v1/tasks/")
        return bool(remainder) and "/" not in remainder
    return False


def extract_api_key(request: Request) -> str | None:
    x_api_key = request.headers.get("X-API-Key")
    if x_api_key is not None:
        cleaned = x_api_key.strip()
        return cleaned or None
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        if token.startswith(API_KEY_PREFIX):
            return token
    return None


def extract_bearer_or_cookie_token(request: Request, settings: Settings) -> str | None:
    cookie_token = request.cookies.get(settings.cookie_name)
    if cookie_token:
        return cookie_token
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip() or None
    return None


async def _authenticate_api_key(
    request: Request,
    db: AsyncSession,
    raw_api_key: str,
) -> User:
    key_hash = hash_api_key(raw_api_key)
    api_key = (
        await db.execute(select(ApiKey).where(ApiKey.key_hash == key_hash))
    ).scalar_one_or_none()
    if api_key is None or api_key.is_revoked:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Chave de API inválida ou revogada.",
        )

    now = utc_now()
    if api_key.expires_at is not None and ensure_utc(api_key.expires_at) <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Chave de API expirada.",
        )

    user = (
        await db.execute(select(User).where(User.id == api_key.user_id))
    ).scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário da chave não encontrado.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Conta desativada.",
        )
    if user.role not in (UserRole.ADM, UserRole.SUPERVISOR, UserRole.MEMBRO):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chaves de API são restritas à equipe, coordenação e supervisão.",
        )

    if not _is_api_key_route_allowed(request.method, request.url.path):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Esta rota não é permitida via chave de API/MCP por política de "
                "segurança e privacidade (zero PII em massa)."
            ),
        )

    if request.method.upper() not in ("GET", "HEAD") and (
        api_key.scope == ApiKeyScope.READ_ONLY or user.role == UserRole.SUPERVISOR
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Esta chave de API permite apenas consultas (escopo somente leitura).",
        )

    set_audit_channel("mcp")
    request.state.auth_channel = "mcp"
    request.state.api_key_id = api_key.id

    if (
        api_key.last_used_at is None
        or (now - ensure_utc(api_key.last_used_at)).total_seconds() >= 60
    ):
        api_key.last_used_at = now
        await db.commit()

    return user


async def get_current_user(
    request: Request,
    db: DbSession,
    settings: AppSettings,
) -> User:
    raw_api_key = extract_api_key(request)
    if raw_api_key is not None:
        return await _authenticate_api_key(request, db, raw_api_key)

    token = extract_bearer_or_cookie_token(request, settings)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticação necessária.",
        )

    payload = decode_access_token(token, settings)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessão inválida ou expirada.",
        )

    try:
        user_id = UUID(str(payload["sub"]))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identificador de sessão inválido.",
        ) from exc

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário não encontrado.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Conta desativada.",
        )

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*allowed_roles: UserRole):
    """Dependência RBAC reutilizável para restringir rotas por perfil."""

    async def _role_guard(current_user: CurrentUser) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Você não tem permissão para executar esta operação.",
            )
        return current_user

    return _role_guard
