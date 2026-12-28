"""Segurança da matrícula: validação dos arquivos, reenvio, auditoria e visão reduzida.

Cobre os achados AUZ-01, AUZ-08, UPL-01 e UPL-02 (complementos) e EXM-06 (envio de
documentos) da auditoria de segurança.
"""

import base64
import io
import json
import zlib
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from PIL import Image
from PIL.PngImagePlugin import PngInfo
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

import app.services.storage as storage_module
from app.api.v1 import enrollments as enrollments_module
from app.core.config import Settings
from app.models.audit import AuditLog
from app.models.selection import Application, ApplicationStatus
from app.models.user import UserRole
from app.services.storage import find_unsafe_pdf_feature
from tests.application_payload import HOME_AND_SATURDAYS
from tests.sql_locks import capture_selects, locked_selects

PASSWORD = "senha-candidato-123"
SIMPLE_PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"
DOC_TYPES = ("identidade", "comprovante_escolar", "termo_aceite")


# ----------------------------------------------------------------------------
# Arquivos de teste
# ----------------------------------------------------------------------------


def _jpeg(
    size: tuple[int, int] = (20, 10),
    *,
    orientation: int | None = None,
    comment: bytes | None = None,
    trailer: bytes = b"",
) -> bytes:
    image = Image.new("RGB", size, (200, 30, 30))
    exif = Image.Exif()
    exif[0x010F] = "Aparelho Secreto"  # fabricante
    exif[0x013B] = "Fulana de Tal"  # autor
    if orientation is not None:
        exif[0x0112] = orientation
    output = io.BytesIO()
    image.save(output, format="JPEG", exif=exif, comment=comment)
    return output.getvalue() + trailer


def _png(
    size: tuple[int, int] = (8, 8),
    *,
    mode: str = "RGB",
    text: str | None = None,
    trailer: bytes = b"",
) -> bytes:
    image = Image.new(mode, size)
    info = PngInfo()
    if text is not None:
        info.add_text("Author", text)
    output = io.BytesIO()
    image.save(output, format="PNG", pnginfo=info)
    return output.getvalue() + trailer


def _pdf(extra_catalog: bytes = b"") -> bytes:
    return b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog " + extra_catalog + b" >>\nendobj\n%%EOF\n"


def _pdf_with_stream(content: bytes, dictionary: bytes = b"") -> bytes:
    compressed = zlib.compress(content)
    return (
        b"%PDF-1.5\n4 0 obj\n<< "
        + dictionary
        + b"/Filter /FlateDecode /Length "
        + str(len(compressed)).encode()
        + b" >>\nstream\n"
        + compressed
        + b"\nendstream\nendobj\n%%EOF\n"
    )


# ----------------------------------------------------------------------------
# Fluxo da matrícula
# ----------------------------------------------------------------------------


async def _dev_login(client: AsyncClient, role: UserRole) -> None:
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text


async def _login(client: AsyncClient, email: str) -> None:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert resp.status_code == 200, resp.text


async def _convocar(
    client: AsyncClient, email: str, name: str, *, minor: bool = False
) -> str:
    """Cria a conta, inscreve no minicurso e convoca como ADM. Termina logado como ADM."""
    register = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": name, "password": PASSWORD},
    )
    assert register.status_code == 201, register.text
    await _login(client, email)

    course = next(
        c
        for c in (await client.get("/api/v1/selection/current")).json()["courses"]
        if c["modality"] == "minicurso"
    )
    payload: dict[str, object] = {
        "modality": "minicurso",
        "is_returning_student": False,
        "school_name": "Colégio Exemplo Reservado",
        **HOME_AND_SATURDAYS,
        "school_type": "publica",
        "grade_level": "2_em",
        "birth_date": "2012-03-15" if minor else "2006-07-07",
        "accepts_regulation": True,
        "guardian_consent": minor,
    }
    if minor:
        payload["grade_level"] = "1_em"
        payload["guardian_name"] = "Responsável Reservado"
        payload["guardian_email"] = "responsavel.reservado@exemplo.org"
    created = await client.post("/api/v1/selection/applications", json=payload)
    assert created.status_code == 201, created.text
    application_id = created.json()["id"]

    await _dev_login(client, UserRole.ADM)
    convoked = await client.patch(
        f"/api/v1/admin/selection/applications/{application_id}",
        json={
            "status": "convocado",
            "assigned_course_id": course["id"],
            "admin_notes": "NOTA INTERNA: não mostrar ao revisor",
        },
    )
    assert convoked.status_code == 200, convoked.text
    # A convocação só vale para o candidato depois da publicação do resultado.
    edition_id = (await client.get("/api/v1/selection/current")).json()["edition"]["id"]
    published = await client.post(
        f"/api/v1/admin/selection/editions/{edition_id}/results", json={"published": True}
    )
    assert published.status_code == 200, published.text
    return application_id


async def _upload(
    client: AsyncClient,
    doc_type: str,
    content: bytes,
    *,
    name: str = "documento.pdf",
    mime: str = "application/pdf",
):
    return await client.post(
        "/api/v1/enrollments/me/documents",
        data={"doc_type": doc_type},
        files={"file": (name, content, mime)},
    )


async def _review(client: AsyncClient, doc_id: str, review_status: str, note: str | None = None):
    body: dict[str, str] = {"review_status": review_status}
    if note:
        body["review_note"] = note
    return await client.patch(f"/api/v1/admin/enrollments/documents/{doc_id}", json=body)


def _queue_item(listing: dict, name: str) -> dict:
    """Item da fila de um candidato. A semente de desenvolvimento já traz um aluno na fila."""
    return next(i for i in listing["items"] if i["application"]["user_name"] == name)


def _stored_files(settings: Settings) -> list[Path]:
    return sorted((Path(settings.upload_dir) / "enrollments").glob("*"))


async def _audit_rows(db_session: AsyncSession, action: str) -> list[AuditLog]:
    result = await db_session.execute(
        select(AuditLog).where(AuditLog.action == action).order_by(AuditLog.created_at.asc())
    )
    return list(result.scalars().all())


# ----------------------------------------------------------------------------
# UPL-02: estrutura dos arquivos
# ----------------------------------------------------------------------------


