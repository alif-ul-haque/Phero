"""S3 / MinIO ObjectStorage adapter. The photos reach the browser through the API."""

from __future__ import annotations

import asyncio
from typing import Any

import boto3
from botocore.config import Config as BotoConfig
from botocore.exceptions import ClientError

from phero.domain.errors import NotFoundError
from phero.infrastructure.storage.signed_links import SignedLinks


class S3ObjectStorage(SignedLinks):
    """ObjectStorage implementation backed by MinIO or Amazon S3 via boto3."""

    def __init__(
        self,
        *,
        endpoint_url: str,
        bucket: str,
        access_key: str,
        secret_key: str,
        link_secret: str,
        region_name: str = "us-east-1",
    ) -> None:
        super().__init__(secret=link_secret)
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
