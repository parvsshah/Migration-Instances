"""Helpers for parsing Lambda Function URL request events."""
from __future__ import annotations

import base64
import json

from utils.response_utils import error_response


def parse_function_url_payload(event: dict) -> tuple[dict, dict | None]:
    """Return (JSON payload, HTTP error response). Direct test invocations pass through."""
    if not isinstance(event, dict):
        return {}, error_response("Request event must be a JSON object.", 400)

    # Keep direct Lambda invocation useful for unit tests and operational checks.
    if "requestContext" not in event:
        return event, None

    http_context = (event.get("requestContext") or {}).get("http") or {}
    method = str(http_context.get("method") or "").upper()
    if method != "POST":
        return {}, error_response("Method not allowed. Use POST.", 405)

    body = event.get("body")
    if event.get("isBase64Encoded"):
        try:
            body = base64.b64decode(body or "", validate=True).decode("utf-8")
        except Exception:
            return {}, error_response("Request body is not valid base64-encoded UTF-8.", 400)

    if body in (None, ""):
        return {}, None

    try:
        payload = json.loads(body) if isinstance(body, str) else body
    except (TypeError, json.JSONDecodeError):
        return {}, error_response("Request body must contain valid JSON.", 400)

    if not isinstance(payload, dict):
        return {}, error_response("Request body must be a JSON object.", 400)
    return payload, None
