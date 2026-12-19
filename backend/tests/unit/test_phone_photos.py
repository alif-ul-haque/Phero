"""Photos as a phone sends them: turned by a tag, with a time without a time zone."""

from __future__ import annotations

import io
from datetime import UTC, datetime

from PIL import Image

from phero.domain.services.integrity import with_zone
from phero.infrastructure.storage.image_sanitizer import PillowImageSanitizer

ORIENTATION, TURN_RIGHT = 0x0112, 6


def test_a_photo_taken_upright_is_stored_upright() -> None:
    picture = Image.new("RGB", (40, 20), "white")
    picture.paste("black", (0, 0, 20, 20))  # the left half as the sensor saw it
    exif = Image.Exif()
    exif[ORIENTATION] = TURN_RIGHT
    raw = io.BytesIO()
    picture.save(raw, "JPEG", exif=exif)

    clean = PillowImageSanitizer().sanitize(raw.getvalue(), max_bytes=10_000)

    assert (clean.width, clean.height) == (20, 40)
    with Image.open(io.BytesIO(clean.data)) as stored:
        top, bottom = stored.convert("L").getpixel((10, 5)), stored.convert("L").getpixel((10, 35))
        assert not stored.getexif()
    assert isinstance(top, int) and isinstance(bottom, int)
    assert top < 50 and bottom > 200


def test_a_photo_time_without_a_zone_is_dhaka_time() -> None:
    noon = datetime(2026, 12, 19, 12, 0)
    assert with_zone(noon) == datetime(2026, 12, 19, 6, 0, tzinfo=UTC)
    aware = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)
    assert with_zone(aware) is aware
    assert with_zone(None) is None
