"""Importação das respostas do formulário "Perfil na página Equipe".

A fonte de dados é abstrata (TeamFormSource) para os testes e para trocar o Google
Forms por outra origem no futuro. A importação só cria envios e perfis pendentes;
publicar continua sendo uma ação de um ADM.
"""

import asyncio
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings
from app.models.base import utc_now
from app.models.team import (
    TeamPhotoKind,
    TeamProfile,
    TeamProfileStatus,
    TeamProfileSubmission,
)
from app.services.audit import record_audit
from app.services.team_photos import MAX_INPUT_BYTES, PhotoError, process_photo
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
    photo_errors: list[str] = field(default_factory=list)


def _parse_time(value: str) -> datetime:
    # O Google manda até nanossegundos; o datetime guarda até microssegundos.
    trimmed = re.sub(r"(\.\d{6})\d+", r"\1", value.strip())
    return datetime.fromisoformat(trimmed.replace("Z", "+00:00"))


class GoogleFormsSource:
    """Lê o formulário pela Forms API e baixa as fotos pela Drive API."""

    FORMS_API = "https://forms.googleapis.com/v1/forms"
    DRIVE_API = "https://www.googleapis.com/drive/v3/files"

    def __init__(self, form_id: str, credentials: Any, *, timeout: float = 30.0) -> None:
        self.form_id = form_id
        self._credentials = credentials
        self._timeout = timeout

    @classmethod
    def from_settings(cls, settings: Settings) -> "GoogleFormsSource":
        if not settings.team_form_id:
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
        return cls(settings.team_form_id, credentials)

    async def _auth_headers(self) -> dict[str, str]:
        from google.auth.transport.requests import Request as GoogleAuthRequest

        if not self._credentials.valid:
            await asyncio.to_thread(self._credentials.refresh, GoogleAuthRequest())
        return {"Authorization": f"Bearer {self._credentials.token}"}

    async def _get_json(
        self,
        client: httpx.AsyncClient,
        url: str,
        params: dict[str, str | int] | None = None,
    ) -> dict[str, Any]:
        response = await client.get(url, headers=await self._auth_headers(), params=params)
        if response.status_code in {403, 404}:
            raise TeamFormError(
                "A conta de serviço não acessa o formulário. Compartilhe o formulário "
                "com o e-mail dela como editora e confira TEAM_FORM_ID."
            )
        if response.status_code >= 400:
            raise TeamFormError(f"O Google Forms respondeu com erro {response.status_code}.")
        return response.json()

    async def fetch_snapshot(self) -> FormSnapshot:
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            form = await self._get_json(client, f"{self.FORMS_API}/{self.form_id}")
            titles_by_id: dict[str, str] = {}
            for item in form.get("items", []):
                question = item.get("questionItem", {}).get("question")
                if question and question.get("questionId"):
                    titles_by_id[question["questionId"]] = item.get("title", "")

            responses: list[FormResponse] = []
            page_token: str | None = None
            while True:
                params: dict[str, str | int] = {"pageSize": 5000}
                if page_token:
                    params["pageToken"] = page_token
                data = await self._get_json(
                    client, f"{self.FORMS_API}/{self.form_id}/responses", params
                )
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
                    responses.append(
                        FormResponse(
                            response_id=str(raw["responseId"]),
                            submitted_at=_parse_time(str(submitted)),
                            respondent_email=raw.get("respondentEmail"),
                            answers=answers,
                        )
                    )
                page_token = data.get("nextPageToken")
                if not page_token:
                    break
        return FormSnapshot(question_titles=list(titles_by_id.values()), responses=responses)

    async def download_file(self, file_id: str) -> bytes:
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            async with client.stream(
                "GET",
                f"{self.DRIVE_API}/{file_id}",
                params={"alt": "media", "supportsAllDrives": "true"},
                headers=await self._auth_headers(),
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
                        raise TeamFormError("A foto passa de 10 MB.")
                    chunks.append(chunk)
        return b"".join(chunks)


def missing_questions(question_titles: Sequence[str]) -> list[str]:
    available = {fold(title) for title in question_titles}
    return [
        title
        for key, title in FORM_QUESTIONS.items()
        if key not in OPTIONAL_QUESTIONS and fold(title) not in available
    ]


def normalize_answers(response: FormResponse) -> tuple[dict[str, Any], dict[str, str | None]]:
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
        "autorizacao": any(text.strip() for text in answer("autorizacao").texts),
    }
    photos = {
        "institucional": next(iter(answer("foto_institucional").file_ids), None),
        "livre": next(iter(answer("foto_livre").file_ids), None),
    }
    return answers, photos


