import logging
from datetime import timedelta
from urllib.parse import urlencode
from uuid import UUID

import httpx
from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy import select, update

from app.api.deps import (
    AppSettings,
    CurrentUser,
    DbSession,
    extract_bearer_or_cookie_token,
)
from app.core.config import Settings
from app.core.security import (
    create_access_token,
    create_oauth_exchange_ticket,
    create_oauth_state,
    decode_access_token,
    decode_oauth_exchange_ticket,
    ensure_utc,
    generate_reset_token,
    hash_password,
    hash_reset_token,
    verify_oauth_state,
    verify_password,
)
from app.models.base import utc_now
from app.models.user import AuthProvider, PasswordResetToken, User, UserRole
from app.schemas.auth import (
    AuthConfigResponse,
    AuthSessionResponse,
    DevLoginRequest,
    LoginRequest,
    MessageResponse,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    PasswordResetRequestResponse,
    RegisterRequest,
    SessionStatusResponse,
    UserPublic,
)
from app.services.audit import record_audit
from app.services.seed import DEV_SEED_ACCOUNTS, seed_dev_users

logger = logging.getLogger("axioma.auth")

router = APIRouter(prefix="/auth", tags=["autenticação"])

_GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
_GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
_GOOGLE_USERINFO_ENDPOINT = "https://openidconnect.googleapis.com/v1/userinfo"


def _set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        key=settings.cookie_name,
        value=token,
        httponly=True,
        path="/",
        max_age=settings.jwt_expire_minutes * 60,
        secure=settings.effective_cookie_secure,
        samesite=settings.effective_cookie_samesite,
    )


def _clear_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=settings.cookie_name,
        path="/",
        secure=settings.effective_cookie_secure,
        samesite=settings.effective_cookie_samesite,
    )


_ROLE_PRECEDENCE: dict[UserRole, int] = {
    UserRole.PUBLICO: 0,
    UserRole.ALUNO: 1,
    UserRole.MEMBRO: 2,
    UserRole.SUPERVISOR: 3,
    UserRole.ADM: 4,
}


def _is_institutional_email(email: str, settings: Settings) -> bool:
    domain = settings.institutional_email_domain.strip().lower()
    return bool(domain) and email.strip().lower().endswith(f"@{domain}")


def _resolve_oauth_role(email: str, settings: Settings) -> UserRole | None:
    normalized = email.lower()
    if normalized in settings.adm_email_set:
        return UserRole.ADM
    if normalized in settings.supervisor_email_set:
        return UserRole.SUPERVISOR
    if normalized in settings.membro_email_set:
        return UserRole.MEMBRO
    return None


@router.get("/config", response_model=AuthConfigResponse)
async def get_auth_config(settings: AppSettings) -> AuthConfigResponse:
    return AuthConfigResponse(
        google_oauth_enabled=settings.google_oauth_enabled,
        dev_auth_bypass=settings.dev_bypass_enabled,
        institutional_domain=settings.institutional_email_domain,
    )


@router.post(
    "/register",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    payload: RegisterRequest,
    response: Response,
    db: DbSession,
    settings: AppSettings,
) -> AuthSessionResponse:
    if _is_institutional_email(payload.email, settings):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"E-mails institucionais (@{settings.institutional_email_domain}) "
                "são exclusivos da equipe. Use o botão 'Entrar com Google institucional'."
            ),
        )

    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe uma conta cadastrada com este e-mail.",
        )

    user = User(
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role=UserRole.PUBLICO,
        auth_provider=AuthProvider.LOCAL,
        is_active=True,
    )
    db.add(user)
    await db.flush()

    await record_audit(
        db,
        actor_id=user.id,
        action="auth.register",
        target=str(user.id),
        metadata={"role": user.role.value},
    )
    await db.commit()
    await db.refresh(user)

    token = create_access_token(user.id, user.role, settings)
    _set_session_cookie(response, token, settings)
    return AuthSessionResponse(user=UserPublic.model_validate(user))


@router.post("/login", response_model=AuthSessionResponse)
async def login(
    payload: LoginRequest,
    response: Response,
    db: DbSession,
    settings: AppSettings,
) -> AuthSessionResponse:
    if _is_institutional_email(payload.email, settings):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Contas institucionais (@{settings.institutional_email_domain}) "
                "entram apenas pelo botão 'Entrar com Google institucional', sem senha local."
            ),
        )

    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()

    if user is None or user.password_hash is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha inválidos.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Conta desativada.",
        )

    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha inválidos.",
        )

    await record_audit(
        db,
        actor_id=user.id,
        action="auth.login",
        target=str(user.id),
        metadata={"provider": AuthProvider.LOCAL.value},
    )
    await db.commit()

    token = create_access_token(user.id, user.role, settings)
    _set_session_cookie(response, token, settings)
    return AuthSessionResponse(user=UserPublic.model_validate(user))


