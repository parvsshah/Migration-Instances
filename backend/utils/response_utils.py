"""Consistent JSON responses. CORS is configured on each Lambda Function URL."""
from __future__ import annotations

import json
from typing import Any


def success_response(body: dict[str, Any], status_code: int = 200) -> dict:
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json; charset=utf-8"},
        "body": json.dumps(body, default=str),
    }


def error_response(message: str, status_code: int = 400, details: dict | None = None) -> dict:
    body: dict[str, Any] = {"error": message}
    if details:
        body["details"] = details
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json; charset=utf-8"},
        "body": json.dumps(body, default=str),
    }
