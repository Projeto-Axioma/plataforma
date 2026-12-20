from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AppSettings, DbSession, require_roles
from app.core.config import Settings
from app.models.user import AuthProvider, User, UserRole
from app.schemas.admin import AdminUserItem, AdminUsersListResponse, AdminUserUpdateRequest
from app.services.audit import record_audit
from app.services.incident import invalidate_sessions, revoke_api_keys

router = APIRouter(prefix="/admin", tags=["administração"])

AdmUser = Annotated[User, Depends(require_roles(UserRole.ADM))]

# Perfis da equipe: dão acesso a dados de alunos e a ações administrativas. Só contas
# entradas pelo Google institucional podem tê-los; uma conta local (e-mail e senha) é de
# candidato e não passa pela verificação do domínio da instituição (AUT-08).
_GOOGLE_ONLY_ROLES = frozenset({UserRole.ADM, UserRole.SUPERVISOR, UserRole.MEMBRO})

# Do menor para o maior poder. Serve só para saber se uma mudança de perfil é rebaixamento.
_ROLE_RANK = {
    UserRole.PUBLICO: 0,
    UserRole.ALUNO: 1,
    UserRole.MEMBRO: 2,
    UserRole.SUPERVISOR: 3,
    UserRole.ADM: 4,
}

_ADMIN_ACTOR_LABEL = "painel_administrativo"


def _to_admin_user_item(user: User, settings: Settings) -> AdminUserItem:
    return AdminUserItem.model_validate(user).model_copy(
        update={"is_protected_owner": settings.is_owner_email(user.email)}
    )


def _removes_active_admin(user: User, payload: AdminUserUpdateRequest) -> bool:
    """A mudança tira esta conta do conjunto de ADMs ativos?"""
    if user.role != UserRole.ADM or not user.is_active:
        return False
    demoted = payload.role is not None and payload.role != UserRole.ADM
    return demoted or payload.is_active is False


def _locked_active_admin_ids_query() -> Select[tuple[UUID]]:
    return (
        select(User.id)
        .where(User.role == UserRole.ADM, User.is_active.is_(True))
        .order_by(User.id)
        .with_for_update()
    )


async def _ensure_not_last_active_admin(
    db: AsyncSession, user: User, payload: AdminUserUpdateRequest
) -> None:
    """Recusa a mudança que deixaria a plataforma sem nenhum ADM ativo.

    Os ADMs ativos são travados (`FOR UPDATE`, sempre na mesma ordem para não haver
    impasse entre duas requisições) antes da contagem. Sem a trava, dois ADMs que
    rebaixam um ao outro ao mesmo tempo veriam "ainda sobra o outro" e deixariam a
    plataforma sem administrador. A trava vale até o commit ou o rollback da requisição.
    """
    if not _removes_active_admin(user, payload):
        return
    active_admin_ids = (await db.execute(_locked_active_admin_ids_query())).scalars().all()
    # A conta pode ter mudado entre a leitura inicial e a trava.
    await db.refresh(user)
    if not _removes_active_admin(user, payload):
        return
    if not any(admin_id != user.id for admin_id in active_admin_ids):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Esta é a única conta ADM ativa. Promova outra conta a ADM antes de "
                "rebaixar ou desativar esta."
            ),
        )


@router.get("/users", response_model=AdminUsersListResponse)
async def list_users(
    db: DbSession,
    settings: AppSettings,
    _admin: AdmUser,
) -> AdminUsersListResponse:
    result = await db.execute(select(User).order_by(User.created_at.desc()))
    users = list(result.scalars().all())
    return AdminUsersListResponse(
        total=len(users),
        items=[_to_admin_user_item(item, settings) for item in users],
    )


@router.patch("/users/{user_id}", response_model=AdminUserItem)
async def update_user(
    user_id: UUID,
    payload: AdminUserUpdateRequest,
    db: DbSession,
    settings: AppSettings,
    admin: AdmUser,
) -> AdminUserItem:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuário não encontrado.",
        )

    if user.id == admin.id:
        if payload.is_active is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Não é permitido desativar a própria conta administrativa.",
            )
        if payload.role is not None and payload.role != UserRole.ADM:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Não é permitido remover o próprio perfil ADM.",
            )

    if settings.is_owner_email(user.email):
        if (payload.role is not None and payload.role != UserRole.ADM) or (
            payload.is_active is False
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    "Esta conta é proprietária protegida da plataforma e não pode ser "
                    "rebaixada nem desativada."
                ),
            )

    if (
        payload.role in _GOOGLE_ONLY_ROLES
        and payload.role != user.role
        and user.auth_provider != AuthProvider.GOOGLE
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Os perfis ADM, SUPERVISOR e MEMBRO só podem ser dados a contas que "
                "entraram com o Google institucional. Peça à pessoa para entrar uma vez "
                "com o Google."
            ),
        )

    await _ensure_not_last_active_admin(db, user, payload)

    changes: dict[str, object] = {}
    lost_access = False
    if payload.role is not None and payload.role != user.role:
        changes["role"] = {"from": user.role.value, "to": payload.role.value}
        lost_access = _ROLE_RANK[payload.role] < _ROLE_RANK[user.role]
        user.role = payload.role
    if payload.is_active is not None and payload.is_active != user.is_active:
        changes["is_active"] = {"from": user.is_active, "to": payload.is_active}
        lost_access = lost_access or payload.is_active is False
        user.is_active = payload.is_active

    if lost_access:
        # Quem perdeu poder (ou a conta) não pode seguir com o que já emitiu: as chaves
        # axm_ continuariam valendo, e o cookie de sessão também, até expirar (AUT-09).
        reason = "perfil rebaixado ou conta desativada pelo painel"
        changes["api_keys_revoked"] = await revoke_api_keys(
            db,
            user_id=user.id,
            reason=reason,
            actor_id=admin.id,
            actor_label=_ADMIN_ACTOR_LABEL,
        )
        await invalidate_sessions(
            db,
            user_id=user.id,
            reason=reason,
            actor_id=admin.id,
            actor_label=_ADMIN_ACTOR_LABEL,
        )
        changes["sessions_invalidated"] = True

    if changes:
        await record_audit(
            db,
            actor_id=admin.id,
            action="admin.user_update",
            target=str(user.id),
            metadata=changes,
        )
        await db.commit()
        await db.refresh(user)

    return _to_admin_user_item(user, settings)
