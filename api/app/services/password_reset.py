"""Senha esquecida: o pedido do candidato e o link que um ADM envia a ele.

A plataforma não envia e-mail. O pedido espera no painel até um ADM gerar o link e mandá-lo
para o e-mail da conta: quem recebe a mensagem prova que a conta é sua. O código do link é
mostrado uma única vez, ao ADM; o banco guarda só o hash.
"""

from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import generate_reset_token
from app.models.base import utc_now
from app.models.user import AuthProvider, PasswordResetToken, User, UserRole

REQUEST_TTL = timedelta(days=7)
LINK_TTL = timedelta(days=2)


def has_local_password(user: User) -> bool:
    """A conta entra com e-mail e senha? A equipe entra pelo Google e fica de fora."""
    return user.auth_provider == AuthProvider.LOCAL and user.role in (
        UserRole.PUBLICO,
        UserRole.ALUNO,
    )


def _waiting(now: datetime) -> tuple:
    return (
        PasswordResetToken.issued_at.is_(None),
        PasswordResetToken.used_at.is_(None),
        PasswordResetToken.expires_at > now,
    )


async def register_request(db: AsyncSession, user: User) -> bool:
    """Guarda o pedido para um ADM. `False` se já havia um esperando.

    Não mexe em link já enviado: um pedido feito por terceiros não pode cancelá-lo.
    """
    now = utc_now()
    waiting = await db.scalar(
        select(PasswordResetToken.id)
        .where(PasswordResetToken.user_id == user.id, *_waiting(now))
        .limit(1)
    )
    if waiting is not None:
        return False
    # O código só existe depois que o ADM gera o link. Até lá, o hash é de um valor descartado.
    _, unused_digest = generate_reset_token()
    db.add(
        PasswordResetToken(user_id=user.id, token_hash=unused_digest, expires_at=now + REQUEST_TTL)
    )
    return True


async def waiting_requests(db: AsyncSession) -> list[tuple[User, datetime]]:
    """Contas com pedido à espera, da mais antiga para a mais nova."""
    requested_at = func.min(PasswordResetToken.created_at)
    rows = await db.execute(
        select(User, requested_at)
        .join(PasswordResetToken, PasswordResetToken.user_id == User.id)
        .where(User.is_active.is_(True), *_waiting(utc_now()))
        .group_by(User.id)
        .order_by(requested_at)
    )
    return [(user, moment) for user, moment in rows if has_local_password(user)]


async def issue_code(db: AsyncSession, user: User) -> tuple[str, datetime]:
    """Código que troca a senha, e até quando vale. Cancela os pedidos e links anteriores."""
    now = utc_now()
    await db.execute(
        update(PasswordResetToken)
        .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
        .values(used_at=now)
    )
    code, digest = generate_reset_token()
    expires_at = now + LINK_TTL
    db.add(
        PasswordResetToken(user_id=user.id, token_hash=digest, issued_at=now, expires_at=expires_at)
    )
    return code, expires_at
