"""Retrieve results only when the caller presents the job's capability token."""
from __future__ import annotations

import logging
import os

from functions.common import verify_job_access
from functions.http_utils import parse_function_url_payload
from utils.response_utils import error_response, success_response
from utils.s3_utils import get_json

logger = logging.getLogger(__name__)
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))


def lambda_handler(event, context):
    event, http_error = parse_function_url_payload(event or {})
    if http_error:
        return http_error
    job, access_error = verify_job_access(event)
    if access_error:
        return access_error

    status = job.get("status")
    if status == "awaiting_upload":
        return error_response("Upload the inventory file before requesting results.", 409)
    if status in {"queued", "analyzing"}:
        message = "Analysis is queued and waiting for a worker." if status == "queued" else "Analysis is still running."
        return success_response({"job_id": job["job_id"], "status": status, "message": message}, 202)
    if status == "failed":
        return success_response({
            "job_id": job["job_id"],
            "status": "failed",
            "error": job.get("error") or "Analysis failed.",
        })
    if status != "completed" or not job.get("result_key"):
        return error_response("Results are not available for this job.", 404)

    try:
        result = get_json(job["result_key"])
        return success_response(result)
    except Exception:
        logger.exception("Unable to retrieve results for job %s", job.get("job_id"))
        return error_response("Unable to retrieve this analysis result right now.", 500)
