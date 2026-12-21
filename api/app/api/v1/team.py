"""Perfis da página Equipe.

Rota pública: só perfis publicados, sem e-mail. Rotas de ADM: revisão, publicação,
importação do formulário e fotos. Toda mudança vai para audit_logs; o servidor
axioma-mcp, quando existir, deve chamar estas mesmas rotas.
"""

import asyncio
from collections.abc import AsyncGenerator
from dataclasses import asdict
from typing import Annotated
from uuid import UUID

import httpx
from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import AppSettings, DbSession, require_roles
from app.models.base import utc_now
from app.models.team import (
    TeamPhotoKind,
    TeamProfile,
    TeamProfilePhoto,
    TeamProfileStatus,
    TeamProfileSubmission,
    TeamSection,
)
from app.models.user import User, UserRole
from app.schemas.team import (
    TeamAccountsSyncResult,
    TeamApplyResult,
    TeamImportResult,
    TeamPhotoAdmin,
    TeamProfileAdmin,
    TeamProfileAdminDetail,
    TeamProfileCreateRequest,
    TeamProfilePublic,
    TeamProfilesListResponse,
    TeamProfileUpdateRequest,
    TeamSubmissionAdmin,
)
from app.services.audit import record_audit
from app.services.team_accounts import ensure_account_for_team_profile
from app.services.team_form_import import (
    GoogleFormsSource,
    TeamFormError,
    TeamFormNotConfigured,
    TeamFormSource,
    as_utc,
    download_submission_photos,
    import_form_responses,
)
from app.services.team_photos import MAX_INPUT_BYTES, PhotoError, process_photo
from app.services.team_profiles import (
    SECTION_ORDER,
    apply_answers,
    build_headline,
    clean_multiline,
    clean_text,
    fold,
    normalize_roles,
    public_headline,
    scrub_profile_audit,
    set_photo,
    unique_slug,
)

public_router = APIRouter(prefix="/equipe", tags=["equipe"])
admin_router = APIRouter(prefix="/admin/equipe", tags=["administração"])

AdmUser = Annotated[User, Depends(require_roles(UserRole.ADM))]

# A versão vai no caminho: foto nova, URL nova, sem variações por query string.
PUBLIC_PHOTO_PATH = "/api/v1/equipe/fotos/{photo_id}/{version}"
ADMIN_PHOTO_PATH = "/api/v1/admin/equipe/fotos/{photo_id}?v={version}"
# Foto pública: um dia de cache e revalidação por ETag. Depois de ocultar ou excluir um
# perfil, quem já baixou a foto pode continuar vendo-a por até 24 horas, não mais um ano.
PUBLIC_PHOTO_CACHE_CONTROL = "public, max-age=86400"
ADMIN_PHOTO_CACHE_CONTROL = "private, no-store"


async def get_team_form_source(settings: AppSettings) -> AsyncGenerator[TeamFormSource]:
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            source = GoogleFormsSource.from_settings(settings, client=client)
        except TeamFormNotConfigured as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
            ) from exc
        yield source


async def get_optional_team_form_source(
    settings: AppSettings,
) -> AsyncGenerator[TeamFormSource | None]:
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            source = GoogleFormsSource.from_settings(settings, client=client)
        except TeamFormNotConfigured:
            yield None
            return
        yield source


FormSource = Annotated[TeamFormSource, Depends(get_team_form_source)]
OptionalFormSource = Annotated[TeamFormSource | None, Depends(get_optional_team_form_source)]


def _photo_path(template: str, photo: TeamProfilePhoto | None) -> str | None:
    if photo is None:
        return None
    return template.format(photo_id=photo.id, version=photo.sha256[:12])


def _public_profile(profile: TeamProfile) -> TeamProfilePublic:
    institutional = profile.photo(TeamPhotoKind.INSTITUCIONAL)
    casual = profile.photo(TeamPhotoKind.LIVRE)
    return TeamProfilePublic(
        slug=profile.slug,
        display_name=profile.display_name,
        section=profile.section,
        headline=public_headline(profile.headline),
        roles=normalize_roles(list(profile.roles or [])),
        periods=list(profile.periods or []),
        axioma_bio=profile.axioma_bio,
        current_bio=profile.current_bio,
        portfolio_url=profile.portfolio_url,
        # Com uma foto só (de qualquer tipo), ela vale para as duas posições do site.
        photo_institutional_path=_photo_path(PUBLIC_PHOTO_PATH, institutional or casual),
        photo_casual_path=_photo_path(PUBLIC_PHOTO_PATH, casual or institutional),
        updated_at=profile.updated_at,
    )


