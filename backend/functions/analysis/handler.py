"""Queue analysis requests and consume SQS messages to run the mapping workflow."""
from __future__ import annotations

import json
import logging
import os
import time

import boto3
from botocore.exceptions import ClientError

from functions.common import (
    get_job,
    safe_error_message,
    utc_now,
    verify_job_access,
)
from functions.http_utils import parse_function_url_payload
from services.ec2_catalog_service import EC2CatalogError, get_instance_catalog
from services.mapping_service import map_inventory
from services.parser_service import parse_file, validate_records
from utils.dynamodb_utils import get_table
from utils.response_utils import error_response, success_response
from utils.s3_utils import get_file, put_json

logger = logging.getLogger(__name__)
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))
MAX_RECORDS_PER_JOB = int(os.getenv("MAX_RECORDS_PER_JOB", "100"))
MAX_ANALYSIS_ATTEMPTS = int(os.getenv("MAX_ANALYSIS_ATTEMPTS", "5"))
ANALYSIS_LEASE_SECONDS = int(os.getenv("ANALYSIS_LEASE_SECONDS", "1800"))
PUBLIC_USER_ID = "public"


class RetryableAnalysisError(RuntimeError):
    """Raised when a job should be retried by SQS instead of acknowledged."""


def _sqs_client():
    return boto3.client("sqs")


def _queue_url() -> str:
    value = os.getenv("ANALYSIS_QUEUE_URL")
    if not value:
        raise RuntimeError("ANALYSIS_QUEUE_URL is not configured")
    return value


def _response_for_existing_status(job: dict):
    status = job.get("status")
    if status == "completed":
        return success_response({"job_id": job["job_id"], "status": status, "summary": job.get("summary", {})})
    if status in {"queued", "analyzing"}:
        return success_response({"job_id": job["job_id"], "status": status, "message": "Analysis has already been queued."}, 202)
    if status == "failed":
        return error_response(job.get("error") or "This analysis job has failed. Upload the inventory again to retry.", 409)
    return None


def _transition_to_queued(job_id: str) -> None:
    now = utc_now()
    get_table().update_item(
        Key={"job_id": job_id, "user_id": PUBLIC_USER_ID},
        UpdateExpression="SET #status = :queued, updated_at = :updated, queued_at = :queued_at",
        ConditionExpression="#status = :awaiting_upload",
        ExpressionAttributeNames={"#status": "status"},
        ExpressionAttributeValues={
            ":queued": "queued",
            ":awaiting_upload": "awaiting_upload",
            ":updated": now,
            ":queued_at": now,
        },
    )


def _restore_upload_state(job_id: str) -> None:
    try:
        get_table().update_item(
            Key={"job_id": job_id, "user_id": PUBLIC_USER_ID},
            UpdateExpression="SET #status = :awaiting_upload, updated_at = :updated REMOVE queued_at",
            ConditionExpression="#status = :queued",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={":awaiting_upload": "awaiting_upload", ":queued": "queued", ":updated": utc_now()},
        )
    except Exception:
        logger.exception("Could not restore job %s after SQS enqueue failure", job_id)


def _enqueue_analysis(payload: dict) -> dict:
    job, access_error = verify_job_access(payload)
    if access_error:
        return access_error

    existing_response = _response_for_existing_status(job)
    if existing_response:
        return existing_response
    if job.get("status") != "awaiting_upload":
        return error_response("This job is not ready for analysis. Upload the inventory first.", 409)

    try:
        _transition_to_queued(job["job_id"])
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            refreshed_job = get_job(job["job_id"])
            if refreshed_job:
                response = _response_for_existing_status(refreshed_job)
                if response:
                    return response
            return error_response("This job changed while analysis was being queued. Refresh its status and try again.", 409)
        logger.exception("Unable to mark job %s as queued", job["job_id"])
        return error_response("Analysis could not be queued. Please try again.", 503)
    except Exception:
        logger.exception("Unable to mark job %s as queued", job["job_id"])
        return error_response("Analysis could not be queued. Please try again.", 503)

    try:
        _sqs_client().send_message(
            QueueUrl=_queue_url(),
            MessageBody=json.dumps({"job_id": job["job_id"]}),
        )
    except Exception:
        logger.exception("Unable to send analysis job %s to SQS", job["job_id"])
        _restore_upload_state(job["job_id"])
        return error_response("Analysis could not be queued. Please try again.", 503)

    return success_response({"job_id": job["job_id"], "status": "queued", "message": "Analysis was added to the processing queue."}, 202)


def _update_job(item: dict, **updates) -> None:
    """Update only requested attributes so attempt counters and leases are preserved."""
    values = dict(updates)
    values["updated_at"] = utc_now()
    names = {f"#field{index}": field for index, field in enumerate(values)}
    expression_values = {f":value{index}": value for index, value in enumerate(values.values())}
    assignments = [f"#field{index} = :value{index}" for index, _ in enumerate(values)]
    get_table().update_item(
        Key={"job_id": item["job_id"], "user_id": item.get("user_id", PUBLIC_USER_ID)},
        UpdateExpression="SET " + ", ".join(assignments),
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=expression_values,
    )
    item.update(values)


