"""Provisionamento automático de contas institucionais a partir de perfis da equipe."""

from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.team import TeamProfile, TeamSection
from app.models.user import AuthProvider, User, UserRole
from app.services.audit import record_audit

ProvisionOutcome = Literal[
    "created_active",
    "created_inactive",
    "already_exists",
    "skipped_non_institutional",
    "skipped_no_email",
]


async def ensure_account_for_team_profile(
    db: AsyncSession,
    profile: TeamProfile,
    settings: Settings,
    *,
    actor_id: UUID | None,
) -> ProvisionOutcome:
    """Cria conta institucional Google pendente para um perfil publicado, sem alterar existentes.

    - Perfis em `ex_membros` entram como `MEMBRO` com `is_active=False` (histórico).
    - Perfis em `coordenacao` entram como `SUPERVISOR` ativo.
    - Demais seções ativas entram como `MEMBRO` ativo.
    - Contas já existentes nunca são rebaixadas, promovidas nem desativadas.
    """
    raw_email = profile.contact_email
    if not raw_email or not raw_email.strip():
        return "skipped_no_email"

    email = raw_email.strip().lower()
    domain = settings.institutional_email_domain.strip().lower()
    if not domain or not email.endswith(f"@{domain}"):
        return "skipped_non_institutional"

    existing = (
        await db.execute(select(User.id).where(User.email == email))
    ).scalar_one_or_none()
    if existing is not None:
        return "already_exists"

    if settings.is_owner_email(email):
        role = UserRole.ADM
        is_active = True
    elif profile.section == TeamSection.EX_MEMBROS:
        role = UserRole.MEMBRO
        is_active = False
    elif profile.section == TeamSection.COORDENACAO:
        role = UserRole.SUPERVISOR
        is_active = True
    else:
        role = UserRole.MEMBRO
        is_active = True

    full_name = " ".join(profile.display_name.split())[:120] or email.split("@")[0]
    user = User(
        email=email,
        full_name=full_name,
        password_hash=None,
        role=role,
        auth_provider=AuthProvider.GOOGLE,
        google_sub=None,
        is_active=is_active,
    )
    db.add(user)
    await db.flush()
    await record_audit(
        db,
        actor_id=actor_id,
        action="equipe.conta_provisionada_pelo_perfil",
        target=str(user.id),
        metadata={
            "profile_id": str(profile.id),
            "role": role.value,
            "is_active": is_active,
            "section": profile.section.value,
        },
    )
    return "created_active" if is_active else "created_inactive"