def _admin_profile(profile: TeamProfile, pending: int) -> TeamProfileAdmin:
    return TeamProfileAdmin(
        id=profile.id,
        slug=profile.slug,
        display_name=profile.display_name,
        contact_email=profile.contact_email,
        section=profile.section,
        headline=public_headline(profile.headline),
        roles=normalize_roles(list(profile.roles or [])),
        periods=list(profile.periods or []),
        axioma_bio=profile.axioma_bio,
        current_bio=profile.current_bio,
        portfolio_url=profile.portfolio_url,
        status=profile.status,
        display_order=profile.display_order,
        consent_at=profile.consent_at,
        published_at=profile.published_at,
        reviewed_at=profile.reviewed_at,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
        photos=[
            TeamPhotoAdmin(
                id=photo.id,
                kind=photo.kind,
                width=photo.width,
                height=photo.height,
                size_bytes=photo.size_bytes,
                sha256=photo.sha256,
                created_at=photo.created_at,
                admin_path=_photo_path(ADMIN_PHOTO_PATH, photo) or "",
            )
            for photo in sorted(profile.photos, key=lambda item: item.kind.value)
        ],
        pending_submissions=pending,
    )


def _admin_detail(profile: TeamProfile) -> TeamProfileAdminDetail:
    submissions = sorted(profile.submissions, key=lambda item: item.submitted_at, reverse=True)
    pending = sum(1 for item in submissions if item.applied_at is None)
    base = _admin_profile(profile, pending)
    return TeamProfileAdminDetail(
        **base.model_dump(),
        submissions=[
            TeamSubmissionAdmin(
                id=item.id,
                response_id=item.response_id,
                submitted_at=item.submitted_at,
                respondent_email=item.respondent_email,
                answers=dict(item.answers_json or {}),
                has_photo_institutional=bool(item.photo_institutional_file_id),
                has_photo_casual=bool(item.photo_casual_file_id),
                applied_at=item.applied_at,
            )
            for item in submissions
        ],
    )


def _etag_matches(header: str | None, etag: str) -> bool:
    """If-None-Match da RFC 9110: lista separada por vírgulas, "*" e ETag fraco (W/)."""
    if not header:
        return False
    for candidate in header.split(","):
        candidate = candidate.strip()
        if candidate == "*":
            return True
        if candidate.startswith("W/"):
            candidate = candidate[2:]
        if candidate == etag:
            return True
    return False


def _photo_response(photo: TeamProfilePhoto, request: Request, cache_control: str) -> Response:
    etag = f'"{photo.sha256}"'
    headers = {
        "ETag": etag,
        "Cache-Control": cache_control,
        "X-Content-Type-Options": "nosniff",
    }
    if _etag_matches(request.headers.get("if-none-match"), etag):
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)
    return Response(content=photo.data, media_type=photo.content_type, headers=headers)


async def _load_profile(db: AsyncSession, profile_id: UUID) -> TeamProfile:
    result = await db.execute(
        select(TeamProfile)
        .options(
            selectinload(TeamProfile.photos).defer(TeamProfilePhoto.data),
            selectinload(TeamProfile.submissions),
        )
        .where(TeamProfile.id == profile_id)
        .execution_options(populate_existing=True)
    )
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Perfil não encontrado."
        )
    return profile


def _mark_reviewed(profile: TeamProfile, admin: User | UUID) -> None:
    profile.reviewed_by_id = admin if isinstance(admin, UUID) else admin.id
    profile.reviewed_at = utc_now()


# --- Rotas públicas ------------------------------------------------------------


@public_router.get("", response_model=list[TeamProfilePublic])
async def list_published_profiles(db: DbSession, response: Response) -> list[TeamProfilePublic]:
    result = await db.execute(
        select(TeamProfile)
        .options(selectinload(TeamProfile.photos).defer(TeamProfilePhoto.data))
        .where(TeamProfile.status == TeamProfileStatus.PUBLICADO)
    )
    profiles = sorted(
        result.scalars().all(),
        key=lambda item: (SECTION_ORDER[item.section], item.display_order, fold(item.display_name)),
    )
    response.headers["Cache-Control"] = "public, max-age=60"
    return [_public_profile(profile) for profile in profiles]


