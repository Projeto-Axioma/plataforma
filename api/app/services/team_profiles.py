"""Regras dos perfis da equipe: slug, sugestão de seção, título e respostas."""

import re
import unicodedata
from typing import Any
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog
from app.models.team import (
    TeamPhotoKind,
    TeamProfile,
    TeamProfilePhoto,
    TeamSection,
)
from app.services.team_photos import ProcessedPhoto

SECTION_ORDER: dict[TeamSection, int] = {
    TeamSection.COORDENACAO: 0,
    TeamSection.PROFESSORES: 1,
    TeamSection.ORGANIZACAO: 2,
    TeamSection.FUNDADORES: 3,
    TeamSection.EX_MEMBROS: 4,
}

# Opções do formulário -> rótulo neutro mostrado no site.
ROLE_LABELS: dict[str, str] = {
    "professor(a) de minicurso": "Minicursos",
    "professor(a) de curso extensivo": "Curso longo",
    # Nome antigo, ainda gravado em perfis importados antes da troca de termo.
    "curso extensivo": "Curso longo",
    "monitor(a)": "Monitoria",
    "organizacao ou coordenacao discente": "Organização",
    "fundador(a)": "Fundação do projeto",
}
TEACHING_LABELS = {"Minicursos", "Curso longo"}
FOUNDER_LABEL = "Fundação do projeto"

MAX_NAME = 120
MAX_HEADLINE = 160
MAX_BIO = 600
MAX_ROLE = 80
MAX_URL = 500

_PERIOD_RE = re.compile(r"(\d{4})\.([12])")


def fold(text: str) -> str:
    """Minúsculas, sem acentos e com espaços simples, para comparar textos."""
    normalized = unicodedata.normalize("NFKD", text)
    without_marks = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return " ".join(without_marks.casefold().split())


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", fold(text)).strip("-")
    return slug[:100].strip("-") or "perfil"


async def unique_slug(
    db: AsyncSession, base_text: str, *, exclude_id: UUID | None = None
) -> str:
    base = slugify(base_text)
    candidate = base
    suffix = 2
    while True:
        query = select(TeamProfile.id).where(TeamProfile.slug == candidate)
        if exclude_id is not None:
            query = query.where(TeamProfile.id != exclude_id)
        if (await db.execute(query)).first() is None:
            return candidate
        candidate = f"{base}-{suffix}"
        suffix += 1


async def scrub_profile_audit(db: AsyncSession, profile_id: UUID) -> None:
    """Esvazia o `metadata_json` dos registros `equipe.*` de um perfil que será excluído.

    A linha da auditoria fica (quem fez, o quê, quando), mas sem slug, seção, campos
    nem textos antigos e novos que registros anteriores a esta regra ainda guardam.
    """
    await db.execute(
        update(AuditLog)
        .where(
            AuditLog.target == str(profile_id),
            AuditLog.action.startswith("equipe."),
        )
        .values(metadata_json={})
        .execution_options(synchronize_session=False)
    )


def clean_text(value: str | None, limit: int) -> str:
    return " ".join((value or "").split())[:limit]


def clean_multiline(value: str | None, limit: int) -> str:
    lines = [" ".join(line.split()) for line in (value or "").strip().splitlines()]
    return "\n".join(line for line in lines if line)[:limit]


def normalize_periods(values: list[str]) -> list[str]:
    found: set[str] = set()
    for value in values:
        for year, semester in _PERIOD_RE.findall(value):
            found.add(f"{year}.{semester}")
    return sorted(found)


def normalize_roles(values: list[str]) -> list[str]:
    roles: list[str] = []
    for value in values:
        text = clean_text(value, MAX_ROLE)
        if not text:
            continue
        label = ROLE_LABELS.get(fold(text), text)
        if label not in roles:
            roles.append(label)
    return roles


def normalize_url(value: str | None) -> str | None:
    text = (value or "").strip()
    if not text:
        return None
    if len(text) > MAX_URL or any(ch.isspace() for ch in text):
        return None
    if not re.match(r"^https?://[^/\s]+\.[^/\s]+", text, flags=re.IGNORECASE):
        return None
    return text


def public_headline(headline: str) -> str:
    """Troca o nome antigo ("Curso extensivo") pelo atual nos títulos já gravados."""
    return re.sub(r"\b[Cc]urso extensivo\b", "Curso longo", headline or "")


def suggest_section(still_in_team: bool, roles: list[str]) -> TeamSection:
    roles = normalize_roles(roles)
    if not still_in_team:
        return TeamSection.EX_MEMBROS
    if any(role in TEACHING_LABELS for role in roles):
        return TeamSection.PROFESSORES
    if roles == [FOUNDER_LABEL]:
        return TeamSection.FUNDADORES
    return TeamSection.ORGANIZACAO


def build_headline(roles: list[str], periods: list[str]) -> str:
    visible_roles = [role for role in roles if role != FOUNDER_LABEL] or roles
    role_part = " e ".join(visible_roles[:2]) if visible_roles else "Equipe do Axioma"
    if not periods:
        return role_part[:MAX_HEADLINE]
    period_part = periods[0] if len(periods) == 1 else f"{periods[0]} a {periods[-1]}"
    return f"{role_part} · {period_part}"[:MAX_HEADLINE]


def apply_answers(profile: TeamProfile, answers: dict[str, Any]) -> list[str]:
    """Copia as respostas de um envio para o perfil e devolve os campos alterados.

    Seção, título, ordem e status continuam sendo decisão dos ADMs.
    """
    updates = {
        "display_name": answers.get("nome") or profile.display_name,
        "roles": list(answers.get("funcoes") or []),
        "periods": list(answers.get("periodos") or []),
        "axioma_bio": answers.get("bio_axioma") or "",
        "current_bio": answers.get("bio_atual") or "",
        "portfolio_url": answers.get("portfolio"),
    }
    changed: list[str] = []
    for field, value in updates.items():
        if getattr(profile, field) != value:
            setattr(profile, field, value)
            changed.append(field)
    return changed


def set_photo(
    profile: TeamProfile,
    kind: TeamPhotoKind,
    processed: ProcessedPhoto,
    *,
    source_file_id: str | None = None,
) -> None:
    current = profile.photo(kind)
    if current is None:
        profile.photos.append(
            TeamProfilePhoto(
                kind=kind,
                content_type="image/jpeg",
                data=processed.data,
                width=processed.width,
                height=processed.height,
                size_bytes=processed.size_bytes,
                sha256=processed.sha256,
                source_file_id=source_file_id,
            )
        )
        return
    current.data = processed.data
    current.width = processed.width
    current.height = processed.height
    current.size_bytes = processed.size_bytes
    current.sha256 = processed.sha256
    current.source_file_id = source_file_id
