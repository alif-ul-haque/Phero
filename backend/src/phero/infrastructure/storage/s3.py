"""S3 / MinIO ObjectStorage adapter with <=15-min presigned URLs (NFR-SEC-06)."""

from __future__ import annotations

import asyncio
from typing import Any

import boto3
from botocore.config import Config as BotoConfig
from botocore.exceptions import ClientError

from phero.domain.errors import NotFoundError

MAX_PRESIGN_TTL_S = 900


class S3ObjectStorage:
    """ObjectStorage implementation backed by MinIO or Amazon S3 via boto3."""

    def __init__(
        self,
        *,
        endpoint_url: str,
        bucket: str,
        access_key: str,
        secret_key: str,
        region_name: str = "us-east-1",
    ) -> None:
        self._bucket = bucket
        self._client: Any = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region_name,
            config=BotoConfig(signature_version="s3v4"),
        )

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        def _put() -> None:
            self._client.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
            )

        await asyncio.to_thread(_put)

    async def get(self, key: str) -> bytes:
        def _get() -> bytes:
            try:
                resp = self._client.get_object(Bucket=self._bucket, Key=key)
                body: bytes = resp["Body"].read()
                return body
            except ClientError as exc:
                err_code = str(exc.response.get("Error", {}).get("Code", ""))
                if err_code in {"NoSuchKey", "404", "NotFound"}:
                    raise NotFoundError(f"Object not found: {key}") from exc
                raise

        return await asyncio.to_thread(_get)

    async def presign_get(self, key: str, ttl_s: int = 900) -> str:
        if ttl_s <= 0 or ttl_s > MAX_PRESIGN_TTL_S:
            raise ValueError(f"Presigned URL ttl_s must be between 1 and {MAX_PRESIGN_TTL_S}")

        def _presign() -> str:
            url: str = self._client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self._bucket, "Key": key},
                ExpiresIn=ttl_s,
            )
            return url

        return await asyncio.to_thread(_presign)
