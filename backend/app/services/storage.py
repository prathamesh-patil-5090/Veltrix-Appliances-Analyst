from __future__ import annotations

import logging
from functools import lru_cache

import boto3
from botocore.client import BaseClient
from botocore.config import Config

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)


@lru_cache
def get_s3_client() -> BaseClient:
    settings = get_settings()
    kwargs: dict = {
        "service_name": "s3",
        "aws_access_key_id": settings.aws_access_key_id or None,
        "aws_secret_access_key": settings.aws_secret_access_key or None,
        "region_name": settings.aws_region or "auto",
        "config": Config(signature_version="s3v4"),
    }
    if settings.aws_endpoint_url_s3:
        kwargs["endpoint_url"] = settings.aws_endpoint_url_s3
    return boto3.client(**kwargs)


# Module-level alias expected by the assignment brief.
s3_client = None


def _client(settings: Settings | None = None) -> BaseClient:
    global s3_client
    if settings is not None:
        kwargs: dict = {
            "service_name": "s3",
            "aws_access_key_id": settings.aws_access_key_id or None,
            "aws_secret_access_key": settings.aws_secret_access_key or None,
            "region_name": settings.aws_region or "auto",
            "config": Config(signature_version="s3v4"),
        }
        if settings.aws_endpoint_url_s3:
            kwargs["endpoint_url"] = settings.aws_endpoint_url_s3
        return boto3.client(**kwargs)
    client = get_s3_client()
    s3_client = client
    return client


def upload_file_to_s3(
    file_bytes: bytes,
    object_key: str,
    content_type: str,
    *,
    settings: Settings | None = None,
) -> str:
    """Upload bytes to the configured bucket. Returns the object key."""
    cfg = settings or get_settings()
    client = _client(settings)
    client.put_object(
        Bucket=cfg.s3_bucket_name,
        Key=object_key,
        Body=file_bytes,
        ContentType=content_type or "application/octet-stream",
    )
    logger.info("Uploaded s3://%s/%s (%s bytes)", cfg.s3_bucket_name, object_key, len(file_bytes))
    return object_key


def get_presigned_download_url(
    object_key: str,
    expires_in: int = 300,
    *,
    filename: str | None = None,
    content_type: str | None = None,
    disposition: str = "attachment",
    settings: Settings | None = None,
) -> str:
    cfg = settings or get_settings()
    client = _client(settings)
    params: dict = {"Bucket": cfg.s3_bucket_name, "Key": object_key}
    if filename:
        safe = filename.replace('"', "").replace("\r", "").replace("\n", "")
        params["ResponseContentDisposition"] = f'{disposition}; filename="{safe}"'
    if content_type:
        params["ResponseContentType"] = content_type
    return client.generate_presigned_url(
        "get_object",
        Params=params,
        ExpiresIn=expires_in,
    )


def delete_file_from_s3(
    object_key: str,
    *,
    settings: Settings | None = None,
) -> None:
    cfg = settings or get_settings()
    client = _client(settings)
    client.delete_object(Bucket=cfg.s3_bucket_name, Key=object_key)
    logger.info("Deleted s3://%s/%s", cfg.s3_bucket_name, object_key)