@router.post("/logout", response_model=MessageResponse)
async def logout(
    response: Response,
    settings: AppSettings,
) -> MessageResponse:
    _clear_session_cookie(response, settings)
    return MessageResponse(message="Sessão encerrada com sucesso.")


@router.get("/me", response_model=AuthSessionResponse)
async def me(current_user: CurrentUser) -> AuthSessionResponse:
    return AuthSessionResponse(user=UserPublic.model_validate(current_user))


@router.get("/session", response_model=SessionStatusResponse)
async def session_status(
    request: Request,
    db: DbSession,
    settings: AppSettings,
) -> SessionStatusResponse:
    token = extract_bearer_or_cookie_token(request, settings)
    if not token:
        return SessionStatusResponse(authenticated=False, user=None)

    payload = decode_access_token(token, settings)
    if not payload:
        return SessionStatusResponse(authenticated=False, user=None)

    try:
        user_id = UUID(str(payload["sub"]))
    except ValueError:
        return SessionStatusResponse(authenticated=False, user=None)

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        return SessionStatusResponse(authenticated=False, user=None)

    return SessionStatusResponse(
        authenticated=True,
        user=UserPublic.model_validate(user),
    )


@router.post("/password-reset/request", response_model=PasswordResetRequestResponse)
async def request_password_reset(
    payload: PasswordResetRequest,
    db: DbSession,
    settings: AppSettings,
) -> PasswordResetRequestResponse:
    if _is_institutional_email(payload.email, settings):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Contas institucionais (@{settings.institutional_email_domain}) "
                "são autenticadas pelo Google e não usam recuperação de senha local."
            ),
        )

    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()

    dev_token: str | None = None
    now = utc_now()

    if user is not None and user.is_active and user.auth_provider == AuthProvider.LOCAL:
        await db.execute(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=now)
        )
        raw_token, token_digest = generate_reset_token()
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=token_digest,
                expires_at=now + timedelta(minutes=30),
            )
        )
        await record_audit(
            db,
            actor_id=user.id,
            action="auth.password_reset_request",
            target=str(user.id),
        )
        await db.commit()

        if settings.dev_bypass_enabled:
            dev_token = raw_token
            logger.info("Token de recuperação (dev) gerado para usuário %s.", user.id)

    return PasswordResetRequestResponse(
        message="Se o e-mail estiver cadastrado, enviaremos instruções para redefinir a senha.",
        dev_reset_token=dev_token,
    )


@router.post("/password-reset/confirm", response_model=MessageResponse)
async def confirm_password_reset(
    payload: PasswordResetConfirmRequest,
    db: DbSession,
) -> MessageResponse:
    token_digest = hash_reset_token(payload.token)
    result = await db.execute(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == token_digest)
    )
    reset_entry = result.scalar_one_or_none()

    now = utc_now()
    if (
        reset_entry is None
        or reset_entry.used_at is not None
        or ensure_utc(reset_entry.expires_at) < now
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token de recuperação inválido ou expirado.",
        )

    user_result = await db.execute(select(User).where(User.id == reset_entry.user_id))
    user = user_result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Conta não disponível para redefinição de senha.",
        )

    user.password_hash = hash_password(payload.new_password)
    reset_entry.used_at = now
    await record_audit(
        db,
        actor_id=user.id,
        action="auth.password_reset_confirm",
        target=str(user.id),
    )
    await db.commit()

    return MessageResponse(message="Senha atualizada com sucesso.")


@router.post("/dev-login", response_model=AuthSessionResponse)
async def dev_login(
    payload: DevLoginRequest,
    response: Response,
    db: DbSession,
    settings: AppSettings,
) -> AuthSessionResponse:
    if not settings.dev_bypass_enabled:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Not found",
        )

    await seed_dev_users(db, settings)
    await db.flush()

    target_email = next(
        email for role, email, _ in DEV_SEED_ACCOUNTS if role == payload.role
    )
    result = await db.execute(select(User).where(User.email == target_email))
    user = result.scalar_one()

    await record_audit(
        db,
        actor_id=user.id,
        action="auth.dev_login",
        target=str(user.id),
        metadata={"role": user.role.value},
    )
    await db.commit()

    token = create_access_token(user.id, user.role, settings)
    _set_session_cookie(response, token, settings)
    return AuthSessionResponse(user=UserPublic.model_validate(user))


@router.get("/google/start")
async def google_oauth_start(request: Request, settings: AppSettings) -> RedirectResponse:
    if not settings.google_oauth_enabled or not settings.google_oauth_client_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth institucional não configurado neste ambiente.",
        )

    redirect_uri = settings.google_oauth_redirect_uri or str(
        request.url_for("google_oauth_callback")
    )
    state = create_oauth_state(settings)
    params = urlencode(
        {
            "client_id": settings.google_oauth_client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "prompt": "select_account",
            "hd": settings.institutional_email_domain,
        }
    )
    return RedirectResponse(url=f"{_GOOGLE_AUTH_ENDPOINT}?{params}")


