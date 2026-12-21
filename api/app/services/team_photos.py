"""Tratamento das fotos dos perfis da equipe.

Toda foto que entra (pelo formulário ou pelo painel) sai daqui como JPEG de até
960 px no lado maior, com a rotação do celular aplicada e sem EXIF, o que tira
localização, modelo da câmera e data.

Fotos de celular em JPEG, inclusive as HDR (o Pillow as abre como MPO: a foto
principal mais um mapa de ganho), são decodificadas já reduzidas pelo próprio
decodificador JPEG. Assim uma foto de 48 MP ocupa na memória o mesmo que uma de
poucos megapixels, e o limite de resolução pode ser bem maior que o de PNG e
WEBP, que precisam ser decodificados inteiros.
"""

import hashlib
from dataclasses import dataclass
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

# Igual ao limite das perguntas de foto do formulário (o Google Forms não oferece 5 MB).
MAX_INPUT_BYTES = 10 * 1024 * 1024
MAX_INPUT_MB = MAX_INPUT_BYTES // (1024 * 1024)
# PNG e WEBP são decodificados inteiros: o limite protege a memória da API.
MAX_PIXELS = 16_000_000
# JPEG e MPO são decodificados já reduzidos; acima do limite padrão do Pillow,
# a foto é recusada como possível bomba de descompressão.
MAX_JPEG_PIXELS = Image.MAX_IMAGE_PIXELS or 89_478_485
MAX_SIDE = 960
JPEG_QUALITY = 82
REDUCED_DECODE_FORMATS = {"JPEG", "MPO"}
ACCEPTED_FORMATS = REDUCED_DECODE_FORMATS | {"PNG", "WEBP"}
# Marcas ISO BMFF de HEIC e AVIF, que o Pillow não lê sem plugin.
_HEIF_BRANDS = {b"heic", b"heix", b"hevc", b"hevx", b"heim", b"heis", b"mif1", b"msf1"}
_AVIF_BRANDS = {b"avif", b"avis"}


class PhotoError(ValueError):
    """Foto recusada, com a explicação em português para quem revisa."""


@dataclass(frozen=True)
class ProcessedPhoto:
    data: bytes
    width: int
    height: int
    sha256: str

    @property
    def size_bytes(self) -> int:
        return len(self.data)


def _flatten_to_rgb(image: Image.Image) -> Image.Image:
    has_alpha = image.mode in {"RGBA", "LA"} or (
        image.mode == "P" and "transparency" in image.info
    )
    if has_alpha:
        rgba = image.convert("RGBA") if image.mode != "RGBA" else image
        try:
            background = Image.new("RGB", rgba.size, (255, 255, 255))
            background.paste(rgba, mask=rgba.getchannel("A"))
            return background
        finally:
            if rgba is not image:
                rgba.close()
    if image.mode != "RGB":
        return image.convert("RGB")
    return image


def _unreadable_message(raw: bytes) -> str:
    brand = raw[8:12] if raw[4:8] == b"ftyp" else b""
    if brand in _HEIF_BRANDS:
        return (
            "Fotos HEIC (o formato padrão do iPhone) não são aceitas. "
            "Envie a foto em JPG ou PNG."
        )
    if brand in _AVIF_BRANDS:
        return "Fotos AVIF não são aceitas. Envie a foto em JPG ou PNG."
    return "O arquivo não é uma imagem que a API consiga ler."


def _too_large_message(limit: int) -> str:
    return f"A foto tem resolução grande demais (mais de {limit // 1_000_000} megapixels)."


def _decode_reduced(image: Image.Image, max_side: int) -> None:
    """Pede ao decodificador JPEG a foto em 1/2, 1/4 ou 1/8 do tamanho.

    Mantém pelo menos o dobro do lado final, para a redução fina (LANCZOS) ainda
    ter detalhe de sobra. Precisa ser chamado antes de `load()`.
    """
    width, height = image.size
    target = max_side * 2
    longest = max(width, height)
    if longest <= target:
        return
    ratio = target / longest
    image.draft(image.mode, (max(1, int(width * ratio)), max(1, int(height * ratio))))


def process_photo(raw: bytes, *, max_side: int = MAX_SIDE) -> ProcessedPhoto:
    if not raw:
        raise PhotoError("O arquivo da foto está vazio.")
    if len(raw) > MAX_INPUT_BYTES:
        raise PhotoError(f"A foto passa de {MAX_INPUT_MB} MB.")

    try:
        with Image.open(BytesIO(raw)) as probe:
            image_format = probe.format
            width, height = probe.size
            probe.verify()
    except Image.DecompressionBombError as exc:
        raise PhotoError("A foto tem resolução grande demais.") from exc
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise PhotoError(_unreadable_message(raw)) from exc

    if image_format not in ACCEPTED_FORMATS:
        raise PhotoError(
            f"Formato {image_format or 'desconhecido'} não aceito. Envie a foto em JPG ou PNG."
        )
    reduced_decode = image_format in REDUCED_DECODE_FORMATS
    pixel_limit = MAX_JPEG_PIXELS if reduced_decode else MAX_PIXELS
    if width * height > pixel_limit:
        raise PhotoError(_too_large_message(pixel_limit))

    try:
        with Image.open(BytesIO(raw)) as source:
            if reduced_decode:
                # Em MPO (foto HDR), o quadro aberto é a foto principal; o mapa de
                # ganho fica de fora e a saída é um JPEG comum.
                _decode_reduced(source, max_side)
            source.load()
            source_mode = source.mode
            icc_profile = (
                source.info.get("icc_profile") if source_mode in {"RGB", "RGBA"} else None
            )
            image = ImageOps.exif_transpose(source)
            # Reduz antes de achatar RGBA/L para evitar dois buffers de alta resolução na RAM.
            if image.mode in {"RGB", "RGBA", "L"}:
                image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
                image = _flatten_to_rgb(image)
            else:
                image = _flatten_to_rgb(image)
                image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)

            out_width, out_height = image.size
            output = BytesIO()
            save_options: dict[str, object] = {
                "format": "JPEG",
                "quality": JPEG_QUALITY,
                "optimize": True,
                "progressive": True,
            }
            if icc_profile:
                # O perfil de cor não identifica ninguém e evita cores lavadas.
                save_options["icc_profile"] = icc_profile
            image.save(output, **save_options)
    except Image.DecompressionBombError as exc:
        raise PhotoError("A foto tem resolução grande demais.") from exc
    except (OSError, ValueError) as exc:
        raise PhotoError("Não foi possível converter a foto.") from exc

    data = output.getvalue()
    return ProcessedPhoto(
        data=data,
        width=out_width,
        height=out_height,
        sha256=hashlib.sha256(data).hexdigest(),
    )