def _claim_job(job: dict) -> bool:
    """Claim a queued job, or reclaim an expired processing lease."""
    now = int(time.time())
    try:
        get_table().update_item(
            Key={"job_id": job["job_id"], "user_id": PUBLIC_USER_ID},
            UpdateExpression=(
                "SET #status = :analyzing, updated_at = :updated, "
                "lease_until = :lease, attempt_count = if_not_exists(attempt_count, :zero) + :one"
            ),
            ConditionExpression=(
                "#status = :queued OR "
                "(#status = :analyzing AND (attribute_not_exists(lease_until) OR lease_until < :now))"
            ),
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={
                ":queued": "queued",
                ":analyzing": "analyzing",
                ":updated": utc_now(),
                ":lease": now + ANALYSIS_LEASE_SECONDS,
                ":now": now,
                ":zero": 0,
                ":one": 1,
            },
        )
        job["status"] = "analyzing"
        job["lease_until"] = now + ANALYSIS_LEASE_SECONDS
        return True
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") != "ConditionalCheckFailedException":
            raise
        latest = get_job(job["job_id"])
        if latest and latest.get("status") in {"completed", "failed"}:
            return False
        raise RetryableAnalysisError("The job is already being processed; let the current worker finish.") from exc


def _mark_failed(job: dict, message: str) -> None:
    _update_job(job, status="failed", error=message, failed_at=utc_now(), lease_until=0)


def _process_analysis_job(job_id: str) -> None:
    job = get_job(job_id)
    if not job:
        logger.warning("SQS message references unknown job %s; acknowledging it", job_id)
        return
    if job.get("status") in {"completed", "failed"}:
        return
    if job.get("status") not in {"queued", "analyzing"}:
        _mark_failed(job, "This job was not queued for analysis. Upload the inventory and try again.")
        return

    if not _claim_job(job):
        return

    try:
        file_content = get_file(job["s3_key"])
        if not file_content:
            raise ValueError("The uploaded inventory file is empty or unavailable.")
        if len(file_content) > int(os.getenv("MAX_UPLOAD_BYTES", str(10 * 1024 * 1024))):
            raise ValueError("The uploaded file exceeds the configured maximum size.")

        records = parse_file(file_content, job["file_name"])
        if len(records) > MAX_RECORDS_PER_JOB:
            raise ValueError(f"The inventory contains {len(records)} records; the current limit is {MAX_RECORDS_PER_JOB}.")
        valid_records, validation_errors = validate_records(records)
        if not valid_records:
            raise ValueError("No valid server records were found. " + " | ".join(validation_errors[:5]))

        for record in valid_records:
            record.region = job["region"]
            record.optimization_strategy = job["optimization_strategy"]

        catalog = get_instance_catalog(job["region"])
        mapped_results = map_inventory(valid_records, catalog, headroom=float(job["headroom"]))
        completed_count = sum(1 for result in mapped_results if result.get("recommendation"))
        failed_count = len(mapped_results) - completed_count
        result_key = f"results/{job['job_id']}/result.json"
        completed_at = utc_now()
        result_document = {
            "job_id": job["job_id"],
            "status": "completed",
            "created_at": job["created_at"],
            "completed_at": completed_at,
            "region": job["region"],
            "optimization_strategy": job["optimization_strategy"],
            "headroom": float(job["headroom"]),
            "total_records": len(records),
            "valid_records": len(valid_records),
            "mapped_records": completed_count,
            "failed_records": failed_count,
            "validation_errors": validation_errors,
            "results": mapped_results,
        }
        put_json(result_key, result_document)
        summary = {
            "total_records": len(records),
            "valid_records": len(valid_records),
            "mapped_records": completed_count,
            "failed_records": failed_count,
            "validation_error_count": len(validation_errors),
        }
        _update_job(
            job,
            status="completed",
            result_key=result_key,
            summary=summary,
            completed_at=completed_at,
            error=None,
            lease_until=0,
        )
    except (ValueError, EC2CatalogError) as exc:
        message = safe_error_message(exc)
        try:
            _mark_failed(job, message)
        except Exception:
            logger.exception("Could not persist failed job status for %s", job_id)
            raise
    except Exception:
        logger.exception("Unexpected analysis failure for job %s; allowing SQS retry", job_id)
        try:
            _update_job(
                job,
                status="queued",
                error="A temporary processing error occurred. The job will be retried.",
                lease_until=0,
            )
        except Exception:
            logger.exception("Could not release analysis lease for %s", job_id)
        raise


def _fail_after_max_attempts(job_id: str) -> None:
    job = get_job(job_id)
    if not job or job.get("status") in {"completed", "failed"}:
        return
    try:
        _mark_failed(job, "Analysis failed after multiple processing attempts. Please upload the inventory again.")
    except Exception:
        logger.exception("Could not mark job %s as failed after retries", job_id)


def _handle_sqs_event(event: dict) -> dict:
    failures = []
    for record in event.get("Records", []):
        message_id = record.get("messageId")
        try:
            message = json.loads(record.get("body") or "{}")
            job_id = message.get("job_id") if isinstance(message, dict) else None
            if not isinstance(job_id, str) or not job_id:
                raise ValueError("SQS analysis message is missing job_id")
            _process_analysis_job(job_id)
        except Exception:
            logger.exception("SQS analysis message %s failed", message_id or "<unknown>")
            attributes = record.get("attributes") or {}
            try:
                receive_count = int(attributes.get("ApproximateReceiveCount", "1"))
            except (TypeError, ValueError):
                receive_count = 1
            try:
                message = json.loads(record.get("body") or "{}")
                job_id = message.get("job_id") if isinstance(message, dict) else None
                if job_id and receive_count >= MAX_ANALYSIS_ATTEMPTS:
                    _fail_after_max_attempts(job_id)
            except Exception:
                logger.exception("Could not inspect failed SQS message %s", message_id or "<unknown>")
            if message_id:
                failures.append({"itemIdentifier": message_id})
    return {"batchItemFailures": failures}


def lambda_handler(event, context):
    event = event or {}
    if isinstance(event, dict) and isinstance(event.get("Records"), list):
        return _handle_sqs_event(event)

    payload, http_error = parse_function_url_payload(event)
    if http_error:
        return http_error
    return _enqueue_analysis(payload)
