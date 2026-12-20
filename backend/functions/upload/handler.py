"""Create a short-lived presigned S3 upload URL and a capability-protected job."""
from __future__ import annotations

import logging
import os
import re
import secrets
import time
from decimal import Decimal
import uuid
from pathlib import PurePath

from functions.common import JOB_TTL_SECONDS, MAX_UPLOAD_BYTES, PUBLIC_USER_ID, token_digest, utc_now
from functions.http_utils import parse_function_url_payload
from utils.constants import DEFAULT_HEADROOM, DEFAULT_REGION
from utils.dynamodb_utils import get_table
from boto3.dynamodb.conditions import Attr
from utils.response_utils import error_response, success_response
from utils.s3_utils import generate_presigned_put_url

logger = logging.getLogger(__name__)
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))

ALLOWED_TYPES = {
    ".csv": {"text/csv", "application/csv", "application/vnd.ms-excel"},
    ".xlsx": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"},
    ".json": {"application/json", "text/json"},
}
VALID_STRATEGIES = {"standard", "performance_optimized", "cost_optimized"}
REGION_PATTERN = re.compile(r"^[a-z]{2}(?:-gov)?-[a-z]+-\d$", re.I)


def lambda_handler(event, context):
    event, http_error = parse_function_url_payload(event or {})
    if http_error:
        return http_error
    file_name = event.get("file_name")
    content_type = event.get("content_type")
    try:
        file_size = int(event.get("file_size", 0))
    except (TypeError, ValueError):
        return error_response("file_size must be an integer number of bytes.", 400)

    if not isinstance(file_name, str) or not file_name.strip():
        return error_response("file_name is required.", 400)
    safe_name = PurePath(file_name.replace("\\", "/")).name
    extension = PurePath(safe_name).suffix.lower()
    if extension not in ALLOWED_TYPES:
        return error_response("Unsupported file format. Upload CSV, XLSX, or JSON.", 400)
    if not isinstance(content_type, str) or content_type not in ALLOWED_TYPES[extension]:
        return error_response("The file content_type does not match a supported inventory format.", 400)
    if file_size < 1 or file_size > MAX_UPLOAD_BYTES:
        return error_response(f"file_size must be between 1 byte and {MAX_UPLOAD_BYTES} bytes.", 400)

    region = event.get("region") or os.getenv("DEFAULT_REGION", DEFAULT_REGION)
    if not isinstance(region, str) or not REGION_PATTERN.fullmatch(region):
        return error_response("A valid AWS region code is required.", 400)
    strategy = str(event.get("optimization_strategy", "standard")).strip().lower().replace("-", "_").replace(" ", "_")
    strategy_aliases = {"performance": "performance_optimized", "cost": "cost_optimized"}
    strategy = strategy_aliases.get(strategy, strategy)
    if strategy not in VALID_STRATEGIES:
        return error_response("optimization_strategy must be standard, performance_optimized, or cost_optimized.", 400)
    try:
        headroom = float(event.get("headroom", DEFAULT_HEADROOM))
    except (TypeError, ValueError):
        return error_response("headroom must be a number between 0 and 1.", 400)
    if not 0 <= headroom <= 1:
        return error_response("headroom must be between 0 and 1 (0% to 100%).", 400)

    job_id = str(uuid.uuid4())
    access_token = secrets.token_urlsafe(32)
    s3_key = f"uploads/{job_id}/{safe_name}"
    expires_in = 900
    try:
        upload_url = generate_presigned_put_url(
            s3_key, content_type=content_type, content_length=file_size, expiration=expires_in
        )
        now = int(time.time())
        item = {
            "job_id": job_id,
            "user_id": PUBLIC_USER_ID,
            "status": "awaiting_upload",
            "file_name": safe_name,
            "content_type": content_type,
            "file_size": file_size,
            "s3_key": s3_key,
            "region": region,
            "optimization_strategy": strategy,
            "headroom": Decimal(str(headroom)),
            "access_token_hash": token_digest(access_token),
            "created_at": utc_now(),
            "updated_at": utc_now(),
            "expires_at": now + JOB_TTL_SECONDS,
            "ttl": now + JOB_TTL_SECONDS,
        }
        get_table().put_item(Item=item, ConditionExpression=Attr("job_id").not_exists())
        return success_response({
            "job_id": job_id,
            "access_token": access_token,
            "upload_url": upload_url,
            "upload_method": "PUT",
            "upload_headers": {"Content-Type": content_type},
            "s3_key": s3_key,
            "expires_in": expires_in,
            "status": item["status"],
        }, 201)
    except Exception:
        logger.exception("Unable to create upload job")
        return error_response("Unable to create an upload job right now. Check the Lambda S3 and DynamoDB permissions.", 500)
