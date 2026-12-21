import json
from collections.abc import AsyncGenerator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from io import BytesIO

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from PIL import ExifTags, Image, JpegImagePlugin
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.v1.team import get_optional_team_form_source, get_team_form_source
from app.core.config import Settings
from app.db.session import get_db
from app.main import create_app
from app.models.audit import AuditLog
from app.models.team import TeamProfile, TeamProfileSubmission, TeamSection
from app.models.user import UserRole
from app.services import team_form_import, team_photos
from app.services.seed import ensure_initial_data
from app.services.team_form_import import (
    FORM_QUESTIONS,
    FormAnswer,
    FormResponse,
    FormSnapshot,
    GoogleFormsSource,
    TeamFormError,
)
from app.services.team_photos import MAX_INPUT_BYTES, PhotoError, process_photo
from app.services.team_profiles import (
    build_headline,
    normalize_periods,
    normalize_roles,
    normalize_url,
    suggest_section,
)

CONSENT_OPTION = "Autorizo o Projeto Axioma..."


def _photo_with_gps_and_rotation() -> bytes:
    """JPEG 40x20 com GPS no EXIF e orientação 6 (celular deitado)."""
    image = Image.new("RGB", (40, 20), (200, 30, 30))
    exif = Image.Exif()
    exif[ExifTags.Base.Orientation] = 6
    gps = exif.get_ifd(ExifTags.IFD.GPSInfo)
    gps[ExifTags.GPS.GPSLatitudeRef] = "S"
    gps[ExifTags.GPS.GPSLatitude] = (22.0, 54.0, 0.0)
    buffer = BytesIO()
    image.save(buffer, format="JPEG", exif=exif)
    return buffer.getvalue()


def _png_bytes() -> bytes:
    buffer = BytesIO()
    Image.new("RGBA", (30, 30), (0, 0, 255, 128)).save(buffer, format="PNG")
    return buffer.getvalue()


def _response(
    response_id: str = "resp-1",
    *,
    email: str = "Ana.Souza@impatech.edu.br",
    submitted_at: datetime | None = None,
    bio_axioma: str = "Dei o minicurso de Probabilidade em 2026.1 e 2026.2.",
    photo_id: str = "foto-1",
    consent: bool = True,
    still_in_team: str = "Sim",
) -> FormResponse:
    titles = FORM_QUESTIONS
    answers = {
        titles["nome"]: FormAnswer(texts=["  Ana   Souza "]),
        titles["ainda_na_equipe"]: FormAnswer(texts=[still_in_team]),
        titles["funcoes"]: FormAnswer(texts=["Professor(a) de minicurso", "Fundador(a)"]),
        titles["periodos"]: FormAnswer(texts=["2026.2", "2025.2 (piloto)", "2026.1"]),
        titles["bio_axioma"]: FormAnswer(texts=[bio_axioma]),
        titles["bio_atual"]: FormAnswer(texts=["Estudo Matemática no IMPA Tech."]),
        titles["portfolio"]: FormAnswer(texts=["https://exemplo.org/ana"]),
        titles["foto_institucional"]: FormAnswer(file_ids=[photo_id]),
    }
    if consent:
        answers[titles["autorizacao"]] = FormAnswer(texts=[CONSENT_OPTION])
    return FormResponse(
        response_id=response_id,
        submitted_at=submitted_at or datetime(2026, 12, 18, 12, 0, tzinfo=UTC),
        respondent_email=email,
        answers=answers,
    )


@dataclass
class FakeFormSource:
    responses: list[FormResponse] = field(default_factory=list)
    files: dict[str, bytes] = field(default_factory=dict)
    titles: list[str] = field(default_factory=lambda: list(FORM_QUESTIONS.values()))
    # Como no Google Forms: a pergunta de autorização é de múltipla escolha.
    options: dict[str, list[str]] = field(
        default_factory=lambda: {FORM_QUESTIONS["autorizacao"]: [CONSENT_OPTION, "Não autorizo"]}
    )

    async def fetch_snapshot(self) -> FormSnapshot:
        return FormSnapshot(
            question_titles=self.titles,
            responses=list(self.responses),
            question_options=dict(self.options),
        )

    async def download_file(self, file_id: str) -> bytes:
        if file_id not in self.files:
            raise TeamFormError("arquivo inexistente")
        return self.files[file_id]


@pytest.fixture
def fake_source() -> FakeFormSource:
    return FakeFormSource(files={"foto-1": _photo_with_gps_and_rotation()})


@pytest.fixture
async def team_client(
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
    fake_source: FakeFormSource,
) -> AsyncGenerator[AsyncClient]:
    app = create_app(settings_override=test_settings)

    async def override_get_db() -> AsyncGenerator[AsyncSession]:
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_team_form_source] = lambda: fake_source
    app.dependency_overrides[get_optional_team_form_source] = lambda: fake_source

    async with db_session_factory() as session:
        await ensure_initial_data(session, test_settings)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client


async def _login(client: AsyncClient, role: UserRole) -> None:
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text


async def _audit_actions(factory: async_sessionmaker[AsyncSession]) -> list[AuditLog]:
    async with factory() as session:
        result = await session.execute(select(AuditLog).order_by(AuditLog.created_at))
        return list(result.scalars().all())


