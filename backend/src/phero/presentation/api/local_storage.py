"""Serves drop-off photos from disk when there is no MinIO/S3 (offline demo, FR-OPS-04)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from phero.container import Container
from phero.domain.errors import NotFoundError
from phero.presentation.deps import get_container

router = APIRouter(include_in_schema=False)


@router.get("/local-storage/{key:path}")
async def read_local_photo(
    key: str,
    container: Annotated[Container, Depends(get_container)],
    expires: Annotated[int, Query()],
    signature: Annotated[str, Query(max_length=64)],
) -> Response:
    """Return one photo for a signed, short-lived link (NFR-SEC-06)."""
    if container.local_files is None:
        raise NotFoundError("Not found.")
    data = await container.local_files.read_signed(key, expires=expires, signature=signature)
    return Response(
        data,
        media_type="image/jpeg",
        headers={"Cache-Control": "private, max-age=600", "X-Content-Type-Options": "nosniff"},
    )
