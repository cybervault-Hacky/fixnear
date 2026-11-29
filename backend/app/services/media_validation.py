"""Bounded signature checks, safe image re-encoding and pluggable scanning."""

import hashlib
import io
import re
import warnings
from dataclasses import dataclass
from typing import Protocol

from PIL import Image, UnidentifiedImageError

from app.core.config import Settings


class InvalidMedia(ValueError):
    pass


class SuspiciousMedia(InvalidMedia):
    pass


class MalwareScanner(Protocol):
    def scan(self, data: bytes) -> str: ...


class DeterministicScanner:
    """Development/test pattern scanner, NOT malware protection for production."""

    def scan(self, data: bytes) -> str:
        return "suspicious" if b"EICAR" in data.upper() else "test_clean"


@dataclass(frozen=True)
class ValidatedMedia:
    data: bytes
    mime: str
    extension: str
    checksum: str


def sanitize_filename(value: str, extension: str) -> str:
    # Never use the browser extension or original name in a filesystem path/header.
    stem = value.replace("\\", "/").rsplit("/", 1)[-1].rsplit(".", 1)[0]
    stem = re.sub(r"[^A-Za-z0-9_-]+", "-", stem).strip("-_")[:100] or "document"
    return f"{stem}.{extension}"


def validate_media(
    data: bytes, declared_mime: str, settings: Settings, scanner: MalwareScanner
) -> ValidatedMedia:
    if not 0 < len(data) <= settings.storage_max_bytes:
        raise InvalidMedia("File exceeds the configured size limit.")
    if scanner.scan(data) != "test_clean":
        raise SuspiciousMedia("File quarantined by the development scanner.")
    if data.startswith(b"%PDF-"):
        mime, extension = "application/pdf", "pdf"
        # Conservative rejection; this is not a complete PDF sanitizer or sandbox.
        if b"%%EOF" not in data[-1024:] or re.search(
            rb"/(JavaScript|JS|OpenAction|AA|Launch|EmbeddedFile|RichMedia|XFA)\b",
            data,
            re.IGNORECASE,
        ):
            raise SuspiciousMedia("Active or malformed PDF content is not accepted.")
        clean = data
    else:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(io.BytesIO(data)) as image:
                    formats = {
                        "JPEG": ("image/jpeg", "jpg"),
                        "PNG": ("image/png", "png"),
                        "WEBP": ("image/webp", "webp"),
                    }
                    if (
                        image.format not in formats
                        or getattr(image, "n_frames", 1) != 1
                    ):
                        raise InvalidMedia("Unsupported or animated image.")
                    mime, extension = formats[image.format]
                    width, height = image.size
                    if (
                        max(width, height) > settings.storage_max_image_dimension
                        or width * height > settings.storage_max_image_pixels
                    ):
                        raise InvalidMedia("Image dimensions exceed the safety limit.")
                    image.verify()
                with Image.open(io.BytesIO(data)) as image:
                    # New pixel-only image drops EXIF, GPS, ICC, comments and appended bytes.
                    pixels = image.convert(
                        "RGBA" if image.mode in ("RGBA", "LA", "P") else "RGB"
                    )
                    clean_image = Image.new(pixels.mode, pixels.size)
                    clean_image.paste(pixels)
                    out = io.BytesIO()
                    clean_image.save(out, format="PNG")
                    clean = out.getvalue()
                    mime, extension = "image/png", "png"
        except (
            UnidentifiedImageError,
            OSError,
            SyntaxError,
            Image.DecompressionBombError,
            Image.DecompressionBombWarning,
        ) as exc:
            raise InvalidMedia("File is not a safe supported image.") from exc
        # Check browser declaration against ORIGINAL sniffed format, not normalized PNG.
        with Image.open(io.BytesIO(data)) as source:
            if formats[source.format][0] != declared_mime:
                raise InvalidMedia("Declared file type does not match its signature.")
    if declared_mime not in settings.storage_allowed_mime_types or (
        declared_mime == "application/pdf"
    ) != (extension == "pdf"):
        raise InvalidMedia("Declared file type does not match its signature or policy.")
    if len(clean) > settings.storage_max_bytes:
        raise InvalidMedia("Normalized file exceeds the size limit.")
    return ValidatedMedia(clean, mime, extension, hashlib.sha256(clean).hexdigest())