# --- Regras puras ------------------------------------------------------------------------


def test_helpers_normalize_form_answers() -> None:
    assert normalize_periods(["2026.2", "2025.2 (piloto)", "x", "2026.1", "2026.1"]) == [
        "2025.2",
        "2026.1",
        "2026.2",
    ]
    assert normalize_roles(["Professor(a) de minicurso", "Fundador(a)", "Design do site"]) == [
        "Minicursos",
        "Fundação do projeto",
        "Design do site",
    ]
    assert normalize_url("https://exemplo.org/ana") == "https://exemplo.org/ana"
    assert normalize_url("javascript:alert(1)") is None
    assert normalize_url("exemplo.org") is None
    assert suggest_section(False, ["Minicursos"]) == TeamSection.EX_MEMBROS
    assert suggest_section(True, ["Minicursos"]) == TeamSection.PROFESSORES
    assert suggest_section(True, ["Fundação do projeto"]) == TeamSection.FUNDADORES
    assert suggest_section(True, ["Organização"]) == TeamSection.ORGANIZACAO
    assert (
        build_headline(["Minicursos", "Fundação do projeto"], ["2025.2", "2026.2"])
        == "Minicursos · 2025.2 a 2026.2"
    )


def test_process_photo_strips_exif_applies_rotation_and_rejects_bad_files() -> None:
    processed = process_photo(_photo_with_gps_and_rotation())
    with Image.open(BytesIO(processed.data)) as image:
        assert image.format == "JPEG"
        assert (image.width, image.height) == (20, 40)
        assert len(image.getexif()) == 0

    png = process_photo(_png_bytes())
    with Image.open(BytesIO(png.data)) as image:
        assert image.format == "JPEG"
        assert image.mode == "RGB"

    with pytest.raises(PhotoError):
        process_photo(b"%PDF-1.4 nao e imagem")
    with pytest.raises(PhotoError):
        process_photo(b"")


# --- Importação, revisão e publicação ----------------------------------------------------


