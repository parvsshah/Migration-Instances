"""S3 helpers for private inventory uploads and result objects."""
from __future__ import annotations

import json
import os
from typing import Optional

import boto3


class S3OperationError(RuntimeError):
    """Raised when an S3 operation fails."""


def get_s3_client():
    return boto3.client("s3", region_name=os.environ.get("AWS_REGION", os.environ.get("DEFAULT_REGION", "ap-south-1")))


def _bucket_name(bucket_name: str | None = None) -> str:
    name = bucket_name or os.environ.get("BUCKET_NAME")
    if not name:
        raise S3OperationError("BUCKET_NAME environment variable is not configured")
    return name


def upload_file(file_content: bytes, key: str, bucket_name: str = None, content_type: str = "application/octet-stream") -> bool:
    try:
        get_s3_client().put_object(Bucket=_bucket_name(bucket_name), Key=key, Body=file_content, ContentType=content_type)
        return True
    except Exception as exc:
        raise S3OperationError("Unable to store the uploaded object in S3") from exc


def get_file(key: str, bucket_name: str = None) -> Optional[bytes]:
    try:
        response = get_s3_client().get_object(Bucket=_bucket_name(bucket_name), Key=key)
        return response["Body"].read()
    except Exception as exc:
        raise S3OperationError("Unable to read the requested object from S3") from exc


def put_json(key: str, value: dict, bucket_name: str = None) -> None:
    try:
        body = json.dumps(value, separators=(",", ":"), default=str).encode("utf-8")
        get_s3_client().put_object(
            Bucket=_bucket_name(bucket_name), Key=key, Body=body,
            ContentType="application/json; charset=utf-8",
        )
    except Exception as exc:
        raise S3OperationError("Unable to store analysis results in S3") from exc


def get_json(key: str, bucket_name: str = None) -> dict:
    try:
        response = get_s3_client().get_object(Bucket=_bucket_name(bucket_name), Key=key)
        return json.loads(response["Body"].read().decode("utf-8"))
    except Exception as exc:
        raise S3OperationError("Unable to retrieve analysis results from S3") from exc


def generate_presigned_put_url(
    key: str,
    *,
    content_type: str,
    content_length: int,
    expiration: int = 900,
    bucket_name: str = None,
) -> str:
    try:
        return get_s3_client().generate_presigned_url(
            "put_object",
            Params={
                "Bucket": _bucket_name(bucket_name),
                "Key": key,
                "ContentType": content_type,
                "ContentLength": content_length,
            },
            ExpiresIn=expiration,
            HttpMethod="PUT",
        )
    except Exception as exc:
        raise S3OperationError("Unable to create an upload URL") from exc


def generate_presigned_url(key: str, expiration: int = 3600, bucket_name: str = None) -> Optional[str]:
    try:
        return get_s3_client().generate_presigned_url(
            "get_object", Params={"Bucket": _bucket_name(bucket_name), "Key": key}, ExpiresIn=expiration
        )
    except Exception as exc:
        raise S3OperationError("Unable to create a download URL") from exc
