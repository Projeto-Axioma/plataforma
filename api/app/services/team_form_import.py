"""Importação das respostas do formulário "Perfil na página Equipe".

A fonte de dados é abstrata (TeamFormSource) para os testes e para trocar o Google
Forms por outra origem no futuro. A importação só cria envios e perfis pendentes;
publicar continua sendo uma ação de um ADM.
"""

import asyncio
import re
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol
from urllib.parse import quote
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.base import utc_now
from app.models.team import (
    TeamPhotoKind,
    TeamProfile,
    TeamProfileStatus,
    TeamProfileSubmission,
)
from app.services.audit import record_audit
from app.services.team_photos import (
    MAX_INPUT_BYTES,
    MAX_INPUT_MB,
    PhotoError,
    ProcessedPhoto,
    process_photo,
)
from app.services.team_profiles import (
    MAX_BIO,
    MAX_NAME,
    apply_answers,
    build_headline,
    clean_multiline,
    clean_text,
    fold,
    normalize_periods,
    normalize_roles,
    normalize_url,
    set_photo,
    suggest_section,
    unique_slug,
)

# Título de cada pergunta no formulário. Mudou o título no Forms, mude aqui também.
FORM_QUESTIONS: dict[str, str] = {
    "nome": "Nome para o site",
    "ainda_na_equipe": "Você ainda faz parte da equipe do Axioma?",
    "funcoes": "Funções no Axioma",
    "periodos": "Períodos em que participou",
    "bio_axioma": "O que você fez ou faz no Axioma",
    "bio_atual": "O que você faz hoje, além do Axioma",
    "portfolio": "Link de portfólio ou página pessoal",
    "foto_institucional": "Foto de perfil do IMPA Tech",
    "foto_livre": "Outra foto sua",
    "autorizacao": "Autorização de uso",
}
OPTIONAL_QUESTIONS = {"portfolio", "foto_livre"}

# Cada resposta nova gera até duas fotos baixadas do Drive e tratadas, tudo dentro de uma
# requisição. O que passar do teto fica para a importação seguinte: as respostas não
# guardadas continuam no formulário e entram na próxima vez, da mais antiga para a mais nova.
MAX_NEW_RESPONSES_PER_IMPORT = 50

GOOGLE_SCOPES = [
    "https://www.googleapis.com/auth/forms.body.readonly",
    "https://www.googleapis.com/auth/forms.responses.readonly",
    "https://www.googleapis.com/auth/drive.readonly",
]


class TeamFormError(RuntimeError):
    """Falha ao falar com o formulário ou ao ler as respostas."""


class TeamFormNotConfigured(TeamFormError):
    """A API não tem o ID do formulário ou a credencial do Google."""


@dataclass(frozen=True)
class FormAnswer:
    texts: list[str] = field(default_factory=list)
    file_ids: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class FormResponse:
    response_id: str
    submitted_at: datetime
    respondent_email: str | None
    answers: dict[str, FormAnswer]


@dataclass(frozen=True)
class FormSnapshot:
    question_titles: list[str]
    responses: list[FormResponse]
    # Título da pergunta -> opções de resposta, nas perguntas de múltipla escolha.
    question_options: dict[str, list[str]] = field(default_factory=dict)


class TeamFormSource(Protocol):
    async def fetch_snapshot(self) -> FormSnapshot: ...

    async def download_file(self, file_id: str) -> bytes: ...


@dataclass
class ImportSummary:
    responses_seen: int = 0
    new_submissions: int = 0
    created_profiles: int = 0
    pending_updates: int = 0
    skipped_duplicates: int = 0
    skipped_without_consent: int = 0
    # Respostas novas que o teto por importação deixou para a próxima vez. Por enquanto só
    # a auditoria mostra este número: o esquema da resposta da rota ainda não o expõe.
    deferred_responses: int = 0
    photo_errors: list[str] = field(default_factory=list)