async def test_import_creates_pending_profile_and_is_idempotent(
    team_client: AsyncClient,
    fake_source: FakeFormSource,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    fake_source.responses = [_response()]
    await _login(team_client, UserRole.ADM)

    first = await team_client.post("/api/v1/admin/equipe/importar")
    assert first.status_code == 200, first.text
    assert first.json() == {
        "responses_seen": 1,
        "new_submissions": 1,
        "created_profiles": 1,
        "pending_updates": 0,
        "skipped_duplicates": 0,
        "skipped_without_consent": 0,
        "photo_errors": [],
    }

    second = await team_client.post("/api/v1/admin/equipe/importar")
    assert second.json()["skipped_duplicates"] == 1
    assert second.json()["created_profiles"] == 0

    public = await team_client.get("/api/v1/equipe")
    assert public.status_code == 200
    assert public.json() == []

    listing = (await team_client.get("/api/v1/admin/equipe")).json()
    assert listing["total"] == 1
    item = listing["items"][0]
    assert item["status"] == "pendente"
    assert item["display_name"] == "Ana Souza"
    assert item["slug"] == "ana-souza"
    assert item["contact_email"] == "ana.souza@impatech.edu.br"
    assert item["section"] == "professores"
    assert item["roles"] == ["Minicursos", "Fundação do projeto"]
    assert item["periods"] == ["2025.2", "2026.1", "2026.2"]
    assert item["headline"] == "Minicursos · 2025.2 a 2026.2"
    assert [photo["kind"] for photo in item["photos"]] == ["institucional"]

    photo_resp = await team_client.get(item["photos"][0]["admin_path"])
    assert photo_resp.status_code == 200
    assert photo_resp.headers["content-type"] == "image/jpeg"
    with Image.open(BytesIO(photo_resp.content)) as image:
        assert len(image.getexif()) == 0

    audit = await _audit_actions(db_session_factory)
    sync_actions = [(entry.action, entry.channel) for entry in audit if entry.channel == "sync"]
    assert ("equipe.perfil_criado_pelo_formulario", "sync") in sync_actions
    assert sync_actions.count(("equipe.importar_formulario", "sync")) == 2


async def test_review_publish_hide_and_public_payload(
    team_client: AsyncClient,
    fake_source: FakeFormSource,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    fake_source.responses = [_response()]
    await _login(team_client, UserRole.ADM)
    await team_client.post("/api/v1/admin/equipe/importar")
    profile_id = (await team_client.get("/api/v1/admin/equipe")).json()["items"][0]["id"]

    bad_url = await team_client.patch(
        f"/api/v1/admin/equipe/{profile_id}", json={"portfolio_url": "javascript:alert(1)"}
    )
    assert bad_url.status_code == 422
    bad_period = await team_client.patch(
        f"/api/v1/admin/equipe/{profile_id}", json={"periods": ["2026"]}
    )
    assert bad_period.status_code == 422

    edited = await team_client.patch(
        f"/api/v1/admin/equipe/{profile_id}",
        json={"headline": "Professora de Probabilidade · 2026.1 e 2026.2", "display_order": 5},
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["headline"] == "Professora de Probabilidade · 2026.1 e 2026.2"

    published = await team_client.post(f"/api/v1/admin/equipe/{profile_id}/publicar")
    assert published.status_code == 200
    assert published.json()["status"] == "publicado"

    public = (await team_client.get("/api/v1/equipe")).json()
    assert len(public) == 1
    entry = public[0]
    assert "contact_email" not in entry
    assert "id" not in entry
    assert entry["display_name"] == "Ana Souza"
    assert entry["portfolio_url"] == "https://exemplo.org/ana"
    # Só veio a foto institucional: ela vale também para a posição da outra foto.
    assert entry["photo_casual_path"] == entry["photo_institutional_path"]

    photo_path = entry["photo_institutional_path"]
    photo = await team_client.get(photo_path)
    assert photo.status_code == 200
    assert photo.headers["cache-control"] == "public, max-age=86400"
    cached = await team_client.get(photo_path, headers={"If-None-Match": photo.headers["etag"]})
    assert cached.status_code == 304
    wrong_version = photo_path.rsplit("/", 1)[0] + "/000000000000"
    assert (await team_client.get(wrong_version)).status_code == 404

    hidden = await team_client.post(f"/api/v1/admin/equipe/{profile_id}/ocultar")
    assert hidden.json()["status"] == "oculto"
    assert (await team_client.get("/api/v1/equipe")).json() == []
    assert (await team_client.get(photo_path)).status_code == 404

    audit = await _audit_actions(db_session_factory)
    edit_entry = next(entry for entry in audit if entry.action == "equipe.perfil_editado")
    assert edit_entry.channel == "web"
    # A auditoria guarda só os nomes dos campos, nunca o texto antigo nem o novo.
    assert edit_entry.metadata_json == {"campos": ["display_order", "headline"]}
    actions = {entry.action for entry in audit}
    assert {"equipe.perfil_publicado", "equipe.perfil_ocultado"} <= actions


async def test_new_version_of_response_waits_for_admin_to_apply(
    team_client: AsyncClient,
    fake_source: FakeFormSource,
) -> None:
    fake_source.responses = [_response()]
    await _login(team_client, UserRole.ADM)
    await team_client.post("/api/v1/admin/equipe/importar")
    profile_id = (await team_client.get("/api/v1/admin/equipe")).json()["items"][0]["id"]

    fake_source.files["foto-2"] = _png_bytes()
    fake_source.responses = [
        _response(
            submitted_at=datetime(2026, 12, 18, 12, 0, tzinfo=UTC) + timedelta(days=1),
            bio_axioma="Dei Probabilidade em 2026.1, 2026.2 e 2027.1.",
            photo_id="foto-2",
        )
    ]
    result = (await team_client.post("/api/v1/admin/equipe/importar")).json()
    assert result["pending_updates"] == 1
    assert result["created_profiles"] == 0

    detail = (await team_client.get(f"/api/v1/admin/equipe/{profile_id}")).json()
    assert detail["pending_submissions"] == 1
    assert detail["axioma_bio"] == "Dei o minicurso de Probabilidade em 2026.1 e 2026.2."
    pending = next(item for item in detail["submissions"] if item["applied_at"] is None)

    applied = await team_client.post(f"/api/v1/admin/equipe/envios/{pending['id']}/aplicar")
    assert applied.status_code == 200, applied.text
    body = applied.json()
    assert "axioma_bio" in body["changed_fields"]
    assert "foto_institucional" in body["changed_fields"]
    assert body["photo_errors"] == []
    assert body["profile"]["pending_submissions"] == 0
    assert body["profile"]["axioma_bio"] == "Dei Probabilidade em 2026.1, 2026.2 e 2027.1."


async def test_response_without_consent_is_not_stored(
    team_client: AsyncClient,
    fake_source: FakeFormSource,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    fake_source.responses = [_response(consent=False)]
    await _login(team_client, UserRole.ADM)
    result = (await team_client.post("/api/v1/admin/equipe/importar")).json()
    assert result["skipped_without_consent"] == 1
    async with db_session_factory() as session:
        assert (await session.execute(select(TeamProfileSubmission))).first() is None
        assert (await session.execute(select(TeamProfile))).first() is None


async def test_import_reports_renamed_questions(
    team_client: AsyncClient,
    fake_source: FakeFormSource,
) -> None:
    fake_source.titles = [
        title for title in FORM_QUESTIONS.values() if title != FORM_QUESTIONS["bio_atual"]
    ]
    await _login(team_client, UserRole.ADM)
    resp = await team_client.post("/api/v1/admin/equipe/importar")
    assert resp.status_code == 502
    assert FORM_QUESTIONS["bio_atual"] in resp.json()["detail"]


async def test_admin_routes_require_adm(team_client: AsyncClient) -> None:
    assert (await team_client.get("/api/v1/admin/equipe")).status_code == 401
    await _login(team_client, UserRole.MEMBRO)
    assert (await team_client.get("/api/v1/admin/equipe")).status_code == 403
    assert (await team_client.post("/api/v1/admin/equipe/importar")).status_code == 403


async def test_import_without_configuration_returns_503(client: AsyncClient) -> None:
    await _login(client, UserRole.ADM)
    resp = await client.post("/api/v1/admin/equipe/importar")
    assert resp.status_code == 503
    assert "TEAM_FORM_ID" in resp.json()["detail"]
    fetch = await client.post(
        "/api/v1/admin/equipe/00000000-0000-0000-0000-000000000000/fotos/formulario"
    )
    assert fetch.status_code == 503


async def test_missing_form_photos_can_be_fetched_again(
    team_client: AsyncClient,
    fake_source: FakeFormSource,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    # A foto não entra na importação (como as fotos HDR, antes recusadas pela API).
    fake_source.files = {"foto-1": b"ainda nao e uma imagem"}
    fake_source.responses = [_response()]
    await _login(team_client, UserRole.ADM)
    imported = (await team_client.post("/api/v1/admin/equipe/importar")).json()
    assert imported["created_profiles"] == 1
    assert len(imported["photo_errors"]) == 1
    profile_id = (await team_client.get("/api/v1/admin/equipe")).json()["items"][0]["id"]

    # Importar de novo não tenta a foto outra vez: a resposta já foi importada.
    again = (await team_client.post("/api/v1/admin/equipe/importar")).json()
    assert again["skipped_duplicates"] == 1

    fake_source.files = {"foto-1": _hdr_photo((800, 600))}
    fetched = await team_client.post(f"/api/v1/admin/equipe/{profile_id}/fotos/formulario")
    assert fetched.status_code == 200, fetched.text
    body = fetched.json()
    assert body["changed_fields"] == ["foto_institucional"]
    assert body["photo_errors"] == []
    assert [photo["kind"] for photo in body["profile"]["photos"]] == ["institucional"]

    # Com a posição preenchida, não há o que buscar e nada é trocado.
    repeat = (await team_client.post(f"/api/v1/admin/equipe/{profile_id}/fotos/formulario")).json()
    assert repeat["changed_fields"] == []

    await team_client.post(f"/api/v1/admin/equipe/{profile_id}/publicar")
    entry = (await team_client.get("/api/v1/equipe")).json()[0]
    assert entry["photo_casual_path"] == entry["photo_institutional_path"]
    assert (await team_client.get(entry["photo_casual_path"])).status_code == 200

    audit = await _audit_actions(db_session_factory)
    fetches = [item for item in audit if item.action == "equipe.fotos_buscadas_no_formulario"]
    assert len(fetches) == 1
    assert fetches[0].metadata_json == {"tipos": ["institucional"], "erros_foto": 0}


async def test_manual_profile_photo_upload_and_removal_request(
    team_client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _login(team_client, UserRole.ADM)
    missing_consent = await team_client.post(
        "/api/v1/admin/equipe",
        json={"display_name": "Profª Cilene Rodrigues", "section": "coordenacao"},
    )
    assert missing_consent.status_code == 422

    created = await team_client.post(
        "/api/v1/admin/equipe",
        json={
            "display_name": "Profª Cilene Rodrigues",
            "section": "coordenacao",
            "headline": "Orientação acadêmica · IMPA Tech",
            "axioma_bio": "Orienta o desenvolvimento pedagógico do projeto.",
            "consent_confirmed": True,
        },
    )
    assert created.status_code == 201, created.text
    profile = created.json()
    assert profile["slug"] == "profa-cilene-rodrigues"

    uploaded = await team_client.put(
        f"/api/v1/admin/equipe/{profile['id']}/fotos/livre",
        files={"file": ("retrato.png", _png_bytes(), "image/png")},
    )
    assert uploaded.status_code == 200, uploaded.text
    assert [photo["kind"] for photo in uploaded.json()["photos"]] == ["livre"]

    rejected = await team_client.put(
        f"/api/v1/admin/equipe/{profile['id']}/fotos/institucional",
        files={"file": ("x.pdf", b"%PDF-1.4", "application/pdf")},
    )
    assert rejected.status_code == 400

    deleted = await team_client.delete(f"/api/v1/admin/equipe/{profile['id']}")
    assert deleted.status_code == 204
    assert (await team_client.get(f"/api/v1/admin/equipe/{profile['id']}")).status_code == 404

    audit = await _audit_actions(db_session_factory)
    removal = next(entry for entry in audit if entry.action == "equipe.perfil_excluido")
    assert removal.target == profile["id"]
    assert removal.actor_id is not None
    assert removal.metadata_json == {}


def test_process_photo_enforces_size_pixel_bomb_limits_resize_and_icc_profile(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(PhotoError, match="10 MB"):
        process_photo(b"0" * (MAX_INPUT_BYTES + 1))

    large_rgb = BytesIO()
    Image.new("RGB", (1600, 1000), (10, 80, 120)).save(
        large_rgb, format="JPEG", icc_profile=b"fake-rgb-icc"
    )
    resized = process_photo(large_rgb.getvalue())
    assert (resized.width, resized.height) == (960, 600)
    with Image.open(BytesIO(resized.data)) as img:
        assert img.info.get("icc_profile") == b"fake-rgb-icc"

    gray_buf = BytesIO()
    Image.new("L", (40, 40), 128).save(gray_buf, format="JPEG", icc_profile=b"gray-icc")
    gray_processed = process_photo(gray_buf.getvalue())
    with Image.open(BytesIO(gray_processed.data)) as img:
        assert img.mode == "RGB"
        assert img.info.get("icc_profile") is None

    monkeypatch.setattr(team_photos, "MAX_PIXELS", 500)
    with pytest.raises(PhotoError, match="resolução grande demais"):
        process_photo(_png_bytes())

    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 200)
    with pytest.raises(PhotoError, match="resolução grande demais"):
        process_photo(_png_bytes())


def _hdr_photo(size: tuple[int, int], *, orientation: int = 1) -> bytes:
    """Foto HDR como as do iPhone: o Pillow abre como MPO (foto principal + mapa de ganho)."""
    exif = Image.Exif()
    exif[ExifTags.Base.Orientation] = orientation
    buffer = BytesIO()
    Image.new("RGB", size, (30, 120, 60)).save(
        buffer,
        format="MPO",
        save_all=True,
        append_images=[Image.new("L", (size[0] // 4, size[1] // 4), 128)],
        exif=exif,
        icc_profile=b"display-p3",
    )
    return buffer.getvalue()


def test_process_photo_accepts_hdr_photos_as_a_single_jpeg() -> None:
    raw = _hdr_photo((400, 300), orientation=6)
    with Image.open(BytesIO(raw)) as source:
        assert source.format == "MPO"
        assert getattr(source, "n_frames", 1) == 2

    processed = process_photo(raw)

    assert (processed.width, processed.height) == (300, 400)
    with Image.open(BytesIO(processed.data)) as img:
        assert img.format == "JPEG"
        assert getattr(img, "n_frames", 1) == 1
        assert img.info.get("icc_profile") == b"display-p3"
        assert not img.getexif()


def test_process_photo_decodes_large_jpegs_already_reduced(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    drafts: list[tuple[int, int]] = []
    real_draft = JpegImagePlugin.JpegImageFile.draft

    def recording_draft(self, mode, size):  # type: ignore[no-untyped-def]
        if size:
            drafts.append(size)
        return real_draft(self, mode, size)

    monkeypatch.setattr(JpegImagePlugin.JpegImageFile, "draft", recording_draft)

    # Mais pixels que o limite de PNG/WEBP: JPEG passa porque não é decodificado inteiro.
    monkeypatch.setattr(team_photos, "MAX_PIXELS", 1_000_000)
    big_jpeg = BytesIO()
    Image.new("RGB", (4000, 3000), (90, 90, 160)).save(big_jpeg, format="JPEG")
    processed = process_photo(big_jpeg.getvalue())
    assert (processed.width, processed.height) == (960, 720)
    assert drafts == [(1920, 1440)]

    big_png = BytesIO()
    Image.new("RGB", (2000, 1000), (90, 90, 160)).save(big_png, format="PNG")
    with pytest.raises(PhotoError, match="mais de 1 megapixels"):
        process_photo(big_png.getvalue())

    monkeypatch.setattr(team_photos, "MAX_JPEG_PIXELS", 2_000_000)
    with pytest.raises(PhotoError, match="mais de 2 megapixels"):
        process_photo(big_jpeg.getvalue())


def test_process_photo_names_heic_and_avif_files() -> None:
    heic = b"\x00\x00\x00\x18ftypheic" + b"\x00" * 64
    with pytest.raises(PhotoError, match="HEIC"):
        process_photo(heic)
    avif = b"\x00\x00\x00\x18ftypavif" + b"\x00" * 64
    with pytest.raises(PhotoError, match="AVIF"):
        process_photo(avif)
    with pytest.raises(PhotoError, match="não é uma imagem"):
        process_photo(b"texto qualquer")


async def test_negative_consent_is_rejected(
    team_client: AsyncClient,
    fake_source: FakeFormSource,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    resp = _response(consent=False)
    resp.answers[FORM_QUESTIONS["autorizacao"]] = FormAnswer(texts=["Não autorizo"])
    fake_source.responses = [resp]
    await _login(team_client, UserRole.ADM)

    result = (await team_client.post("/api/v1/admin/equipe/importar")).json()
    assert result["skipped_without_consent"] == 1
    assert result["created_profiles"] == 0
    async with db_session_factory() as session:
        assert (await session.execute(select(TeamProfileSubmission))).first() is None
        assert (await session.execute(select(TeamProfile))).first() is None


async def test_apply_submission_guards_order_consent_and_photo_errors(
    team_client: AsyncClient,
    fake_source: FakeFormSource,
) -> None:
    t0 = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
    t1 = t0 + timedelta(days=1)
    t2 = t0 + timedelta(days=2)

    fake_source.responses = [_response("resp-0", submitted_at=t0)]
    await _login(team_client, UserRole.ADM)
    await team_client.post("/api/v1/admin/equipe/importar")
    profile_id = (await team_client.get("/api/v1/admin/equipe")).json()["items"][0]["id"]

    # Importa uma versão intermediária (t1) e uma mais nova (t2) com foto faltante no Drive.
    fake_source.responses = [
        _response("resp-1", submitted_at=t1, bio_axioma="Versão intermediária"),
        _response("resp-2", submitted_at=t2, bio_axioma="Versão mais recente", photo_id="foto-2"),
    ]
    await team_client.post("/api/v1/admin/equipe/importar")

    detail = (await team_client.get(f"/api/v1/admin/equipe/{profile_id}")).json()
    by_resp = {item["response_id"]: item for item in detail["submissions"]}
    sub_old = by_resp["resp-1"]["id"]
    sub_new = by_resp["resp-2"]["id"]

    # Quando a foto falha, o envio continua pendente e o consentimento avança para t2.
    partial = await team_client.post(f"/api/v1/admin/equipe/envios/{sub_new}/aplicar")
    assert partial.status_code == 200, partial.text
    partial_body = partial.json()
    assert len(partial_body["photo_errors"]) == 1
    assert partial_body["profile"]["axioma_bio"] == "Versão mais recente"
    assert partial_body["profile"]["pending_submissions"] == 2
    consent_after_t2 = partial_body["profile"]["consent_at"]

    # Agora a foto está disponível: nova tentativa conclui a aplicação.
    fake_source.files["foto-2"] = _png_bytes()
    retried = await team_client.post(f"/api/v1/admin/equipe/envios/{sub_new}/aplicar")
    assert retried.status_code == 200, retried.text
    assert retried.json()["photo_errors"] == []
    assert "foto_institucional" in retried.json()["changed_fields"]
    assert retried.json()["profile"]["pending_submissions"] == 1

    # Reaplicar envio já aplicado devolve 409.
    already_applied = await team_client.post(f"/api/v1/admin/equipe/envios/{sub_new}/aplicar")
    assert already_applied.status_code == 409

    # Aplicar envio mais antigo (t1 < t2) devolve 409 e não retrocede consent_at.
    older = await team_client.post(f"/api/v1/admin/equipe/envios/{sub_old}/aplicar")
    assert older.status_code == 409
    current_profile = (await team_client.get(f"/api/v1/admin/equipe/{profile_id}")).json()
    assert current_profile["consent_at"] == consent_after_t2


async def test_google_forms_source_wraps_http_errors_and_url_encodes_ids() -> None:
    class DummyCreds:
        valid = True
        token = "fake-token"

        def refresh(self, _request: object) -> None:
            return None

    seen_urls: list[str] = []

    async def forbidden(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        return httpx.Response(403, json={"error": "forbidden"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(forbidden)) as client:
        src_403 = GoogleFormsSource("form/1?x", DummyCreds(), client=client)
        with pytest.raises(TeamFormError, match="não acessa o formulário"):
            await src_403.fetch_snapshot()
        assert "form%2F1%3Fx" in seen_urls[0]

    async def server_error(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="err")

    async with httpx.AsyncClient(transport=httpx.MockTransport(server_error)) as client:
        src_500 = GoogleFormsSource("form-1", DummyCreds(), client=client)
        with pytest.raises(TeamFormError, match="erro 500"):
            await src_500.fetch_snapshot()

    async def connect_boom(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        raise httpx.ConnectError("boom", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(connect_boom)) as client:
        src_net = GoogleFormsSource("form-1", DummyCreds(), client=client)
        with pytest.raises(TeamFormError, match="Falha de rede"):
            await src_net.fetch_snapshot()
        with pytest.raises(TeamFormError, match="Falha de rede"):
            await src_net.download_file("file/2#y")
        assert "file%2F2%23y" in seen_urls[-1]

    async def drive_404(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        return httpx.Response(404, text="not found")

    async with httpx.AsyncClient(transport=httpx.MockTransport(drive_404)) as client:
        src_drive_404 = GoogleFormsSource("form-1", DummyCreds(), client=client)
        with pytest.raises(TeamFormError, match="erro 404"):
            await src_drive_404.download_file("file/2#y")


# --- T-11: auditoria sem dado pessoal, cache da foto, consentimento e teto -----------------


async def _import_and_publish(
    team_client: AsyncClient, fake_source: FakeFormSource
) -> tuple[str, dict]:
    fake_source.responses = [_response()]
    await _login(team_client, UserRole.ADM)
    await team_client.post("/api/v1/admin/equipe/importar")
    profile_id = (await team_client.get("/api/v1/admin/equipe")).json()["items"][0]["id"]
    published = await team_client.post(f"/api/v1/admin/equipe/{profile_id}/publicar")
    assert published.status_code == 200, published.text
    entry = (await team_client.get("/api/v1/equipe")).json()[0]
    return profile_id, entry


async def test_profile_edit_audit_records_only_field_names(
    team_client: AsyncClient,
    fake_source: FakeFormSource,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    fake_source.responses = [_response()]
    await _login(team_client, UserRole.ADM)
    await team_client.post("/api/v1/admin/equipe/importar")
    profile_id = (await team_client.get("/api/v1/admin/equipe")).json()["items"][0]["id"]

    edited = await team_client.patch(
        f"/api/v1/admin/equipe/{profile_id}",
        json={
            "display_name": "Ana S. Souza",
            "axioma_bio": "Texto novo sobre a pessoa.",
            "roles": ["Design do site"],
            "portfolio_url": None,
        },
    )
    assert edited.status_code == 200, edited.text

    # Mesmo valor de novo: nada mudou, então não grava outra linha.
    again = await team_client.patch(
        f"/api/v1/admin/equipe/{profile_id}", json={"axioma_bio": "Texto novo sobre a pessoa."}
    )
    assert again.status_code == 200

    audit = await _audit_actions(db_session_factory)
    entries = [entry for entry in audit if entry.action == "equipe.perfil_editado"]
    assert len(entries) == 1
    assert entries[0].metadata_json == {
        "campos": ["axioma_bio", "display_name", "portfolio_url", "roles"]
    }
    dumped = json.dumps(entries[0].metadata_json, ensure_ascii=False)
    for personal_text in (
        "Texto novo",
        "Ana S.",
        "Design do site",
        "Dei o minicurso",
        "Ana Souza",
        "exemplo.org",
    ):
        assert personal_text not in dumped


async def test_public_photo_cache_is_one_day_with_etag_revalidation(
    team_client: AsyncClient,
    fake_source: FakeFormSource,
) -> None:
    profile_id, entry = await _import_and_publish(team_client, fake_source)
    path = entry["photo_institutional_path"]

    photo = await team_client.get(path)
    assert photo.status_code == 200
    assert photo.headers["cache-control"] == "public, max-age=86400"
    assert "immutable" not in photo.headers["cache-control"]
    etag = photo.headers["etag"]
    assert etag.startswith('"') and etag.endswith('"')

    # A revalidação aceita o ETag como o navegador, um proxy ou uma lista o enviam.
    for header in (etag, f"W/{etag}", f'"outro", {etag}', "*"):
        cached = await team_client.get(path, headers={"If-None-Match": header})
        assert cached.status_code == 304, header
        assert cached.headers["etag"] == etag
        assert cached.headers["cache-control"] == "public, max-age=86400"
        assert cached.content == b""
    stale = await team_client.get(path, headers={"If-None-Match": '"0000"'})
    assert stale.status_code == 200
    assert stale.content == photo.content

    # A foto para revisão dos ADMs continua sem cache nenhum.
    detail = (await team_client.get(f"/api/v1/admin/equipe/{profile_id}")).json()
    reviewed = await team_client.get(detail["photos"][0]["admin_path"])
    assert reviewed.headers["cache-control"] == "private, no-store"

    # Revalidar um perfil que foi ocultado deixa de servir a foto.
    await team_client.post(f"/api/v1/admin/equipe/{profile_id}/ocultar")
    gone = await team_client.get(path, headers={"If-None-Match": etag})
    assert gone.status_code == 404


async def test_deleting_profile_clears_its_audit_metadata_and_nothing_else(
    team_client: AsyncClient,
    fake_source: FakeFormSource,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    profile_id, _entry = await _import_and_publish(team_client, fake_source)
    await team_client.patch(
        f"/api/v1/admin/equipe/{profile_id}", json={"axioma_bio": "Texto que será editado."}
    )
    await team_client.put(
        f"/api/v1/admin/equipe/{profile_id}/fotos/livre",
        files={"file": ("retrato.png", _png_bytes(), "image/png")},
    )
    other = await team_client.post(
        "/api/v1/admin/equipe",
        json={
            "display_name": "Outra Pessoa",
            "section": "organizacao",
            "axioma_bio": "Texto de outra pessoa.",
            "consent_confirmed": True,
        },
    )
    other_id = other.json()["id"]

    # Registro de antes da correção, com o texto antigo e o novo dentro.
    async with db_session_factory() as session:
        session.add(
            AuditLog(
                actor_id=None,
                action="equipe.perfil_editado",
                target=profile_id,
                metadata_json={
                    "alteracoes": {"axioma_bio": {"de": "texto antigo", "para": "texto novo"}}
                },
            )
        )
        session.add(
            AuditLog(
                actor_id=None,
                action="admin.outra_coisa",
                target=profile_id,
                metadata_json={"manter": "sim"},
            )
        )
        await session.commit()

    def of_profile(entries: list[AuditLog], target: str, prefix: str = "equipe.") -> list[AuditLog]:
        return [e for e in entries if e.target == target and e.action.startswith(prefix)]

    before = await _audit_actions(db_session_factory)
    assert {e.action for e in of_profile(before, profile_id)} >= {
        "equipe.perfil_criado_pelo_formulario",
        "equipe.perfil_publicado",
        "equipe.perfil_editado",
        "equipe.foto_trocada",
    }
    assert all(e.metadata_json for e in of_profile(before, profile_id))

    deleted = await team_client.delete(f"/api/v1/admin/equipe/{profile_id}")
    assert deleted.status_code == 204

    after = await _audit_actions(db_session_factory)
    mine = of_profile(after, profile_id)
    assert len(mine) == len(of_profile(before, profile_id)) + 1  # + a própria exclusão
    assert all(e.metadata_json == {} for e in mine)
    assert any(e.action == "equipe.perfil_excluido" and e.actor_id for e in mine)
    assert "texto antigo" not in json.dumps([e.metadata_json for e in after])
    assert "ana-souza" not in json.dumps([e.metadata_json for e in after])

    # O que não é do perfil excluído continua inteiro.
    unrelated = of_profile(after, profile_id, prefix="admin.")
    assert [e.metadata_json for e in unrelated] == [{"manter": "sim"}]
    other_entries = of_profile(after, other_id)
    assert other_entries and other_entries[0].metadata_json["slug"] == "outra-pessoa"
    imports = [e for e in after if e.action == "equipe.importar_formulario"]
    assert imports and all(e.metadata_json["respostas_lidas"] == 1 for e in imports)


async def test_consent_requires_the_exact_affirmative_option(
    team_client: AsyncClient,
    fake_source: FakeFormSource,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    base = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)

    def answered(response_id: str, texts: list[str], minute: int) -> FormResponse:
        response = _response(
            response_id,
            email=f"{response_id}@impatech.edu.br",
            submitted_at=base + timedelta(minutes=minute),
        )
        response.answers[FORM_QUESTIONS["autorizacao"]] = FormAnswer(texts=texts)
        return response

    fake_source.responses = [
        answered("outro-texto", ["Autorizo só o meu nome"], 0),  # "Outro:" digitado
        answered("contraditoria", [CONSENT_OPTION, "Não autorizo"], 1),  # marcou as duas
        answered("truncada", ["Autorizo o Projeto Axioma"], 2),  # não é a opção inteira
        answered("exata", ["  autorizo o PROJETO axioma...  "], 3),  # só caixa e espaços
    ]
    await _login(team_client, UserRole.ADM)
    result = (await team_client.post("/api/v1/admin/equipe/importar")).json()
    assert result["skipped_without_consent"] == 3
    assert result["created_profiles"] == 1
    async with db_session_factory() as session:
        stored = (await session.execute(select(TeamProfileSubmission))).scalars().all()
        assert [item.response_id for item in stored] == ["exata"]


@pytest.mark.parametrize(
    "options",
    [
        pytest.param({}, id="sem-opcoes"),
        pytest.param({FORM_QUESTIONS["autorizacao"]: ["Não autorizo"]}, id="so-negativa"),
        pytest.param(
            {FORM_QUESTIONS["autorizacao"]: ["Autorizo tudo", "Autorizo só o nome", "Não"]},
            id="duas-afirmativas",
        ),
    ],
)
async def test_import_stops_when_consent_question_has_no_single_affirmative_option(
    team_client: AsyncClient,
    fake_source: FakeFormSource,
    db_session_factory: async_sessionmaker[AsyncSession],
    options: dict[str, list[str]],
) -> None:
    fake_source.options = options
    fake_source.responses = [_response()]
    await _login(team_client, UserRole.ADM)
    resp = await team_client.post("/api/v1/admin/equipe/importar")
    assert resp.status_code == 502
    assert FORM_QUESTIONS["autorizacao"] in resp.json()["detail"]
    async with db_session_factory() as session:
        assert (await session.execute(select(TeamProfile))).first() is None
        assert (await session.execute(select(TeamProfileSubmission))).first() is None


async def test_google_forms_source_reads_choice_options() -> None:
    class DummyCreds:
        valid = True
        token = "fake-token"

        def refresh(self, _request: object) -> None:
            return None

    form = {
        "items": [
            {
                "title": FORM_QUESTIONS["nome"],
                "questionItem": {"question": {"questionId": "q1", "textQuestion": {}}},
            },
            {
                "title": FORM_QUESTIONS["autorizacao"],
                "questionItem": {
                    "question": {
                        "questionId": "q9",
                        "choiceQuestion": {
                            "type": "RADIO",
                            "options": [
                                {"value": CONSENT_OPTION},
                                {"isOther": True},
                                {"value": "Não autorizo"},
                            ],
                        },
                    }
                },
            },
        ]
    }

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/responses"):
            return httpx.Response(200, json={})
        return httpx.Response(200, json=form)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        snapshot = await GoogleFormsSource("form-1", DummyCreds(), client=client).fetch_snapshot()

    assert snapshot.question_titles == [FORM_QUESTIONS["nome"], FORM_QUESTIONS["autorizacao"]]
    assert snapshot.question_options == {
        FORM_QUESTIONS["autorizacao"]: [CONSENT_OPTION, "Não autorizo"]
    }


async def test_import_processes_at_most_the_cap_and_leaves_the_rest_for_next_time(
    team_client: AsyncClient,
    fake_source: FakeFormSource,
    db_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(team_form_import, "MAX_NEW_RESPONSES_PER_IMPORT", 2)
    base = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
    fake_source.responses = [
        _response(
            f"resp-{index}",
            email=f"pessoa{index}@impatech.edu.br",
            submitted_at=base + timedelta(minutes=index),
        )
        for index in (2, 0, 1)
    ]
    await _login(team_client, UserRole.ADM)

    first = (await team_client.post("/api/v1/admin/equipe/importar")).json()
    assert first["responses_seen"] == 3
    assert first["new_submissions"] == 2
    assert first["created_profiles"] == 2
    async with db_session_factory() as session:
        stored = (await session.execute(select(TeamProfileSubmission))).scalars().all()
        # As mais antigas entram primeiro; a terceira continua só no formulário.
        assert sorted(item.response_id for item in stored) == ["resp-0", "resp-1"]

    audit = await _audit_actions(db_session_factory)
    first_import = next(e for e in audit if e.action == "equipe.importar_formulario")
    assert first_import.metadata_json["adiadas_pelo_limite"] == 1

    second = (await team_client.post("/api/v1/admin/equipe/importar")).json()
    assert second["skipped_duplicates"] == 2
    assert second["new_submissions"] == 1
    assert second["created_profiles"] == 1

    third = (await team_client.post("/api/v1/admin/equipe/importar")).json()
    assert third["skipped_duplicates"] == 3
    assert third["new_submissions"] == 0
