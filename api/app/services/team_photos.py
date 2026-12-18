"""Tratamento das fotos dos perfis da equipe.

Toda foto que entra (pelo formulário ou pelo painel) sai daqui como JPEG de até
960 px no lado maior, com a rotação do celular aplicada e sem EXIF, o que tira
localização, modelo da câmera e data.
"""

import hashlib
from dataclasses import dataclass
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_INPUT_BYTES = 5 * 1024 * 1024
MAX_INPUT_MB = MAX_INPUT_BYTES // (1024 * 1024)
MAX_PIXELS = 16_000_000
MAX_SIDE = 960
JPEG_QUALITY = 82
ACCEPTED_FORMATS = {"JPEG", "PNG", "WEBP"}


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
        raise PhotoError("A foto tem resolução grande demais (mais de 16 megapixels).") from exc
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise PhotoError("O arquivo não é uma imagem que a API consiga ler.") from exc

    if image_format not in ACCEPTED_FORMATS:
        raise PhotoError(
            f"Formato {image_format or 'desconhecido'} não aceito. Envie a foto em JPG ou PNG."
        )
    if width * height > MAX_PIXELS:
        raise PhotoError("A foto tem resolução grande demais (mais de 16 megapixels).")

    try:
        with Image.open(BytesIO(raw)) as source:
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
        raise PhotoError("A foto tem resolução grande demais (mais de 16 megapixels).") from exc
    except (OSError, ValueError) as exc:
        raise PhotoError("Não foi possível converter a foto.") from exc

    data = output.getvalue()
    return ProcessedPhoto(
        data=data,
        width=out_width,
        height=out_height,
        sha256=hashlib.sha256(data).hexdigest(),
    )