async def store_photo_from_source(
    profile: TeamProfile,
    kind: TeamPhotoKind,
    file_id: str,
    source: TeamFormSource,
) -> None:
    raw = await source.download_file(file_id)
    processed = process_photo(raw)
    set_photo(profile, kind, processed, source_file_id=file_id)


async def import_form_responses(
    db: AsyncSession,
    source: TeamFormSource,
    *,
    actor_id: UUID | None,
) -> ImportSummary:
    snapshot = await source.fetch_snapshot()
    missing = missing_questions(snapshot.question_titles)
    if missing:
        raise TeamFormError(
            "O formulário não tem estas perguntas (o título mudou?): " + "; ".join(missing)
        )

    summary = ImportSummary(responses_seen=len(snapshot.responses))
    for response in sorted(snapshot.responses, key=lambda item: item.submitted_at):
        duplicate = await db.execute(
            select(TeamProfileSubmission.id).where(
                TeamProfileSubmission.response_id == response.response_id,
                TeamProfileSubmission.submitted_at == response.submitted_at,
            )
        )
        if duplicate.first() is not None:
            summary.skipped_duplicates += 1
            continue

        answers, photo_ids = normalize_answers(response)
        if not answers["autorizacao"] or not answers["nome"]:
            # Sem autorização nada é guardado.
            summary.skipped_without_consent += 1
            continue

        email = (response.respondent_email or "").strip().lower() or None
        profile: TeamProfile | None = None
        if email:
            result = await db.execute(
                select(TeamProfile)
                .options(selectinload(TeamProfile.photos))
                .where(TeamProfile.contact_email == email)
            )
            profile = result.scalar_one_or_none()

        submission = TeamProfileSubmission(
            source="google_forms",
            response_id=response.response_id,
            submitted_at=response.submitted_at,
            respondent_email=email,
            answers_json=answers,
            photo_institutional_file_id=photo_ids["institucional"],
            photo_casual_file_id=photo_ids["livre"],
        )
        summary.new_submissions += 1

        if profile is not None:
            # Perfil já existe: o envio novo espera um ADM aplicar.
            submission.profile_id = profile.id
            db.add(submission)
            summary.pending_updates += 1
            continue

        profile = TeamProfile(
            slug=await unique_slug(db, answers["nome"]),
            display_name=answers["nome"],
            contact_email=email,
            section=suggest_section(answers["ainda_na_equipe"], answers["funcoes"]),
            headline=build_headline(answers["funcoes"], answers["periodos"]),
            status=TeamProfileStatus.PENDENTE,
            consent_at=response.submitted_at,
            display_order=100,
            photos=[],
        )
        apply_answers(profile, answers)
        for kind, file_id in (
            (TeamPhotoKind.INSTITUCIONAL, photo_ids["institucional"]),
            (TeamPhotoKind.LIVRE, photo_ids["livre"]),
        ):
            if not file_id:
                continue
            try:
                await store_photo_from_source(profile, kind, file_id, source)
            except (PhotoError, TeamFormError) as exc:
                summary.photo_errors.append(f"{profile.display_name} ({kind.value}): {exc}")

        submission.profile = profile
        submission.applied_at = utc_now()
        db.add(profile)
        db.add(submission)
        await db.flush()
        summary.created_profiles += 1
        await record_audit(
            db,
            actor_id=actor_id,
            channel="sync",
            action="equipe.perfil_criado_pelo_formulario",
            target=str(profile.id),
            metadata={"slug": profile.slug, "secao": profile.section.value},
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
            "fotos_com_erro": len(summary.photo_errors),
        },
    )
    return summary