def as_utc(value: datetime) -> datetime:
    """Normaliza datetimes ingênuos (SQLite) e com fuso (Postgres) para comparação."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _safe_google_id(raw_id: str, label: str) -> str:
    cleaned = raw_id.strip()
    if not cleaned:
        raise TeamFormError(f"{label} está vazio.")
    return quote(cleaned, safe="")


def _parse_time(value: str) -> datetime:
    # O Google manda até nanossegundos; o datetime guarda até microssegundos.
    trimmed = re.sub(r"(\.\d{6})\d+", r"\1", value.strip())
    return datetime.fromisoformat(trimmed.replace("Z", "+00:00"))


def _is_negative_option(option: str) -> bool:
    return fold(option).startswith("nao")


def resolve_consent_option(snapshot: FormSnapshot) -> str:
    """Devolve o texto da única opção afirmativa da pergunta de autorização do formulário.

    O texto vem do próprio formulário, então não há texto fixo no código para ficar
    desatualizado. Se a pergunta não mostra as opções ou tem mais de uma afirmativa
    (por exemplo, "Autorizo tudo" e "Autorizo só o nome"), a importação para: aceitar
    qualquer uma como autorização completa seria adivinhar.
    """
    wanted = fold(FORM_QUESTIONS["autorizacao"])
    options = next(
        (opts for title, opts in snapshot.question_options.items() if fold(title) == wanted),
        [],
    )
    affirmative = [
        option for option in options if option.strip() and not _is_negative_option(option)
    ]
    if len(affirmative) != 1:
        title = FORM_QUESTIONS["autorizacao"]
        raise TeamFormError(
            f'A pergunta "{title}" precisa ser de múltipla escolha e ter uma única opção '
            f'afirmativa (que não comece com "Não"); encontrei {len(affirmative)}. '
            "Ajuste o formulário e importe de novo."
        )
    return affirmative[0]


def _has_consent(texts: list[str], consent_option: str) -> bool:
    """Autorização só vale se a pessoa marcou exatamente a opção afirmativa e mais nada.

    Texto livre ("Outro"), variações como "Autorizo só o nome" e a marcação de
    "Autorizo" junto com "Não autorizo" não valem. A comparação ignora só maiúsculas,
    acentos e espaços repetidos.
    """
    cleaned = [fold(text) for text in texts if text.strip()]
    return cleaned == [fold(consent_option)]


class GoogleFormsSource:
    """Lê o formulário pela Forms API e baixa as fotos pela Drive API."""

    FORMS_API = "https://forms.googleapis.com/v1/forms"
    DRIVE_API = "https://www.googleapis.com/drive/v3/files"

    def __init__(
        self,
        form_id: str,
        credentials: Any,
        *,
        timeout: float = 30.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        cleaned = form_id.strip()
        if not cleaned:
            raise TeamFormNotConfigured(
                "A importação do formulário está desligada: falta TEAM_FORM_ID na API."
            )
        self.form_id = cleaned
        self._credentials = credentials
        self._timeout = timeout
        self._client = client

    @classmethod
    def from_settings(
        cls,
        settings: Settings,
        *,
        client: httpx.AsyncClient | None = None,
    ) -> "GoogleFormsSource":
        if not settings.team_form_id or not settings.team_form_id.strip():
            raise TeamFormNotConfigured(
                "A importação do formulário está desligada: falta TEAM_FORM_ID na API."
            )
        import google.auth
        from google.auth.exceptions import DefaultCredentialsError
        from google.oauth2 import service_account

        # A mesma conta de serviço da sincronização com o Google Sheets.
        info = settings.load_service_account_info()
        if info is not None:
            try:
                credentials = service_account.Credentials.from_service_account_info(
                    info, scopes=GOOGLE_SCOPES
                )
            except (ValueError, KeyError) as exc:
                raise TeamFormNotConfigured(
                    "A chave da conta de serviço do Google não é válida."
                ) from exc
        elif settings.google_service_account_json or settings.google_service_account_json_b64:
            raise TeamFormNotConfigured(
                "GOOGLE_SERVICE_ACCOUNT_JSON_B64 (ou GOOGLE_SERVICE_ACCOUNT_JSON) não contém"
                " a chave JSON de uma conta de serviço."
            )
        else:
            try:
                credentials, _project = google.auth.default(scopes=GOOGLE_SCOPES)
            except DefaultCredentialsError as exc:
                raise TeamFormNotConfigured(
                    "A API não tem credencial do Google: defina GOOGLE_SERVICE_ACCOUNT_JSON_B64."
                ) from exc
        return cls(settings.team_form_id, credentials, client=client)

    @asynccontextmanager
    async def _http_client(self) -> AsyncIterator[httpx.AsyncClient]:
        if self._client is not None:
            yield self._client
            return
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            yield client

    async def _auth_headers(self) -> dict[str, str]:
        from google.auth.transport.requests import Request as GoogleAuthRequest

        if not self._credentials.valid:
            try:
                await asyncio.to_thread(self._credentials.refresh, GoogleAuthRequest())
            except Exception as exc:
                raise TeamFormError(
                    "Não foi possível autenticar a conta de serviço no Google."
                ) from exc
        token = getattr(self._credentials, "token", None)
        if not token:
            raise TeamFormError("A conta de serviço não obteve token de acesso no Google.")
        return {"Authorization": f"Bearer {token}"}

    async def _get_json(
        self,
        client: httpx.AsyncClient,
        url: str,
        params: dict[str, str | int] | None = None,
    ) -> dict[str, Any]:
        headers = await self._auth_headers()
        try:
            response = await client.get(url, headers=headers, params=params)
        except httpx.HTTPError as exc:
            raise TeamFormError("Falha de rede ao consultar o Google Forms.") from exc
        if response.status_code in {403, 404}:
            raise TeamFormError(
                "A conta de serviço não acessa o formulário. Compartilhe o formulário "
                "com o e-mail dela como editora e confira TEAM_FORM_ID."
            )
        if response.status_code >= 400:
            raise TeamFormError(f"O Google Forms respondeu com erro {response.status_code}.")
        try:
            data = response.json()
        except ValueError as exc:
            raise TeamFormError("O Google Forms devolveu uma resposta inválida.") from exc
        if not isinstance(data, dict):
            raise TeamFormError("O Google Forms devolveu uma resposta inesperada.")
        return data

    def _parse_responses_page(
        self,
        data: dict[str, Any],
        titles_by_id: dict[str, str],
    ) -> list[FormResponse]:
        parsed: list[FormResponse] = []
        for raw in data.get("responses", []):
            answers: dict[str, FormAnswer] = {}
            for question_id, answer in raw.get("answers", {}).items():
                title = titles_by_id.get(question_id, question_id)
                texts = [
                    str(item.get("value", ""))
                    for item in answer.get("textAnswers", {}).get("answers", [])
                ]
                file_ids = [
                    str(item["fileId"])
                    for item in answer.get("fileUploadAnswers", {}).get("answers", [])
                    if item.get("fileId")
                ]
                answers[title] = FormAnswer(texts=texts, file_ids=file_ids)
            submitted = raw.get("lastSubmittedTime") or raw.get("createTime")
            if not submitted:
                raise TeamFormError("Resposta do Google Forms veio sem data de envio.")
            parsed.append(
                FormResponse(
                    response_id=str(raw["responseId"]),
                    submitted_at=_parse_time(str(submitted)),
                    respondent_email=raw.get("respondentEmail"),
                    answers=answers,
                )
            )
        return parsed

    async def fetch_snapshot(self) -> FormSnapshot:
        safe_form_id = _safe_google_id(self.form_id, "TEAM_FORM_ID")
        async with self._http_client() as client:
            form = await self._get_json(client, f"{self.FORMS_API}/{safe_form_id}")
            try:
                titles_by_id: dict[str, str] = {}
                options_by_title: dict[str, list[str]] = {}
                for item in form.get("items", []):
                    question = item.get("questionItem", {}).get("question")
                    if question and question.get("questionId"):
                        title = item.get("title", "")
                        titles_by_id[question["questionId"]] = title
                        choice = question.get("choiceQuestion")
                        if choice:
                            options_by_title[title] = [
                                str(option["value"])
                                for option in choice.get("options", [])
                                if option.get("value")
                            ]

                responses: list[FormResponse] = []
                page_token: str | None = None
                while True:
                    params: dict[str, str | int] = {"pageSize": 5000}
                    if page_token:
                        params["pageToken"] = page_token
                    data = await self._get_json(
                        client, f"{self.FORMS_API}/{safe_form_id}/responses", params
                    )
                    responses.extend(self._parse_responses_page(data, titles_by_id))
                    page_token = data.get("nextPageToken")
                    if not page_token:
                        break
            except TeamFormError:
                raise
            except (AttributeError, KeyError, TypeError, ValueError) as exc:
                raise TeamFormError("Resposta inesperada do Google Forms.") from exc
        return FormSnapshot(
            question_titles=list(titles_by_id.values()),
            responses=responses,
            question_options=options_by_title,
        )

    async def download_file(self, file_id: str) -> bytes:
        safe_file_id = _safe_google_id(file_id, "ID do arquivo")
        headers = await self._auth_headers()
        async with self._http_client() as client:
            try:
                async with client.stream(
                    "GET",
                    f"{self.DRIVE_API}/{safe_file_id}",
                    params={"alt": "media", "supportsAllDrives": "true"},
                    headers=headers,
                ) as response:
                    if response.status_code != 200:
                        raise TeamFormError(
                            f"O Drive não entregou a foto (erro {response.status_code}). "
                            "Compartilhe a pasta de uploads do formulário com a conta de serviço."
                        )
                    chunks: list[bytes] = []
                    total = 0
                    async for chunk in response.aiter_bytes():
                        total += len(chunk)
                        if total > MAX_INPUT_BYTES:
                            raise TeamFormError(f"A foto passa de {MAX_INPUT_MB} MB.")
                        chunks.append(chunk)
            except TeamFormError:
                raise
            except httpx.HTTPError as exc:
                raise TeamFormError("Falha de rede ao baixar a foto no Google Drive.") from exc
        return b"".join(chunks)


def missing_questions(question_titles: Sequence[str]) -> list[str]:
    available = {fold(title) for title in question_titles}
    return [
        title
        for key, title in FORM_QUESTIONS.items()
        if key not in OPTIONAL_QUESTIONS and fold(title) not in available
    ]


def normalize_answers(
    response: FormResponse, consent_option: str
) -> tuple[dict[str, Any], dict[str, str | None]]:
    """Converte uma resposta em campos do perfil e devolve também os IDs das fotos."""
    by_title = {fold(title): answer for title, answer in response.answers.items()}

    def answer(key: str) -> FormAnswer:
        return by_title.get(fold(FORM_QUESTIONS[key]), FormAnswer())

    def first_text(key: str) -> str:
        texts = answer(key).texts
        return texts[0] if texts else ""

    raw_roles = answer("funcoes").texts
    raw_portfolio = first_text("portfolio").strip()
    still_answer = fold(first_text("ainda_na_equipe"))
    answers: dict[str, Any] = {
        "nome": clean_text(first_text("nome"), MAX_NAME),
        "ainda_na_equipe": not still_answer.startswith("nao"),
        "funcoes": normalize_roles(raw_roles),
        "funcoes_respondidas": raw_roles,
        "periodos": normalize_periods(answer("periodos").texts),
        "bio_axioma": clean_multiline(first_text("bio_axioma"), MAX_BIO),
        "bio_atual": clean_multiline(first_text("bio_atual"), MAX_BIO),
        "portfolio": normalize_url(raw_portfolio),
        "portfolio_informado": raw_portfolio or None,
        "autorizacao": _has_consent(answer("autorizacao").texts, consent_option),
    }
    photos = {
        "institucional": next(iter(answer("foto_institucional").file_ids), None),
        "livre": next(iter(answer("foto_livre").file_ids), None),
    }
    return answers, photos


async def download_submission_photos(
    targets: Sequence[tuple[TeamPhotoKind, str | None]],
    source: TeamFormSource,
) -> tuple[list[tuple[TeamPhotoKind, str, ProcessedPhoto]], list[tuple[TeamPhotoKind, str]]]:
    """Baixa e trata fotos em thread dedicada, fora de transações de banco."""
    downloaded: list[tuple[TeamPhotoKind, str, ProcessedPhoto]] = []
    errors: list[tuple[TeamPhotoKind, str]] = []
    for kind, file_id in targets:
        if not file_id:
            continue
        try:
            raw = await source.download_file(file_id)
            processed = await asyncio.to_thread(process_photo, raw)
            downloaded.append((kind, file_id, processed))
        except (PhotoError, TeamFormError) as exc:
            errors.append((kind, str(exc)))
    return downloaded, errors


async def store_photo_from_source(
    profile: TeamProfile,
    kind: TeamPhotoKind,
    file_id: str,
    source: TeamFormSource,
) -> None:
    raw = await source.download_file(file_id)
    processed = await asyncio.to_thread(process_photo, raw)
    set_photo(profile, kind, processed, source_file_id=file_id)


@dataclass
class _StagedNewProfile:
    response: FormResponse
    email: str | None
    answers: dict[str, Any]
    photo_ids: dict[str, str | None]
    photos: list[tuple[TeamPhotoKind, str, ProcessedPhoto]]


@dataclass
class _StagedUpdate:
    response: FormResponse
    email: str
    answers: dict[str, Any]
    photo_ids: dict[str, str | None]
    existing_profile_id: UUID | None


async def import_form_responses(
    db: AsyncSession,
    source: TeamFormSource,
    *,
    actor_id: UUID | None,
    max_new_responses: int | None = None,
) -> ImportSummary:
    limit = MAX_NEW_RESPONSES_PER_IMPORT if max_new_responses is None else max_new_responses
    snapshot = await source.fetch_snapshot()
    missing = missing_questions(snapshot.question_titles)
    if missing:
        raise TeamFormError(
            "O formulário não tem estas perguntas (o título mudou?): " + "; ".join(missing)
        )
    consent_option = resolve_consent_option(snapshot)

    existing_sub_rows = await db.execute(
        select(TeamProfileSubmission.response_id, TeamProfileSubmission.submitted_at)
    )
    seen_keys = {(resp_id, as_utc(submitted)) for resp_id, submitted in existing_sub_rows.all()}

    existing_prof_rows = await db.execute(
        select(TeamProfile.contact_email, TeamProfile.id).where(
            TeamProfile.contact_email.is_not(None)
        )
    )
    existing_profile_ids = {
        email: profile_id for email, profile_id in existing_prof_rows.all() if email
    }
    # Encerra a leitura antes dos downloads do Drive para não segurar transação aberta.
    if not (db.new or db.dirty or db.deleted):
        await db.rollback()

    summary = ImportSummary(responses_seen=len(snapshot.responses))
    staged_new: list[_StagedNewProfile] = []
    staged_updates: list[_StagedUpdate] = []
    new_emails_in_batch: set[str] = set()

    for response in sorted(snapshot.responses, key=lambda item: as_utc(item.submitted_at)):
        key = (response.response_id, as_utc(response.submitted_at))
        if key in seen_keys:
            summary.skipped_duplicates += 1
            continue
        if summary.new_submissions >= limit:
            # Não guarda nada: a resposta continua no formulário para a próxima importação.
            summary.deferred_responses += 1
            continue
        seen_keys.add(key)

        answers, photo_ids = normalize_answers(response, consent_option)
        if not answers["autorizacao"] or not answers["nome"]:
            # Sem autorização nada é guardado.
            summary.skipped_without_consent += 1
            continue

        email = (response.respondent_email or "").strip().lower() or None
        summary.new_submissions += 1

        if email and (email in existing_profile_ids or email in new_emails_in_batch):
            staged_updates.append(
                _StagedUpdate(
                    response=response,
                    email=email,
                    answers=answers,
                    photo_ids=photo_ids,
                    existing_profile_id=existing_profile_ids.get(email),
                )
            )
            summary.pending_updates += 1
            continue

        downloaded, photo_errors = await download_submission_photos(
            (
                (TeamPhotoKind.INSTITUCIONAL, photo_ids["institucional"]),
                (TeamPhotoKind.LIVRE, photo_ids["livre"]),
            ),
            source,
        )
        for kind, message in photo_errors:
            summary.photo_errors.append(f"{answers['nome']} ({kind.value}): {message}")

        staged_new.append(
            _StagedNewProfile(
                response=response,
                email=email,
                answers=answers,
                photo_ids=photo_ids,
                photos=downloaded,
            )
        )
        if email:
            new_emails_in_batch.add(email)
        summary.created_profiles += 1

    created_by_email: dict[str, TeamProfile] = {}
    for item in staged_new:
        profile = TeamProfile(
            slug=await unique_slug(db, item.answers["nome"]),
            display_name=item.answers["nome"],
            contact_email=item.email,
            section=suggest_section(item.answers["ainda_na_equipe"], item.answers["funcoes"]),
            headline=build_headline(item.answers["funcoes"], item.answers["periodos"]),
            status=TeamProfileStatus.PENDENTE,
            consent_at=item.response.submitted_at,
            display_order=100,
            photos=[],
        )
        apply_answers(profile, item.answers)
        for kind, file_id, processed in item.photos:
            set_photo(profile, kind, processed, source_file_id=file_id)

        submission = TeamProfileSubmission(
            source="google_forms",
            response_id=item.response.response_id,
            submitted_at=item.response.submitted_at,
            respondent_email=item.email,
            answers_json=item.answers,
            photo_institutional_file_id=item.photo_ids["institucional"],
            photo_casual_file_id=item.photo_ids["livre"],
            profile=profile,
            applied_at=utc_now(),
        )
        db.add(profile)
        db.add(submission)
        await db.flush()
        if item.email:
            created_by_email[item.email] = profile
        await record_audit(
            db,
            actor_id=actor_id,
            channel="sync",
            action="equipe.perfil_criado_pelo_formulario",
            target=str(profile.id),
            metadata={"slug": profile.slug, "secao": profile.section.value},
        )

    for item in staged_updates:
        profile_id = item.existing_profile_id or created_by_email[item.email].id
        db.add(
            TeamProfileSubmission(
                profile_id=profile_id,
                source="google_forms",
                response_id=item.response.response_id,
                submitted_at=item.response.submitted_at,
                respondent_email=item.email,
                answers_json=item.answers,
                photo_institutional_file_id=item.photo_ids["institucional"],
                photo_casual_file_id=item.photo_ids["livre"],
            )
        )

    await record_audit(
        db,
        actor_id=actor_id,
        channel="sync",
        action="equipe.importar_formulario",
        target="formulario_perfis_equipe",
        metadata={
            "respostas_lidas": summary.responses_seen,
            "envios_novos": summary.new_submissions,
            "perfis_criados": summary.created_profiles,
            "atualizacoes_pendentes": summary.pending_updates,
            "ignoradas_repetidas": summary.skipped_duplicates,
            "ignoradas_sem_autorizacao": summary.skipped_without_consent,
            "adiadas_pelo_limite": summary.deferred_responses,
            "fotos_com_erro": len(summary.photo_errors),
        },
    )
    return summary