@public_router.get("/fotos/{photo_id}/{version}")
async def get_published_photo(
    photo_id: UUID, version: str, request: Request, db: DbSession
) -> Response:
    result = await db.execute(
        select(TeamProfilePhoto)
        .join(TeamProfile, TeamProfile.id == TeamProfilePhoto.profile_id)
        .where(
            TeamProfilePhoto.id == photo_id,
            TeamProfile.status == TeamProfileStatus.PUBLICADO,
        )
    )
    photo = result.scalar_one_or_none()
    if photo is None or photo.sha256[:12] != version:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Foto não encontrada.")
    return _photo_response(photo, request, PUBLIC_PHOTO_CACHE_CONTROL)


# --- Rotas de ADM ------------------------------------------------------------------


@admin_router.get("", response_model=TeamProfilesListResponse)
async def list_profiles(
    db: DbSession,
    _admin: AdmUser,
    status_filter: Annotated[TeamProfileStatus | None, Query(alias="status")] = None,
) -> TeamProfilesListResponse:
    query = select(TeamProfile).options(
        selectinload(TeamProfile.photos).defer(TeamProfilePhoto.data)
    )
    if status_filter is not None:
        query = query.where(TeamProfile.status == status_filter)
    profiles = list((await db.execute(query)).scalars().all())

    pending_rows = await db.execute(
        select(TeamProfileSubmission.profile_id, func.count())
        .where(
            TeamProfileSubmission.applied_at.is_(None),
            TeamProfileSubmission.profile_id.is_not(None),
        )
        .group_by(TeamProfileSubmission.profile_id)
    )
    pending = {profile_id: count for profile_id, count in pending_rows.all()}

    profiles.sort(
        key=lambda item: (SECTION_ORDER[item.section], item.display_order, fold(item.display_name))
    )
    return TeamProfilesListResponse(
        total=len(profiles),
        items=[_admin_profile(profile, pending.get(profile.id, 0)) for profile in profiles],
    )


@admin_router.post("", response_model=TeamProfileAdminDetail, status_code=status.HTTP_201_CREATED)
async def create_profile(
    payload: TeamProfileCreateRequest,
    db: DbSession,
    admin: AdmUser,
) -> TeamProfileAdminDetail:
    email = payload.contact_email.lower() if payload.contact_email else None
    if email:
        existing = await db.execute(
            select(TeamProfile.id).where(TeamProfile.contact_email == email)
        )
        if existing.first() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Já existe um perfil com este e-mail.",
            )

    roles = list(dict.fromkeys(clean_text(role, 80) for role in payload.roles if role.strip()))
    periods = sorted(set(payload.periods))
    profile = TeamProfile(
        slug=await unique_slug(db, payload.display_name),
        display_name=clean_text(payload.display_name, 120),
        contact_email=email,
        section=payload.section,
        headline=clean_text(payload.headline, 160) or build_headline(roles, periods),
        roles=roles,
        periods=periods,
        axioma_bio=clean_multiline(payload.axioma_bio, 600),
        current_bio=clean_multiline(payload.current_bio, 600),
        portfolio_url=payload.portfolio_url,
        display_order=payload.display_order,
        status=TeamProfileStatus.PENDENTE,
        consent_at=utc_now(),
        reviewed_by_id=admin.id,
        reviewed_at=utc_now(),
        photos=[],
        submissions=[],
    )
    db.add(profile)
    await db.flush()
    await record_audit(
        db,
        actor_id=admin.id,
        action="equipe.perfil_criado",
        target=str(profile.id),
        metadata={
            "slug": profile.slug,
            "secao": profile.section.value,
            "autorizacao_declarada_pelo_adm": True,
        },
    )
    await db.commit()
    return _admin_detail(await _load_profile(db, profile.id))


@admin_router.post("/importar", response_model=TeamImportResult)
async def import_form(db: DbSession, admin: AdmUser, source: FormSource) -> TeamImportResult:
    try:
        summary = await import_form_responses(db, source, actor_id=admin.id)
        await db.commit()
    except TeamFormError as exc:
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Outra importação gravou as mesmas respostas agora há pouco. Tente de novo.",
        ) from exc
    return TeamImportResult(**asdict(summary))


