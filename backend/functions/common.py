"""Shared helpers for public, capability-token protected Lambda workflows."""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import re
import time
from datetime import datetime, timezone
from typing import Any

from utils.dynamodb_utils import get_table
from utils.response_utils import error_response

logger = logging.getLogger(__name__)

PUBLIC_USER_ID = "public"
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(10 * 1024 * 1024)))
JOB_TTL_SECONDS = int(os.getenv("JOB_TTL_SECONDS", str(24 * 60 * 60)))
JOB_ID_PATTERN = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$", re.I)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def valid_job_id(job_id: Any) -> bool:
    return isinstance(job_id, str) and bool(JOB_ID_PATTERN.fullmatch(job_id))


def get_job(job_id: str) -> dict | None:
    table_name = os.environ.get("TABLE_NAME")
    response = get_table(table_name).get_item(
        Key={"job_id": job_id, "user_id": PUBLIC_USER_ID},
        ConsistentRead=True,
    )
    return response.get("Item")


def save_job(item: dict) -> None:
    table_name = os.environ.get("TABLE_NAME")
    get_table(table_name).put_item(Item=item)


def verify_job_access(event: dict) -> tuple[dict | None, dict | None]:
    """Verify possession of a per-job secret; no account/login is required."""
    job_id = event.get("job_id")
    access_token = event.get("access_token")
    if not valid_job_id(job_id) or not isinstance(access_token, str) or len(access_token) < 32:
        return None, error_response("A valid job_id and access_token are required.", 400)

    try:
        item = get_job(job_id)
    except Exception:
        logger.exception("Unable to read job metadata")
        return None, error_response("Unable to verify job access right now.", 500)
    if not item:
        return None, error_response("Job not found or access denied.", 404)

    stored_hash = item.get("access_token_hash", "")
    if not hmac.compare_digest(stored_hash, token_digest(access_token)):
        return None, error_response("Job not found or access denied.", 404)

    expires_at = int(item.get("expires_at", 0))
    if expires_at and expires_at < int(time.time()):
        return None, error_response("This job has expired. Please upload the inventory again.", 410)
    return item, None


def safe_error_message(exc: Exception) -> str:
    """Return a client-safe error; never expose AWS response bodies or stack traces."""
    message = str(exc).strip()
    if isinstance(exc, (ValueError, json.JSONDecodeError)):
        return message[:500] or "The request could not be processed."
    return "The analysis could not be completed. Please try again."