async def test_images_are_reencoded_without_metadata(
    client: AsyncClient, test_settings: Settings
) -> None:
    await _convocar(client, "imagens@exemplo.org", "Candidata Imagens")
    await _login(client, "imagens@exemplo.org")

    jpeg = _jpeg(orientation=6, comment=b"segredo no comentario", trailer=b"<script>x</script>")
    png = _png(text="Fulana de Tal", trailer=b"TRAILER-OCULTO")
    assert b"Aparelho Secreto" in jpeg and b"TRAILER-OCULTO" in png

    sent_jpeg = await _upload(client, "identidade", jpeg, name="rg.jpg", mime="image/jpeg")
    sent_png = await _upload(
        client, "comprovante_escolar", png, name="declaracao.png", mime="image/png"
    )
    assert sent_jpeg.status_code == 200, sent_jpeg.text
    assert sent_png.status_code == 200, sent_png.text

    await _dev_login(client, UserRole.ADM)
    stored_jpeg = await client.get(
        f"/api/v1/enrollments/documents/{sent_jpeg.json()['id']}/download"
    )
    stored_png = await client.get(
        f"/api/v1/enrollments/documents/{sent_png.json()['id']}/download"
    )
    assert stored_jpeg.status_code == stored_png.status_code == 200

    # O tamanho registrado é o do arquivo gravado, não o do enviado.
    assert sent_jpeg.json()["size_bytes"] == len(stored_jpeg.content)
    assert sent_png.json()["size_bytes"] == len(stored_png.content)

    for content in (stored_jpeg.content, stored_png.content):
        for leftover in (
            b"Aparelho Secreto",
            b"Fulana de Tal",
            b"segredo no comentario",
            b"<script>",
            b"TRAILER-OCULTO",
            b"Exif",
        ):
            assert leftover not in content

    reopened_jpeg = Image.open(io.BytesIO(stored_jpeg.content))
    assert reopened_jpeg.format == "JPEG"
    assert reopened_jpeg.size == (10, 20)  # a rotação do EXIF foi aplicada aos pixels
    assert len(reopened_jpeg.getexif()) == 0
    assert "comment" not in reopened_jpeg.info and "exif" not in reopened_jpeg.info

    reopened_png = Image.open(io.BytesIO(stored_png.content))
    assert reopened_png.format == "PNG"
    assert reopened_png.size == (8, 8)
    assert "Author" not in reopened_png.info

    assert len(_stored_files(test_settings)) == 2


async def test_png_transparency_survives_cleaning(
    client: AsyncClient,
) -> None:
    await _convocar(client, "alfa@exemplo.org", "Candidata Alfa")
    await _login(client, "alfa@exemplo.org")

    palette = Image.new("P", (4, 4), 0)
    palette.putpalette([255, 0, 0, 0, 255, 0])
    output = io.BytesIO()
    palette.save(output, format="PNG", transparency=0)
    sent = await _upload(
        client, "identidade", output.getvalue(), name="logo.png", mime="image/png"
    )
    assert sent.status_code == 200, sent.text

    await _dev_login(client, UserRole.ADM)
    stored = await client.get(f"/api/v1/enrollments/documents/{sent.json()['id']}/download")
    reopened = Image.open(io.BytesIO(stored.content)).convert("RGBA")
    assert reopened.getpixel((0, 0))[3] == 0


