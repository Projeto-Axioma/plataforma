from collections.abc import AsyncGenerator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from io import BytesIO

import pytest
from httpx import ASGITransport, AsyncClient
from PIL import ExifTags, Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.v1.team import get_optional_team_form_source, get_team_form_source
from app.core.config import Settings
from app.db.session import get_db
from app.main import create_app
from app.models.audit import AuditLog
from app.models.team import TeamProfile, TeamProfileSubmission, TeamSection
from app.models.user import UserRole
from app.services.seed import ensure_initial_data
from app.services.team_form_import import (
    FORM_QUESTIONS,
    FormAnswer,
    FormResponse,
    FormSnapshot,
    TeamFormError,
)
from app.services.team_photos import PhotoError, process_photo
from app.services.team_profiles import (
    build_headline,
    normalize_periods,
    normalize_roles,
    normalize_url,
    suggest_section,
)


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
        answers[titles["autorizacao"]] = FormAnswer(texts=["Autorizo o Projeto Axioma..."])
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

    async def fetch_snapshot(self) -> FormSnapshot:
        return FormSnapshot(question_titles=self.titles, responses=list(self.responses))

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
    assert entry["photo_casual_path"] is None

    photo_path = entry["photo_institutional_path"]
    photo = await team_client.get(photo_path)
    assert photo.status_code == 200
    assert photo.headers["cache-control"].startswith("public")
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
    assert edit_entry.metadata_json["alteracoes"]["headline"] == {
        "de": "Minicursos · 2025.2 a 2026.2",
        "para": "Professora de Probabilidade · 2026.1 e 2026.2",
    }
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
    assert removal.metadata_json == {"slug": "profa-cilene-rodrigues"}
