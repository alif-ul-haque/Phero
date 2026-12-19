"""Server-side image sniffing, decompression-bomb guard, and EXIF-stripping re-encode."""

from __future__ import annotations

import hashlib
import io

from PIL import Image, ImageOps, UnidentifiedImageError

from phero.application.ports.pipeline import SanitizedImage
from phero.domain.errors import PayloadTooLargeError, ValidationError

_ALLOWED_FORMATS: frozenset[str] = frozenset({"JPEG", "PNG", "WEBP"})
_MAX_IMAGE_PIXELS = 25_000_000


class PillowImageSanitizer:
    """Validates uploaded photos and re-encodes them as clean metadata-free JPEG (NFR-SEC-04)."""

    def sanitize(self, raw: bytes, *, max_bytes: int) -> SanitizedImage:
        if not raw:
            raise ValidationError(
                "Uploaded photo file is empty.",
                code="INVALID_IMAGE",
                title="Invalid image",
            )
        if len(raw) > max_bytes:
            raise PayloadTooLargeError(
                f"Uploaded photo exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
                code="PAYLOAD_TOO_LARGE",
                title="Image too large",
            )

        sha256_hex = hashlib.sha256(raw).hexdigest()
        Image.MAX_IMAGE_PIXELS = _MAX_IMAGE_PIXELS

        try:
            with Image.open(io.BytesIO(raw)) as img:
                fmt = (img.format or "").upper()
                if fmt not in _ALLOWED_FORMATS:
                    raise ValidationError(
                        "Unsupported image format. Allowed formats: JPEG, PNG, WebP.",
                        code="INVALID_IMAGE",
                        title="Unsupported image format",
                    )
                # Phones store the photo as the sensor saw it, plus a tag that says how to turn it.
                rgb = ImageOps.exif_transpose(img).convert("RGB")
                width, height = rgb.size
                out = io.BytesIO()
                # Saving a fresh RGB image without passing exif= strips all EXIF/metadata.
                rgb.save(out, format="JPEG", quality=85, optimize=True)
                sanitized_bytes = out.getvalue()
        except (ValidationError, PayloadTooLargeError):
            raise
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
            raise ValidationError(
                "Uploaded file is not a valid image.",
                code="INVALID_IMAGE",
                title="Invalid image",
            ) from exc

        return SanitizedImage(
            data=sanitized_bytes,
            content_type="image/jpeg",
            sha256=sha256_hex,
            width=width,
            height=height,
        )