def test_palette_png_with_transparency_keeps_its_size(test_settings: Settings) -> None:
    """Revisão externa: virar RGBA quadruplicava o PNG com paleta e estourava o limite."""
    noise = bytes((i * 7919 + (i >> 3) * 104729) % 251 for i in range(400 * 400))
    palette = Image.frombytes("P", (400, 400), noise)
    palette.putpalette(bytes((i * 37) % 256 for i in range(768)))
    output = io.BytesIO()
    palette.save(output, format="PNG", transparency=0)
    original = output.getvalue()
    as_rgba = io.BytesIO()
    palette.convert("RGBA").save(as_rgba, format="PNG", optimize=True)

    limit = (len(original) + len(as_rgba.getvalue())) // 2
    assert len(original) < limit < len(as_rgba.getvalue())
    settings = test_settings.model_copy(update={"max_upload_bytes": limit})
    cleaned = storage_module.sanitize_image(original, "image/png", settings)

    assert len(cleaned) <= limit
    reopened = Image.open(io.BytesIO(cleaned))
    assert reopened.mode == "P"
    transparent = noise.index(0)
    rgba = reopened.convert("RGBA")
    assert rgba.getpixel((transparent % 400, transparent // 400))[3] == 0
    assert rgba.getpixel((1, 0))[3] == 255


async def test_corrupt_or_huge_images_are_rejected(
    client: AsyncClient, test_settings: Settings
) -> None:
    await _convocar(client, "corrompido@exemplo.org", "Candidato Corrompido")
    await _login(client, "corrompido@exemplo.org")

    valid_jpeg = _jpeg(size=(200, 200))
    huge = io.BytesIO()
    # 48 milhões de pixels em 1 bit: arquivo pequeno, memória grande ao decodificar.
    Image.new("1", (8000, 6000)).save(huge, format="PNG")
    assert len(huge.getvalue()) < test_settings.max_upload_bytes

    cases = {
        "jpeg com lixo": (b"\xff\xd8\xff\xe0" + b"lixo" * 60, "image/jpeg"),
        "png com lixo": (b"\x89PNG\r\n\x1a\n" + b"lixo" * 60, "image/png"),
        "jpeg cortado": (valid_jpeg[: len(valid_jpeg) // 2], "image/jpeg"),
    }
    for label, (content, mime) in cases.items():
        resp = await _upload(client, "identidade", content, name="x", mime=mime)
        assert resp.status_code == 400, label
        assert "Formato inválido" in resp.json()["detail"], label

    too_big = await _upload(client, "identidade", huge.getvalue(), name="x.png", mime="image/png")
    assert too_big.status_code == 400
    assert "resolução" in too_big.json()["detail"]

    assert _stored_files(test_settings) == []


@pytest.mark.parametrize(
    "content",
    [
        _pdf(b"/OpenAction << /S /JavaScript /JS (app.alert(1)) >>"),
        _pdf(b"/Names << /JavaScript 5 0 R >>"),
        _pdf(b"/OpenAction << /S /Launch /F (calc.exe) >>"),
        _pdf(b"/Names << /EmbeddedFiles 7 0 R >>"),
        _pdf(b"/Type /EmbeddedFile"),
        _pdf(b"/AA << /O << /S /Java#53cript /JS (x) >> >>"),  # nome com escape hexadecimal
        _pdf_with_stream(  # objeto escondido em fluxo comprimido (PDF moderno)
            b"5 0 obj << /S /Launch /F (calc.exe) >> endobj",
            b"/Type /ObjStm /N 1 /First 4 ",
        ),
        _pdf_with_stream(
            b"<< /S /Java#53cript >>",
            b"/Type /ObjStm /N 1 /First 4 ",
        ),
    ],
    ids=[
        "javascript",
        "arvore-javascript",
        "launch",
        "embedded-files",
        "embedded-file",
        "nome-com-escape",
        "objstm-comprimido",
        "objstm-com-escape",
    ],
)
async def test_pdf_with_active_content_is_rejected(
    client: AsyncClient, test_settings: Settings, content: bytes
) -> None:
    await _convocar(client, "pdf.ativo@exemplo.org", "Candidato PDF")
    await _login(client, "pdf.ativo@exemplo.org")

    resp = await _upload(client, "identidade", content)
    assert resp.status_code == 400, resp.text
    assert "scripts" in resp.json()["detail"]
    assert _stored_files(test_settings) == []


def test_find_unsafe_pdf_feature_accepts_plain_pdfs_and_flags_hidden_ones() -> None:
    harmless_stream = _pdf_with_stream(b"BT /F1 12 Tf (Declaracao escolar) Tj ET")
    assert find_unsafe_pdf_feature(SIMPLE_PDF) is None
    assert find_unsafe_pdf_feature(harmless_stream) is None
    # Nomes que só começam como os proibidos não são os proibidos.
    assert find_unsafe_pdf_feature(_pdf(b"/Launcher 1 /JavaScriptX 2 /OpenActions 3")) is None
    # Criptografia sem fluxos de objetos: os nomes continuam legíveis, então passa.
    assert find_unsafe_pdf_feature(_pdf(b"/Encrypt 9 0 R")) is None
    # Binário qualquer comprimido não é confundido com nada.
    assert find_unsafe_pdf_feature(_pdf_with_stream(bytes(range(256)) * 400)) is None

    # Com criptografia e objetos comprimidos, nada pode ser verificado.
    encrypted = _pdf_with_stream(b"qualquer coisa", b"/Type /ObjStm /N 1 /First 4 /Encrypt ")
    assert find_unsafe_pdf_feature(encrypted) == "opaque"

    # O nome cruza a fronteira entre dois pedaços da descompressão.
    boundary = b"A" * (storage_module._PDF_SCAN_CHUNK_BYTES - 4) + b"/Launch "
    assert find_unsafe_pdf_feature(_pdf_with_stream(boundary)) == "active"

    # Fluxo com tamanho múltiplo exato do pedaço: nada fica retido sem ser lido.
    size = 3 * storage_module._PDF_SCAN_CHUNK_BYTES
    exact = b"\x00" * (size - 7) + b"/Launch"
    pieces = list(storage_module._inflate_chunks(memoryview(zlib.compress(exact))))
    assert sum(len(piece) for piece in pieces) == size
    assert find_unsafe_pdf_feature(_pdf_with_stream(exact)) == "active"


def test_pdf_scan_has_a_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    bomb = _pdf_with_stream(b"\x00" * 4_000_000)
    assert len(bomb) < 10_000
    assert find_unsafe_pdf_feature(bomb) is None  # dentro do orçamento padrão

    monkeypatch.setattr(storage_module, "_PDF_SCAN_BUDGET_BYTES", 1024 * 1024)
    assert find_unsafe_pdf_feature(bomb) == "opaque"

    monkeypatch.setattr(storage_module, "_PDF_SCAN_BUDGET_BYTES", 256 * 1024 * 1024)
    monkeypatch.setattr(storage_module, "_PDF_MAX_STREAMS", 2)
    one_stream = _pdf_with_stream(b"x" * 50).split(b"\n", 1)[1]
    many = b"%PDF-1.5\n" + one_stream * 5
    assert find_unsafe_pdf_feature(many) == "opaque"


async def test_simple_pdfs_still_upload(client: AsyncClient, test_settings: Settings) -> None:
    await _convocar(client, "pdf.simples@exemplo.org", "Candidata PDF Simples")
    await _login(client, "pdf.simples@exemplo.org")

    for doc_type, content in zip(
        DOC_TYPES,
        (SIMPLE_PDF, _pdf_with_stream(b"BT (Termo) Tj ET"), _pdf(b"/Encrypt 9 0 R")),
        strict=True,
    ):
        resp = await _upload(client, doc_type, content)
        assert resp.status_code == 200, resp.text
        assert resp.json()["content_type"] == "application/pdf"
        assert resp.json()["size_bytes"] == len(content)  # PDF é guardado como veio
    assert len(_stored_files(test_settings)) == 3


# --- Revisão externa: brechas da varredura de PDF ---------------------------------


def _object_stream(raw: bytes, dictionary: bytes) -> bytes:
    """Fluxo de objetos com o dicionário dado e os dados como vieram (sem comprimir)."""
    return (
        b"%PDF-1.5\n4 0 obj\n<< /Type /ObjStm /N 1 /First 4 "
        + dictionary
        + b" /Length "
        + str(len(raw)).encode()
        + b" >>\nstream\n"
        + raw
        + b"\nendstream\nendobj\n%%EOF\n"
    )


_HIDDEN_LAUNCH = b"5 0 << /S /Launch /F (calc.exe) >>"
# Dados que a varredura não lê (LZW, por exemplo): nada de nome legível.
_UNREADABLE = b"\x80\x0b\x60\x50\x22\x0c\x0c\x85\x01"


@pytest.mark.parametrize(
    "content",
    [
        # NUL é espaço em PDF: separa os nomes como um espaço comum.
        _pdf(b"/OpenAction\x00<< /S /JavaScript\x00/JS (app.alert(1)) >>"),
        _pdf_with_stream(b"<< /S /Launch\x00/F (calc.exe) >>", b"/Type /ObjStm "),
        # Ações automáticas e formulários ativos que não usam /JavaScript nem /OpenAction.
        _pdf(b"/AA << /O << /S /URI /URI (https://exemplo.org) >> >>"),
        _pdf(b"/AA 12 0 R"),
        _pdf(b"/AcroForm << /XFA 9 0 R >>"),
        _pdf(b"/AcroForm << /XFA [ (template) 9 0 R ] >>"),
        _pdf(b"/A << /S /GoToR /F (\\\\\\\\servidor\\\\pasta\\\\a.pdf) >>"),
        _pdf(b"/A << /S /GoToE /T << /R /C >> >>"),
        _pdf(b"/A << /S /SubmitForm /F (https://exemplo.org) >>"),
        _pdf(b"/A << /S /ImportData /F (dados.fdf) >>"),
        _pdf(b"/A << /S /Rendition /JS (app.alert(1)) >>"),
        _pdf(b"/A << /JS (this.print()) >>"),
        _pdf(b"/A << /JS <6170702E616C657274283129> >>"),
        _pdf(b"/A << /JS 7 0 R >>"),
        # Os mesmos nomes dentro de objetos comprimidos e com escape.
        _pdf_with_stream(b"<< /AA << /O 3 0 R >> >>", b"/Type /ObjStm "),
        _pdf_with_stream(b"<< /A#41 << /O 3 0 R >> >>", b"/Type /ObjStm "),
        _pdf_with_stream(b"<< /S /Submit#46orm >>", b"/Type /ObjStm "),
    ],
    ids=[
        "nul-no-texto",
        "nul-comprimido",
        "aa-dicionario",
        "aa-referencia",
        "xfa-referencia",
        "xfa-lista",
        "gotor",
        "gotoe",
        "submitform",
        "importdata",
        "rendition",
        "js-texto",
        "js-hexadecimal",
        "js-referencia",
        "aa-comprimido",
        "aa-comprimido-escape",
        "submitform-escape",
    ],
)
def test_pdf_scan_catches_bypasses_from_external_review(content: bytes) -> None:
    assert find_unsafe_pdf_feature(content) == "active"


@pytest.mark.parametrize(
    "content",
    [
        _object_stream(_HIDDEN_LAUNCH.hex().encode() + b">", b"/Filter /ASCIIHexDecode"),
        _object_stream(_HIDDEN_LAUNCH.hex().encode() + b">", b"/Filter /AHx"),
        _object_stream(
            base64.a85encode(zlib.compress(_HIDDEN_LAUNCH)) + b"~>",
            b"/Filter [/ASCII85Decode /FlateDecode]",
        ),
        _object_stream(
            zlib.compress(_HIDDEN_LAUNCH.hex().encode()),
            b"/Filter [/FlateDecode /ASCIIHexDecode]",
        ),
        _object_stream(_UNREADABLE, b"/Filter /LZWDecode"),
        _object_stream(_UNREADABLE, b"/Filter /RunLengthDecode"),
        _object_stream(
            zlib.compress(zlib.compress(_HIDDEN_LAUNCH)),
            b"/Filter [/FlateDecode /FlateDecode]",
        ),
        _object_stream(
            zlib.compress(_HIDDEN_LAUNCH),
            b"/Filter /FlateDecode /DecodeParms << /Predictor 12 /Columns 4 >>",
        ),
        _object_stream(zlib.compress(_HIDDEN_LAUNCH), b"/Filter 9 0 R"),
        _object_stream(zlib.compress(_HIDDEN_LAUNCH), b"/Filter /FlateDecode /DecodeParms 9 0 R"),
        # Filtro escrito com escape e cabeçalho falso de "stream" dentro de um texto.
        _object_stream(_HIDDEN_LAUNCH.hex().encode() + b">", b"/Filter /ASCIIHex#44ecode"),
        _object_stream(
            _HIDDEN_LAUNCH.hex().encode() + b">", b"/X (>> stream\n) /Filter /ASCIIHexDecode"
        ),
        # Diz que é zlib, mas os dados não são.
        _object_stream(_UNREADABLE, b"/Filter /FlateDecode"),
    ],
    ids=[
        "ascii-hex",
        "ascii-hex-abreviado",
        "ascii85-e-flate",
        "flate-e-ascii-hex",
        "lzw",
        "run-length",
        "flate-duas-vezes",
        "preditor",
        "filtro-indireto",
        "parametros-indiretos",
        "filtro-com-escape",
        "stream-falso-em-texto",
        "flate-sem-zlib",
    ],
)
def test_object_stream_the_scanner_cannot_read_is_opaque(content: bytes) -> None:
    assert find_unsafe_pdf_feature(content) == "opaque"


def test_pdf_scan_keeps_accepting_common_pdfs() -> None:
    # Fluxo de objetos zlib puro e tabela de referências com preditor (PDFs comprimidos
    # do Ghostscript, do Acrobat e de "imprimir como PDF" costumam ter os dois).
    objects = zlib.compress(b"5 0 << /Type /Page /Parent 2 0 R /Contents 6 0 R >>")
    xref = zlib.compress(b"\x02\x01\x00\x10\x00" * 8)
    common = (
        b"%PDF-1.5\n4 0 obj\n<</Filter/FlateDecode\n/Type/ObjStm\n/N 1\n/First 4/Length "
        + str(len(objects)).encode()
        + b">>stream\n"
        + objects
        + b"\nendstream\nendobj\n9 0 obj\n<< /Type /XRef /W [1 2 2] /Filter /FlateDecode "
        b"/DecodeParms << /Columns 5 /Predictor 12 >> /Length "
        + str(len(xref)).encode()
        + b" >>\nstream\n"
        + xref
        + b"\nendstream\nendobj\nstartxref\n0\n%%EOF\n"
    )
    assert find_unsafe_pdf_feature(common) is None
    # Fluxo de objetos sem compressão: os objetos já são lidos como texto.
    assert find_unsafe_pdf_feature(_object_stream(b"5 0 << /Type /Page >>", b"")) is None
    # Nomes curtos sem o valor que os torna perigosos não são confundidos.
    assert find_unsafe_pdf_feature(_pdf(b"/AAB << >> /JS (1) /XFA (x) /JSON 1")) is None
    assert find_unsafe_pdf_feature(_pdf(b"/BaseFont /AAAAAB+Arial /AA#20 << >>")) is None
    # Imagem comprimida com bytes que imitam os nomes curtos sem o valor certo.
    image = b"\x10/AA\x05/JS\xff(\x01/XFA\x80" * 20_000
    assert find_unsafe_pdf_feature(_pdf_with_stream(image)) is None


def test_pdf_scan_overlap_covers_long_escaped_names_and_spaced_values() -> None:
    chunk = storage_module._PDF_SCAN_CHUNK_BYTES
    # `/EmbeddedFiles` só com escapes ocupa 40 bytes: cortado a 35 do fim do pedaço.
    escaped = b"/#45#6d#62#65#64#64#65#64#46#69#6c#65#73"
    assert len(escaped) == 40
    crossing = b"A" * (chunk - 35) + escaped + b" 7 0 R"
    assert find_unsafe_pdf_feature(_pdf_with_stream(crossing)) == "active"

    # Nome curto no fim de um pedaço e o valor depois de muitos espaços, no seguinte.
    spaced = b"A" * (chunk - 10) + b"/AA" + b" " * 5000 + b"<< /O 3 0 R >>"
    assert find_unsafe_pdf_feature(_pdf_with_stream(spaced)) == "active"
    spaced_ref = b"A" * (chunk - 10) + b"/AA" + b"\x00" * 3000 + b"12" + b" " * 3000 + b"0 R"
    assert find_unsafe_pdf_feature(_pdf_with_stream(spaced_ref)) == "active"


def test_pdf_scan_budget_is_smaller_and_still_fits_scanned_pages() -> None:
    budget = storage_module._PDF_SCAN_BUDGET_BYTES
    assert budget <= 128 * 1024 * 1024
    # Quatro páginas A4 digitalizadas a 300 dpi, em cores, impressas em PDF: passam.
    page = 2480 * 3508 * 3
    pages = b"".join(
        _pdf_with_stream(b"\xfa" * page).split(b"\n", 1)[1].rsplit(b"%%EOF", 1)[0]
        for _ in range(4)
    )
    assert find_unsafe_pdf_feature(b"%PDF-1.5\n" + pages + b"%%EOF\n") is None
    # Um fluxo que passa do orçamento é recusado sem ajustar nada.
    bomb = _pdf_with_stream(b"\x00" * (budget + 1024 * 1024))
    assert find_unsafe_pdf_feature(bomb) == "opaque"


# ----------------------------------------------------------------------------
# UPL-01: formulário de envio
# ----------------------------------------------------------------------------


async def test_upload_form_has_low_limits_and_authenticates_first(
    client: AsyncClient, test_settings: Settings
) -> None:
    await _convocar(client, "formulario@exemplo.org", "Candidato Formulário")
    await client.post("/api/v1/auth/logout")

    two_files = [
        ("file", ("a.pdf", SIMPLE_PDF, "application/pdf")),
        ("file", ("b.pdf", SIMPLE_PDF, "application/pdf")),
    ]
    # Sem login, o corpo nem chega a ser processado: 401, não 400.
    anonymous = await client.post(
        "/api/v1/enrollments/me/documents", data={"doc_type": "identidade"}, files=two_files
    )
    assert anonymous.status_code == 401

    await _login(client, "formulario@exemplo.org")
    url = "/api/v1/enrollments/me/documents"

    several_files = await client.post(url, data={"doc_type": "identidade"}, files=two_files)
    assert several_files.status_code == 400
    assert "um único arquivo" in several_files.json()["detail"]

    many_fields = await client.post(
        url,
        data={"doc_type": "identidade", "a": "1", "b": "2"},
        files={"file": ("a.pdf", SIMPLE_PDF, "application/pdf")},
    )
    assert many_fields.status_code == 400

    long_field = await client.post(
        url,
        data={"doc_type": "identidade" + "x" * 2048},
        files={"file": ("a.pdf", SIMPLE_PDF, "application/pdf")},
    )
    assert long_field.status_code == 400

    no_file = await client.post(url, data={"doc_type": "identidade"})
    assert no_file.status_code == 422
    bad_type = await _upload(client, "cpf", SIMPLE_PDF)
    assert bad_type.status_code == 422
    json_body = await client.post(url, json={"doc_type": "identidade"})
    assert json_body.status_code == 422

    assert _stored_files(test_settings) == []
    assert (await _upload(client, "identidade", SIMPLE_PDF)).status_code == 200


# ----------------------------------------------------------------------------
# AUZ-08: reenvio
# ----------------------------------------------------------------------------


async def test_approved_document_and_confirmed_enrollment_block_replacement(
    client: AsyncClient, test_settings: Settings, db_session: AsyncSession
) -> None:
    application_id = await _convocar(client, "reenvio@exemplo.org", "Candidata Reenvio")
    await _login(client, "reenvio@exemplo.org")

    docs: dict[str, dict[str, str]] = {}
    for doc_type in DOC_TYPES:
        resp = await _upload(client, doc_type, SIMPLE_PDF + doc_type.encode())
        assert resp.status_code == 200, resp.text
        docs[doc_type] = resp.json()

    # Documento ainda pendente pode ser trocado; o arquivo antigo é apagado.
    swap = await _upload(client, "identidade", SIMPLE_PDF + b"segunda versao")
    assert swap.status_code == 200
    assert len(_stored_files(test_settings)) == 3

    await _dev_login(client, UserRole.ADM)
    identity_id = docs["identidade"]["id"]
    assert (await _review(client, identity_id, "aprovado")).status_code == 200

    # Aprovado: não troca. O arquivo aprovado continua lá, intacto.
    files_before = {f.name: f.read_bytes() for f in _stored_files(test_settings)}
    await _login(client, "reenvio@exemplo.org")
    blocked = await _upload(client, "identidade", SIMPLE_PDF + b"troca indevida")
    assert blocked.status_code == 409
    assert "aprovado" in blocked.json()["detail"]
    assert {f.name: f.read_bytes() for f in _stored_files(test_settings)} == files_before

    # A equipe reabre a análise (pede correção): agora o candidato pode reenviar.
    await _dev_login(client, UserRole.ADM)
    reopen = await _review(client, identity_id, "pendencia_correcao", "Foto desfocada.")
    assert reopen.status_code == 200
    await _login(client, "reenvio@exemplo.org")
    again = await _upload(client, "identidade", SIMPLE_PDF + b"nova foto")
    assert again.status_code == 200
    assert again.json()["review_status"] == "pendente"

    # Aprova tudo e confirma a matrícula.
    await _dev_login(client, UserRole.ADM)
    for doc_type in DOC_TYPES:
        current = await client.get("/api/v1/admin/enrollments")
        assert current.status_code == 200
        item = _queue_item(current.json(), "Candidata Reenvio")
        document = next(d for d in item["documents"] if d["doc_type"] == doc_type)
        assert (await _review(client, document["id"], "aprovado")).status_code == 200
    confirm = await client.post(f"/api/v1/admin/enrollments/{application_id}/confirm")
    assert confirm.status_code == 200, confirm.text

    # Matriculado: nenhum documento é trocado, nem os que a equipe ainda não reabriu.
    await _login(client, "reenvio@exemplo.org")
    for doc_type in DOC_TYPES:
        resp = await _upload(client, doc_type, SIMPLE_PDF + b"depois da matricula")
        assert resp.status_code == 409, doc_type
        assert "reabra a análise" in resp.json()["detail"]

    # Só o documento reaberto pela equipe pode ser trocado.
    await _dev_login(client, UserRole.ADM)
    listing = await client.get("/api/v1/admin/enrollments")
    term = next(
        d
        for d in _queue_item(listing.json(), "Candidata Reenvio")["documents"]
        if d["doc_type"] == "termo_aceite"
    )
    refused = await _review(client, term["id"], "recusado", "Assinatura faltando.")
    assert refused.status_code == 200
    await _login(client, "reenvio@exemplo.org")
    assert (await _upload(client, "termo_aceite", SIMPLE_PDF + b"termo novo")).status_code == 200
    assert (await _upload(client, "identidade", SIMPLE_PDF + b"x")).status_code == 409

    # A reabertura fica na trilha, com o estado anterior.
    reviews = await _audit_rows(db_session, "enrollment.document_reviewed")
    reopened = [r for r in reviews if r.metadata_json["review_status"] != "aprovado"]
    assert {r.metadata_json["previous_review_status"] for r in reopened} == {"aprovado"}


# ----------------------------------------------------------------------------
# EXM-06: falha na transação
# ----------------------------------------------------------------------------


async def test_failed_transaction_removes_the_new_file(
    client: AsyncClient,
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _convocar(client, "falha@exemplo.org", "Candidata Falha")
    await _login(client, "falha@exemplo.org")

    first = await _upload(client, "identidade", SIMPLE_PDF + b"original")
    assert first.status_code == 200
    files_before = {f.name: f.read_bytes() for f in _stored_files(test_settings)}
    assert len(files_before) == 1

    async def conflicting_audit(*_args: object, **_kwargs: object) -> None:
        raise IntegrityError("INSERT", {}, Exception("duplicate key"))

    monkeypatch.setattr(enrollments_module, "record_audit", conflicting_audit)

    # Troca de um documento existente: 409 e o arquivo antigo continua valendo.
    replace = await _upload(client, "identidade", SIMPLE_PDF + b"substituto")
    assert replace.status_code == 409
    assert "tente novamente" in replace.json()["detail"].lower()
    assert {f.name: f.read_bytes() for f in _stored_files(test_settings)} == files_before

    # Primeiro envio de um documento: 409 e nenhum arquivo sobra.
    created = await _upload(client, "termo_aceite", SIMPLE_PDF + b"novo")
    assert created.status_code == 409
    assert {f.name: f.read_bytes() for f in _stored_files(test_settings)} == files_before

    # Qualquer outra falha antes do commit também apaga o arquivo gravado.
    async def broken_audit(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("falha inesperada")

    monkeypatch.setattr(enrollments_module, "record_audit", broken_audit)
    with pytest.raises(RuntimeError):
        await _upload(client, "termo_aceite", SIMPLE_PDF + b"novo de novo")
    assert {f.name: f.read_bytes() for f in _stored_files(test_settings)} == files_before

    monkeypatch.undo()
    mine = await client.get("/api/v1/enrollments/me")
    assert [d["doc_type"] for d in mine.json()["documents"]] == ["identidade"]
    assert (await _upload(client, "termo_aceite", SIMPLE_PDF + b"agora vai")).status_code == 200


# ----------------------------------------------------------------------------
# AUZ-01: auditoria do download
# ----------------------------------------------------------------------------


async def test_document_download_is_audited_with_identifiers_only(
    client: AsyncClient, test_settings: Settings, db_session: AsyncSession
) -> None:
    application_id = await _convocar(client, "download@exemplo.org", "Candidata Download")
    await _login(client, "download@exemplo.org")
    sent = await _upload(client, "identidade", SIMPLE_PDF, name="RG Candidata Download.pdf")
    doc_id = sent.json()["id"]
    owner_id = (await client.get("/api/v1/auth/me")).json()["user"]["id"]
    url = f"/api/v1/enrollments/documents/{doc_id}/download"

    assert (await client.get(url)).status_code == 200  # o próprio candidato
    await _dev_login(client, UserRole.ADM)
    assert (await client.get(url)).status_code == 200
    reviewer_id = (await client.get("/api/v1/auth/me")).json()["user"]["id"]

    rows = await _audit_rows(db_session, "enrollment.document_downloaded")
    assert len(rows) == 2
    by_owner, by_reviewer = rows
    assert by_owner.actor_id is not None and str(by_owner.actor_id) == owner_id
    assert str(by_reviewer.actor_id) == reviewer_id
    for row in rows:
        assert row.target == doc_id
        assert set(row.metadata_json) == {
            "application_id",
            "student_user_id",
            "doc_type",
            "as_owner",
        }
        assert row.metadata_json["application_id"] == application_id
        assert row.metadata_json["student_user_id"] == owner_id
        assert row.metadata_json["doc_type"] == "identidade"
        serialized = json.dumps(row.metadata_json)
        assert "download@exemplo.org" not in serialized
        assert "RG Candidata Download" not in serialized
    assert by_owner.metadata_json["as_owner"] is True
    assert by_reviewer.metadata_json["as_owner"] is False

    # Acesso negado e arquivo ausente não geram registro de download.
    for denied in (UserRole.ALUNO, UserRole.MEMBRO, UserRole.SUPERVISOR):
        await _dev_login(client, denied)
        assert (await client.get(url)).status_code == 403, denied
    for stored in _stored_files(test_settings):
        stored.unlink()
    await _dev_login(client, UserRole.ADM)
    assert (await client.get(url)).status_code == 404
    assert len(await _audit_rows(db_session, "enrollment.document_downloaded")) == 2


# R3: dados pessoais e documentos da matrícula só para ADM
# ----------------------------------------------------------------------------


async def test_only_admin_sees_the_enrollment_queue_and_personal_data(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    application_id = await _convocar(
        client, "reduzida@exemplo.org", "Candidata Reduzida", minor=True
    )
    await _login(client, "reduzida@exemplo.org")
    sent = await _upload(client, "identidade", SIMPLE_PDF)
    assert sent.status_code == 200
    doc_id = sent.json()["id"]

    # MEMBRO e SUPERVISOR: nada da fila, nenhuma revisão, nenhuma confirmação, nenhum
    # download. A resposta de erro não carrega dado pessoal.
    for team_role in (UserRole.MEMBRO, UserRole.SUPERVISOR):
        await _dev_login(client, team_role)
        blocked = [
            await client.get("/api/v1/admin/enrollments"),
            await client.get(f"/api/v1/enrollments/documents/{doc_id}/download"),
            await _review(client, doc_id, "aprovado"),
            await client.post(f"/api/v1/admin/enrollments/{application_id}/confirm"),
        ]
        assert [r.status_code for r in blocked] == [403, 403, 403, 403], team_role
        for response in blocked:
            for private in ("reduzida@exemplo.org", "2012-03-15", "Candidata Reduzida"):
                assert private not in response.text, private

    # Nada foi alterado pelas tentativas negadas.
    assert await _audit_rows(db_session, "enrollment.listed") == []
    assert await _audit_rows(db_session, "enrollment.document_downloaded") == []
    assert await _audit_rows(db_session, "enrollment.document_reviewed") == []
    assert await _audit_rows(db_session, "enrollment.confirmed") == []

    # ADM: fila completa.
    await _dev_login(client, UserRole.ADM)
    admin_view = await client.get("/api/v1/admin/enrollments")
    assert admin_view.status_code == 200
    full = _queue_item(admin_view.json(), "Candidata Reduzida")["application"]
    assert admin_view.json()["limit"] == 200
    assert full["user_email"] == "reduzida@exemplo.org"
    assert full["birth_date"] == "2012-03-15"
    assert full["guardian_name"] == "Responsável Reservado"
    assert full["guardian_email"] == "responsavel.reservado@exemplo.org"
    assert full["school_name"] == "Colégio Exemplo Reservado"
    assert full["admin_notes"].startswith("NOTA INTERNA")

    # A listagem fica registrada, sem dados pessoais.
    rows = await _audit_rows(db_session, "enrollment.listed")
    assert [r.metadata_json["view"] for r in rows] == ["full"]
    for row in rows:
        assert set(row.metadata_json) == {"view", "total", "returned", "limit", "offset"}
        assert row.metadata_json["total"] == row.metadata_json["returned"] >= 1
        assert "Reduzida" not in json.dumps(row.metadata_json)

    # ADM revisa e confirma.
    queue = admin_view.json()
    for doc in _queue_item(queue, "Candidata Reduzida")["documents"]:
        assert (await _review(client, doc["id"], "aprovado")).status_code == 200
    await _login(client, "reduzida@exemplo.org")
    for doc_type in DOC_TYPES[1:]:
        assert (await _upload(client, doc_type, SIMPLE_PDF + doc_type.encode())).status_code == 200
    await _dev_login(client, UserRole.ADM)
    queue = (await client.get("/api/v1/admin/enrollments")).json()
    for doc in _queue_item(queue, "Candidata Reduzida")["documents"]:
        assert (await _review(client, doc["id"], "aprovado")).status_code == 200
    confirmed = await client.post(f"/api/v1/admin/enrollments/{application_id}/confirm")
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["application"]["status"] == "matriculado"
    assert confirmed.json()["application"]["user_role"] == "ALUNO"


async def test_candidate_only_reaches_own_documents(client: AsyncClient) -> None:
    await _convocar(client, "dona@exemplo.org", "Candidata Dona")
    await _convocar(client, "outra@exemplo.org", "Candidata Outra")

    await _login(client, "dona@exemplo.org")
    mine = await _upload(client, "identidade", SIMPLE_PDF + b"dona")
    assert mine.status_code == 200
    own_url = f"/api/v1/enrollments/documents/{mine.json()['id']}/download"
    assert (await client.get(own_url)).status_code == 200
    own_docs = (await client.get("/api/v1/enrollments/me")).json()["documents"]
    assert [d["doc_type"] for d in own_docs] == ["identidade"]

    # Outra candidata: não baixa o documento alheio, não vê a fila e não revisa.
    await _login(client, "outra@exemplo.org")
    assert (await client.get(own_url)).status_code == 403
    assert (await client.get("/api/v1/admin/enrollments")).status_code == 403
    assert (await _review(client, mine.json()["id"], "aprovado")).status_code == 403
    others = (await client.get("/api/v1/enrollments/me")).json()["documents"]
    assert others == []


async def test_enrollment_queue_is_paginated(client: AsyncClient) -> None:
    for index in range(3):
        await _convocar(client, f"fila{index}@exemplo.org", f"Candidato Fila {index}")

    everything = await client.get("/api/v1/admin/enrollments")
    assert everything.status_code == 200
    all_names = [i["application"]["user_name"] for i in everything.json()["items"]]
    total = everything.json()["total"]
    assert total == len(all_names) >= 4  # os três novos e o aluno da semente
    assert len(set(all_names)) == total

    paged: list[str] = []
    for offset in range(0, total, 2):
        page = await client.get(f"/api/v1/admin/enrollments?limit=2&offset={offset}")
        assert page.status_code == 200, page.text
        data = page.json()
        assert (data["total"], data["limit"], data["offset"]) == (total, 2, offset)
        assert len(data["items"]) == min(2, total - offset)
        paged.extend(item["application"]["user_name"] for item in data["items"])
    assert paged == all_names  # sem repetir nem pular ninguém entre páginas

    beyond = await client.get("/api/v1/admin/enrollments?limit=2&offset=1000")
    assert beyond.json()["items"] == [] and beyond.json()["total"] == total

    for query in ("limit=0", "limit=201", "offset=-1", "limit=abc"):
        assert (await client.get(f"/api/v1/admin/enrollments?{query}")).status_code == 422, query


# ----------------------------------------------------------------------------
# Revisão externa: travas, status durante o envio, resultado e limite de envios
# ----------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def _reset_upload_limiter() -> None:
    enrollments_module.document_upload_limiter.reset()


async def test_review_and_confirm_lock_application_before_documents(
    client: AsyncClient,
) -> None:
    application_id = await _convocar(client, "ordem.travas@exemplo.org", "Candidata Travas")
    await _login(client, "ordem.travas@exemplo.org")
    doc_ids = []
    for doc_type in DOC_TYPES:
        with capture_selects() as upload_sql:
            sent = await _upload(client, doc_type, SIMPLE_PDF + doc_type.encode())
        assert sent.status_code == 200, sent.text
        doc_ids.append(sent.json()["id"])
    app_lock = locked_selects(upload_sql, "applications")
    doc_lock = locked_selects(upload_sql, "enrollment_documents")
    assert app_lock and doc_lock
    assert upload_sql.index(app_lock[0]) < upload_sql.index(doc_lock[0])

    await _dev_login(client, UserRole.ADM)
    for doc_id in doc_ids:
        with capture_selects() as review_sql:
            reviewed = await client.patch(
                f"/api/v1/admin/enrollments/documents/{doc_id}",
                json={"review_status": "aprovado"},
            )
        assert reviewed.status_code == 200, reviewed.text
        app_lock = locked_selects(review_sql, "applications")
        doc_lock = locked_selects(review_sql, "enrollment_documents")
        assert app_lock and doc_lock
        assert review_sql.index(app_lock[0]) < review_sql.index(doc_lock[0])

    with capture_selects() as confirm_sql:
        confirmed = await client.post(f"/api/v1/admin/enrollments/{application_id}/confirm")
    assert confirmed.status_code == 200, confirmed.text
    app_lock = locked_selects(confirm_sql, "applications")
    doc_lock = locked_selects(confirm_sql, "enrollment_documents")
    assert app_lock and doc_lock
    assert confirm_sql.index(app_lock[0]) < confirm_sql.index(doc_lock[0])

    missing = await client.patch(
        f"/api/v1/admin/enrollments/documents/{uuid4()}", json={"review_status": "aprovado"}
    )
    assert missing.status_code == 404


async def test_status_change_during_upload_is_rechecked_under_lock(
    client: AsyncClient,
    test_settings: Settings,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    application_id = await _convocar(client, "desistiu.envio@exemplo.org", "Candidata Envio")
    await _login(client, "desistiu.envio@exemplo.org")
    original = enrollments_module.run_in_threadpool

    async def _withdraw_while_processing(func, *args, **kwargs):  # type: ignore[no-untyped-def]
        result = await original(func, *args, **kwargs)
        # A equipe registra a desistência enquanto o arquivo era conferido.
        application = (
            await db_session.execute(
                select(Application).where(Application.id == UUID(application_id))
            )
        ).scalar_one()
        application.status = ApplicationStatus.DESISTENTE
        await db_session.commit()
        return result

    monkeypatch.setattr(enrollments_module, "run_in_threadpool", _withdraw_while_processing)
    resp = await _upload(client, "identidade", SIMPLE_PDF)
    assert resp.status_code == 403, resp.text
    assert "convocação" in resp.json()["detail"]
    assert _stored_files(test_settings) == []
    mine = (await client.get("/api/v1/enrollments/me")).json()
    assert mine["documents"] == []


async def test_enrollment_me_shows_result_only_after_publication(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    application_id = await _convocar(client, "resultado.matricula@exemplo.org", "Candidata Nota")
    application = (
        await db_session.execute(select(Application).where(Application.id == UUID(application_id)))
    ).scalar_one()
    application.exam_score = 8.5
    application.ranking_position = 3
    await db_session.commit()
    edition = (await client.get("/api/v1/selection/current")).json()["edition"]
    results_url = f"/api/v1/admin/selection/editions/{edition['id']}/results"
    # `_convocar` já publica; aqui o teste começa com o resultado ainda não publicado.
    assert (await client.post(results_url, json={"published": False})).status_code == 200

    await _login(client, "resultado.matricula@exemplo.org")
    hidden = (await client.get("/api/v1/enrollments/me")).json()["application"]
    assert hidden["exam_score"] is None and hidden["ranking_position"] is None
    assert hidden["status"] == "inscrito"
    assert hidden["assigned_course_id"] is None

    await _dev_login(client, UserRole.ADM)
    assert (await client.post(results_url, json={"published": True})).status_code == 200
    await _login(client, "resultado.matricula@exemplo.org")
    shown = (await client.get("/api/v1/enrollments/me")).json()["application"]
    assert shown["exam_score"] == 8.5
    assert shown["ranking_position"] == 3
    assert shown["status"] == "convocado"
    assert shown["assigned_course_id"] is not None

    await _dev_login(client, UserRole.ADM)
    assert (await client.post(results_url, json={"published": False})).status_code == 200
    await _login(client, "resultado.matricula@exemplo.org")
    again = (await client.get("/api/v1/enrollments/me")).json()["application"]
    assert again["exam_score"] is None


async def test_document_upload_is_rate_limited_per_account(client: AsyncClient) -> None:
    await _convocar(client, "taxa.envio@exemplo.org", "Candidata Taxa")
    await _login(client, "taxa.envio@exemplo.org")
    statuses = [
        (await _upload(client, "identidade", SIMPLE_PDF + str(i).encode())).status_code
        for i in range(enrollments_module.DOCUMENT_UPLOAD_LIMIT + 1)
    ]
    assert set(statuses[:-1]) == {200}
    limited = await _upload(client, "identidade", SIMPLE_PDF)
    assert statuses[-1] == 429 and limited.status_code == 429
    assert int(limited.headers["Retry-After"]) >= 1
    assert "Muitos envios" in limited.json()["detail"]

    # Outra conta não é afetada.
    await _convocar(client, "taxa.envio2@exemplo.org", "Outra Candidata")
    await _login(client, "taxa.envio2@exemplo.org")
    assert (await _upload(client, "identidade", SIMPLE_PDF)).status_code == 200