@admin_router.post("/sincronizar-contas", response_model=TeamAccountsSyncResult)
async def sync_team_accounts(
    db: DbSession,
    settings: AppSettings,
    admin: AdmUser,
) -> TeamAccountsSyncResult:
    profiles = list(
        (
            await db.execute(
                select(TeamProfile).where(
                    TeamProfile.status == TeamProfileStatus.PUBLICADO
                )
            )
        )
        .scalars()
        .all()
    )
    created_active = 0
    created_inactive = 0
    already_exists = 0
    skipped = 0
    for profile in profiles:
        outcome = await ensure_account_for_team_profile(
            db, profile, settings, actor_id=admin.id
        )
        if outcome == "created_active":
            created_active += 1
        elif outcome == "created_inactive":
            created_inactive += 1
        elif outcome == "already_exists":
            already_exists += 1
        else:
            skipped += 1

    await record_audit(
        db,
        actor_id=admin.id,
        action="equipe.contas_sincronizadas",
        target="perfis_publicados",
        metadata={
            "profiles_checked": len(profiles),
            "created_active": created_active,
            "created_inactive": created_inactive,
            "already_exists": already_exists,
            "skipped": skipped,
        },
    )
    await db.commit()
    return TeamAccountsSyncResult(
        profiles_checked=len(profiles),
        created_active=created_active,
        created_inactive=created_inactive,
        already_exists=already_exists,
        skipped=skipped,
    )


@admin_router.post("/envios/{submission_id}/aplicar", response_model=TeamApplyResult)
async def apply_submission(
    submission_id: UUID,
    db: DbSession,
    admin: AdmUser,
    source: OptionalFormSource,
) -> TeamApplyResult:
    admin_id = admin.id
    submission = await db.get(TeamProfileSubmission, submission_id)
    if submission is None or submission.profile_id is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Envio não encontrado.")
    if submission.applied_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Este envio já foi aplicado."
        )

    newer_rows = await db.execute(
        select(TeamProfileSubmission.submitted_at).where(
            TeamProfileSubmission.profile_id == submission.profile_id,
            TeamProfileSubmission.applied_at.is_not(None),
            TeamProfileSubmission.id != submission.id,
        )
    )
    submission_submitted_at = submission.submitted_at
    sub_time = as_utc(submission_submitted_at)
    if any(as_utc(other_time) > sub_time for other_time in newer_rows.scalars().all()):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe um envio mais recente aplicado a este perfil.",
        )

    profile = await _load_profile(db, submission.profile_id)
    existing_source_ids = {photo.kind: photo.source_file_id for photo in profile.photos}
    download_targets: list[tuple[TeamPhotoKind, str]] = []
    photo_errors: list[str] = []
    for kind, file_id in (
        (TeamPhotoKind.INSTITUCIONAL, submission.photo_institutional_file_id),
        (TeamPhotoKind.LIVRE, submission.photo_casual_file_id),
    ):
        if not file_id or existing_source_ids.get(kind) == file_id:
            continue
        if source is None:
            photo_errors.append(
                f"{kind.value}: a importação do Google não está configurada; "
                "a foto não foi trocada."
            )
            continue
        download_targets.append((kind, file_id))

    answers_payload = dict(submission.answers_json or {})
    profile_id = profile.id
    downloaded_photos = []
    if download_targets:
        assert source is not None
        if not (db.new or db.dirty or db.deleted):
            await db.rollback()
        downloaded_photos, download_errors = await download_submission_photos(
            download_targets, source
        )
        photo_errors.extend(f"{kind.value}: {message}" for kind, message in download_errors)
        submission = await db.get(TeamProfileSubmission, submission_id)
        if submission is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Envio não encontrado."
            )
        profile = await _load_profile(db, profile_id)

    changed = apply_answers(profile, answers_payload)
    for kind, file_id, processed in downloaded_photos:
        set_photo(profile, kind, processed, source_file_id=file_id)
        changed.append(f"foto_{kind.value}")

    if not photo_errors:
        submission.applied_at = utc_now()
        submission.applied_by_id = admin_id
    if profile.consent_at is None or sub_time > as_utc(profile.consent_at):
        profile.consent_at = submission_submitted_at
    _mark_reviewed(profile, admin_id)
    await record_audit(
        db,
        actor_id=admin_id,
        action="equipe.envio_aplicado",
        target=str(profile.id),
        metadata={
            "envio": str(submission.id),
            "campos": changed,
            "erros_foto": len(photo_errors),
        },
    )
    await db.commit()
    reloaded = await _load_profile(db, profile.id)
    return TeamApplyResult(
        profile=_admin_detail(reloaded),
        changed_fields=changed,
        photo_errors=photo_errors,
    )


