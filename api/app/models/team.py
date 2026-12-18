"""Perfis da equipe exibidos na página Equipe do site.

O formulário do Google entra como envio bruto (TeamProfileSubmission), que nunca é
editado. O que aparece no site é o perfil revisado (TeamProfile), que só os ADMs
editam e publicam. As fotos ficam no banco, já tratadas (JPEG sem metadados).
"""

import enum
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now

_JSON = JSON().with_variant(JSONB, "postgresql")


class TeamSection(enum.StrEnum):
    COORDENACAO = "coordenacao"
    PROFESSORES = "professores"
    ORGANIZACAO = "organizacao"
    FUNDADORES = "fundadores"
    EX_MEMBROS = "ex_membros"


class TeamProfileStatus(enum.StrEnum):
    PENDENTE = "pendente"
    PUBLICADO = "publicado"
    OCULTO = "oculto"


class TeamPhotoKind(enum.StrEnum):
    INSTITUCIONAL = "institucional"
    LIVRE = "livre"


def _string_enum(enum_cls: type[enum.StrEnum]) -> Enum:
    return Enum(
        enum_cls,
        values_callable=lambda cls: [member.value for member in cls],
        native_enum=False,
        length=24,
        create_constraint=True,
    )


class TeamProfile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "team_profiles"

    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    # E-mail de contato: só os ADMs veem. Nunca sai na rota pública.
    contact_email: Mapped[str | None] = mapped_column(
        String(255), unique=True, index=True, nullable=True
    )
    section: Mapped[TeamSection] = mapped_column(
        _string_enum(TeamSection), nullable=False, index=True
    )
    headline: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    roles: Mapped[list[str]] = mapped_column(_JSON, nullable=False, default=list)
    periods: Mapped[list[str]] = mapped_column(_JSON, nullable=False, default=list)
    axioma_bio: Mapped[str] = mapped_column(Text, nullable=False, default="")
    current_bio: Mapped[str] = mapped_column(Text, nullable=False, default="")
    portfolio_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[TeamProfileStatus] = mapped_column(
        _string_enum(TeamProfileStatus),
        nullable=False,
        default=TeamProfileStatus.PENDENTE,
        index=True,
    )
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    photos: Mapped[list["TeamProfilePhoto"]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
    )
    submissions: Mapped[list["TeamProfileSubmission"]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
    )

    def photo(self, kind: TeamPhotoKind) -> "TeamProfilePhoto | None":
        return next((item for item in self.photos if item.kind == kind), None)


class TeamProfilePhoto(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "team_profile_photos"
    __table_args__ = (
        UniqueConstraint("profile_id", "kind", name="uq_team_profile_photos_profile_kind"),
    )

    profile_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("team_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[TeamPhotoKind] = mapped_column(_string_enum(TeamPhotoKind), nullable=False)
    content_type: Mapped[str] = mapped_column(String(40), nullable=False, default="image/jpeg")
    data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    source_file_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    profile: Mapped[TeamProfile] = relationship(back_populates="photos")


class TeamProfileSubmission(UUIDPrimaryKeyMixin, Base):
    """Uma versão de uma resposta do formulário, como a pessoa enviou."""

    __tablename__ = "team_profile_submissions"
    __table_args__ = (
        UniqueConstraint(
            "response_id", "submitted_at", name="uq_team_profile_submissions_response_version"
        ),
    )

    profile_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("team_profiles.id", ondelete="CASCADE"), nullable=True, index=True
    )
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="google_forms")
    response_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    respondent_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    answers_json: Mapped[dict[str, Any]] = mapped_column(_JSON, nullable=False, default=dict)
    photo_institutional_file_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    photo_casual_file_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    applied_by_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    profile: Mapped[TeamProfile | None] = relationship(back_populates="submissions")
