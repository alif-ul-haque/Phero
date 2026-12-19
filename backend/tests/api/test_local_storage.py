"""Photos are served only through a signed link that has not expired (NFR-SEC-06)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from phero.config import Settings
from phero.container import Container
from phero.domain.errors import NotFoundError
from phero.infrastructure.storage.local import LocalDiskStorage
from phero.infrastructure.storage.s3 import S3ObjectStorage
from phero.presentation.main import create_app
from tests.fakes.storage import FakeObjectStorage

KEY = "dropoffs/1/mat_0.jpg"


def _client(storage: LocalDiskStorage | S3ObjectStorage | FakeObjectStorage) -> TestClient:
    settings = Settings(app_env="test")
    return TestClient(create_app(container=Container.from_settings(settings, storage=storage)))


async def test_signed_link_serves_the_photo_and_a_changed_link_does_not(tmp_path: Path) -> None:
    storage = LocalDiskStorage(root_dir=tmp_path, secret="s" * 32)
    await storage.put(KEY, b"photo", "image/jpeg")
    await storage.put("dropoffs/2/mat_0.jpg", b"other", "image/jpeg")
    link = await storage.presign_get(KEY)

    client = _client(storage)
    good = client.get(link)
    assert (good.status_code, good.content) == (200, b"photo")
    assert good.headers["content-type"] == "image/jpeg"

    assert client.get(link.replace("dropoffs/1", "dropoffs/2")).status_code == 404
    assert client.get(link[:-1] + ("0" if link[-1] != "0" else "1")).status_code == 404
    assert client.get(link.split("?")[0]).status_code == 422


async def test_link_stops_working_after_its_time(tmp_path: Path) -> None:
    now = 1000.0
    storage = LocalDiskStorage(root_dir=tmp_path, secret="s" * 32, clock=lambda: now)
    await storage.put(KEY, b"photo", "image/jpeg")
    link = await storage.presign_get(KEY, ttl_s=60)
    signature = link.rsplit("=", 1)[1]
    assert await storage.read_signed(KEY, expires=1060, signature=signature) == b"photo"
    now = 1061.0
    with pytest.raises(NotFoundError):
        await storage.read_signed(KEY, expires=1060, signature=signature)


def test_no_local_photos_when_the_storage_is_not_a_folder() -> None:
    answer = _client(FakeObjectStorage()).get(f"/local-storage/{KEY}?expires=1&signature=x")
    assert answer.status_code == 404


async def test_photos_in_minio_come_through_the_api(monkeypatch: pytest.MonkeyPatch) -> None:
    """On the server, MinIO has an address that only the server can reach."""
    storage = S3ObjectStorage(
        endpoint_url="http://minio:9000",
        bucket="photos",
        access_key="a",
        secret_key="b",
        link_secret="s" * 32,
    )

    async def get(key: str) -> bytes:
        return key.encode()

    monkeypatch.setattr(storage, "get", get)
    link = await storage.presign_get(KEY)
    assert link.startswith("/local-storage/")
    client = _client(storage)
    assert client.get(link).content == KEY.encode()
    assert client.get(link.replace("dropoffs/1", "dropoffs/2")).status_code == 404