@admin_router.get("/fotos/{photo_id}")
async def get_photo_for_review(
    photo_id: UUID, request: Request, db: DbSession, _admin: AdmUser
) -> Response:
    photo = await db.get(TeamProfilePhoto, photo_id)
    if photo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Foto não encontrada.")
    return _photo_response(photo, request, ADMIN_PHOTO_CACHE_CONTROL)


@admin_router.get("/{profile_id}", response_model=TeamProfileAdminDetail)
async def get_profile(profile_id: UUID, db: DbSession, _admin: AdmUser) -> TeamProfileAdminDetail:
    return _admin_detail(await _load_profile(db, profile_id))


@admin_router.patch("/{profile_id}", response_model=TeamProfileAdminDetail)
async def update_profile(
    profile_id: UUID,
    payload: TeamProfileUpdateRequest,
    db: DbSession,
    admin: AdmUser,
) -> TeamProfileAdminDetail:
    profile = await _load_profile(db, profile_id)
    changed_fields: list[str] = []
    for field, value in payload.model_dump(exclude_unset=True).items():
        if value is None and field != "portfolio_url":
            continue
        if field in {"display_name", "headline"}:
            value = clean_text(value, 160 if field == "headline" else 120)
        elif field in {"axioma_bio", "current_bio"}:
            value = clean_multiline(value, 600)
        elif field == "roles":
            value = list(dict.fromkeys(clean_text(role, 80) for role in value if role.strip()))
        elif field == "periods":
            value = sorted(set(value))
        elif field == "section":
            value = TeamSection(value)
        old = getattr(profile, field)
        if old != value:
            setattr(profile, field, value)
            changed_fields.append(field)

    if not profile.display_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="O nome não pode ficar vazio."
        )
    if changed_fields:
        _mark_reviewed(profile, admin)
        # Só os nomes dos campos: texto antigo e novo são dado pessoal e não devem
        # ficar na auditoria (PRV-02).
        await record_audit(
            db,
            actor_id=admin.id,
            action="equipe.perfil_editado",
            target=str(profile.id),
            metadata={"campos": sorted(changed_fields)},
        )
        await db.commit()
    return _admin_detail(await _load_profile(db, profile.id))


@admin_router.post("/{profile_id}/publicar", response_model=TeamProfileAdminDetail)
async def publish_profile(
    profile_id: UUID,
    db: DbSession,
    settings: AppSettings,
    admin: AdmUser,
) -> TeamProfileAdminDetail:
    profile = await _load_profile(db, profile_id)
    missing: list[str] = []
    if not profile.display_name.strip():
        missing.append("nome")
    if not profile.axioma_bio.strip():
        missing.append("o que a pessoa fez no Axioma")
    if profile.consent_at is None:
        missing.append("autorização de publicação")
    if missing:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Antes de publicar, falta: " + ", ".join(missing) + ".",
        )
    previous = profile.status
    profile.status = TeamProfileStatus.PUBLICADO
    profile.published_at = utc_now()
    _mark_reviewed(profile, admin)
    await record_audit(
        db,
        actor_id=admin.id,
        action="equipe.perfil_publicado",
        target=str(profile.id),
        metadata={"status_anterior": previous.value},
    )
    await ensure_account_for_team_profile(db, profile, settings, actor_id=admin.id)
    await db.commit()
    return _admin_detail(await _load_profile(db, profile.id))


@admin_router.post("/{profile_id}/ocultar", response_model=TeamProfileAdminDetail)
async def hide_profile(profile_id: UUID, db: DbSession, admin: AdmUser) -> TeamProfileAdminDetail:
    profile = await _load_profile(db, profile_id)
    previous = profile.status
    profile.status = TeamProfileStatus.OCULTO
    _mark_reviewed(profile, admin)
    await record_audit(
        db,
        actor_id=admin.id,
        action="equipe.perfil_ocultado",
        target=str(profile.id),
        metadata={"status_anterior": previous.value},
    )
    await db.commit()
    return _admin_detail(await _load_profile(db, profile.id))