@router.get("/google/callback", name="google_oauth_callback")
async def google_oauth_callback(
    request: Request,
    db: DbSession,
    settings: AppSettings,
    code: str | None = None,
    state: str | None = None,
) -> RedirectResponse:
    base_frontend = settings.frontend_url.rstrip("/")

    if not settings.google_oauth_enabled or not code or not state:
        return RedirectResponse(url=f"{base_frontend}/entrar?erro=oauth_indisponivel")

    if not verify_oauth_state(state, settings):
        return RedirectResponse(url=f"{base_frontend}/entrar?erro=oauth_estado_invalido")

    redirect_uri = settings.google_oauth_redirect_uri or str(
        request.url_for("google_oauth_callback")
    )

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            token_resp = await client.post(
                _GOOGLE_TOKEN_ENDPOINT,
                data={
                    "code": code,
                    "client_id": settings.google_oauth_client_id,
                    "client_secret": settings.google_oauth_client_secret,
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            token_resp.raise_for_status()
            access_token = token_resp.json().get("access_token")
            if not access_token:
                return RedirectResponse(url=f"{base_frontend}/entrar?erro=oauth_token_invalido")

            userinfo_resp = await client.get(
                _GOOGLE_USERINFO_ENDPOINT,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            userinfo_resp.raise_for_status()
            userinfo = userinfo_resp.json()
    except httpx.HTTPError:
        return RedirectResponse(url=f"{base_frontend}/entrar?erro=oauth_falha_comunicacao")

    email = str(userinfo.get("email", "")).strip().lower()
    email_verified = bool(userinfo.get("email_verified"))
    google_sub = str(userinfo.get("sub", "")).strip()
    full_name = str(userinfo.get("name") or email.split("@")[0]).strip()

    expected_suffix = f"@{settings.institutional_email_domain.lower()}"
    if not email_verified or not google_sub or not email.endswith(expected_suffix):
        return RedirectResponse(url=f"{base_frontend}/entrar?erro=dominio_nao_autorizado")

    configured_role = _resolve_oauth_role(email, settings)

    result = await db.execute(
        select(User).where((User.google_sub == google_sub) | (User.email == email))
    )
    user = result.scalar_one_or_none()

    if user is not None:
        if not user.is_active:
            return RedirectResponse(url=f"{base_frontend}/entrar?erro=conta_inativa")
        if user.role in {UserRole.PUBLICO, UserRole.ALUNO}:
            if configured_role is None:
                return RedirectResponse(url=f"{base_frontend}/entrar?erro=nao_autorizado")
            user.role = configured_role
        elif (
            configured_role is not None
            and _ROLE_PRECEDENCE[configured_role] > _ROLE_PRECEDENCE[user.role]
        ):
            user.role = configured_role
        user.google_sub = google_sub
        user.auth_provider = AuthProvider.GOOGLE
        user.password_hash = None
        if full_name:
            user.full_name = full_name
    else:
        if configured_role is None:
            return RedirectResponse(url=f"{base_frontend}/entrar?erro=nao_autorizado")
        user = User(
            email=email,
            full_name=full_name,
            password_hash=None,
            role=configured_role,
            auth_provider=AuthProvider.GOOGLE,
            google_sub=google_sub,
            is_active=True,
        )
        db.add(user)
        await db.flush()

    await record_audit(
        db,
        actor_id=user.id,
        action="auth.google_login",
        target=str(user.id),
        metadata={"role": user.role.value},
    )
    await db.commit()

    ticket = create_oauth_exchange_ticket(user.id, settings)
    exchange_query = urlencode({"ticket": ticket})
    return RedirectResponse(
        url=f"{base_frontend}/api/backend/api/v1/auth/google/exchange?{exchange_query}",
        status_code=status.HTTP_302_FOUND,
        headers={"Cache-Control": "no-store"},
    )


@router.get("/google/exchange")
async def google_oauth_exchange(
    db: DbSession,
    settings: AppSettings,
    ticket: str | None = None,
) -> RedirectResponse:
    base_frontend = settings.frontend_url.rstrip("/")
    user_id = decode_oauth_exchange_ticket(ticket, settings) if ticket else None
    if user_id is None:
        return RedirectResponse(
            url=f"{base_frontend}/entrar?erro=oauth_estado_invalido",
            status_code=status.HTTP_302_FOUND,
            headers={"Cache-Control": "no-store"},
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        return RedirectResponse(
            url=f"{base_frontend}/entrar?erro=conta_inativa",
            status_code=status.HTTP_302_FOUND,
            headers={"Cache-Control": "no-store"},
        )

    session_jwt = create_access_token(user.id, user.role, settings)
    redirect = RedirectResponse(
        url=f"{base_frontend}/painel",
        status_code=status.HTTP_302_FOUND,
        headers={"Cache-Control": "no-store"},
    )
    _set_session_cookie(redirect, session_jwt, settings)
    return redirect