@admin_router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_profile(profile_id: UUID, db: DbSession, admin: AdmUser) -> Response:
    profile = await _load_profile(db, profile_id)
    await db.delete(profile)
    # O pedido de retirada apaga textos, fotos e envios, e também o que a auditoria
    # guardou do perfil (slug, seção, campos). Ficam quem excluiu, quando e o
    # identificador, que sozinho não diz quem era a pessoa.
    await scrub_profile_audit(db, profile_id)
    await record_audit(
        db,
        actor_id=admin.id,
        action="equipe.perfil_excluido",
        target=str(profile_id),
    )
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@admin_router.put("/{profile_id}/fotos/{kind}", response_model=TeamProfileAdminDetail)
async def upload_photo(
    profile_id: UUID,
    kind: TeamPhotoKind,
    db: DbSession,
    admin: AdmUser,
    file: Annotated[UploadFile, File()],
) -> TeamProfileAdminDetail:
    profile = await _load_profile(db, profile_id)
    raw = await file.read(MAX_INPUT_BYTES + 1)
    try:
        processed = await asyncio.to_thread(process_photo, raw)
    except PhotoError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    set_photo(profile, kind, processed)
    _mark_reviewed(profile, admin)
    await record_audit(
        db,
        actor_id=admin.id,
        action="equipe.foto_trocada",
        target=str(profile.id),
        metadata={"tipo": kind.value, "sha256": processed.sha256},
    )
    await db.commit()
    return _admin_detail(await _load_profile(db, profile.id))


@admin_router.post("/{profile_id}/fotos/formulario", response_model=TeamApplyResult)
async def fetch_form_photos(
    profile_id: UUID,
    db: DbSession,
    admin: AdmUser,
    source: FormSource,
) -> TeamApplyResult:
    """Busca no formulário as fotos que faltam no perfil.

    Serve para as fotos que não entraram na importação (por exemplo, as HDR do
    iPhone, recusadas antes). Só preenche posições vazias, sempre com a foto do
    envio aplicado mais recente; foto já presente no perfil não é trocada.
    """
    admin_id = admin.id
    profile = await _load_profile(db, profile_id)
    rows = await db.execute(
        select(TeamProfileSubmission)
        .where(
            TeamProfileSubmission.profile_id == profile.id,
            TeamProfileSubmission.applied_at.is_not(None),
        )
        .order_by(TeamProfileSubmission.submitted_at.desc())
    )
    submissions = list(rows.scalars().all())
    targets: list[tuple[TeamPhotoKind, str]] = []
    for kind, attribute in (
        (TeamPhotoKind.INSTITUCIONAL, "photo_institutional_file_id"),
        (TeamPhotoKind.LIVRE, "photo_casual_file_id"),
    ):
        if profile.photo(kind) is not None:
            continue
        file_id = next(
            (getattr(item, attribute) for item in submissions if getattr(item, attribute)),
            None,
        )
        if file_id:
            targets.append((kind, file_id))

    if not targets:
        return TeamApplyResult(profile=_admin_detail(profile), changed_fields=[], photo_errors=[])

    # Baixa fora da transação, como na importação, para não segurar a conexão.
    if not (db.new or db.dirty or db.deleted):
        await db.rollback()
    downloaded, download_errors = await download_submission_photos(targets, source)
    profile = await _load_profile(db, profile_id)

    changed: list[str] = []
    for kind, file_id, processed in downloaded:
        if profile.photo(kind) is not None:
            # Um ADM pôs uma foto nessa posição enquanto o download acontecia.
            continue
        set_photo(profile, kind, processed, source_file_id=file_id)
        changed.append(f"foto_{kind.value}")
    photo_errors = [f"{kind.value}: {message}" for kind, message in download_errors]

    if changed:
        _mark_reviewed(profile, admin_id)
    await record_audit(
        db,
        actor_id=admin_id,
        action="equipe.fotos_buscadas_no_formulario",
        target=str(profile.id),
        metadata={
            "tipos": [field.removeprefix("foto_") for field in changed],
            "erros_foto": len(photo_errors),
        },
    )
    await db.commit()
    reloaded = await _load_profile(db, profile.id)
    return TeamApplyResult(
        profile=_admin_detail(reloaded),
        changed_fields=changed,
        photo_errors=photo_errors,
    )


@admin_router.delete("/{profile_id}/fotos/{kind}", response_model=TeamProfileAdminDetail)
async def delete_photo(
    profile_id: UUID, kind: TeamPhotoKind, db: DbSession, admin: AdmUser
) -> TeamProfileAdminDetail:
    profile = await _load_profile(db, profile_id)
    photo = profile.photo(kind)
    if photo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Foto não encontrada.")
    profile.photos.remove(photo)
    _mark_reviewed(profile, admin)
    await record_audit(
        db,
        actor_id=admin.id,
        action="equipe.foto_removida",
        target=str(profile.id),
        metadata={"tipo": kind.value},
    )
    await db.commit()
    return _admin_detail(await _load_profile(db, profile.id))
