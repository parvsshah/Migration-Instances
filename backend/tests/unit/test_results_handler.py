import json

from functions.results import handler


def test_results_returns_result_document(monkeypatch):
    job = {"job_id": "b5a1a2c4-4a31-4f8a-a6e1-2e8c1e7d8f90", "status": "completed", "result_key": "results/key.json"}
    document = {"job_id": job["job_id"], "results": []}
    monkeypatch.setattr(handler, "verify_job_access", lambda event: (job, None))
    monkeypatch.setattr(handler, "get_json", lambda key: document)

    response = handler.lambda_handler({"job_id": job["job_id"], "access_token": "x" * 43}, None)
    assert response["statusCode"] == 200
    assert json.loads(response["body"]) == document


def test_results_reports_running_job(monkeypatch):
    job = {"job_id": "b5a1a2c4-4a31-4f8a-a6e1-2e8c1e7d8f90", "status": "analyzing"}
    monkeypatch.setattr(handler, "verify_job_access", lambda event: (job, None))
    response = handler.lambda_handler({}, None)
    assert response["statusCode"] == 202
    assert json.loads(response["body"])["status"] == "analyzing"


def test_results_does_not_read_s3_for_unauthorized_job(monkeypatch):
    error = {"statusCode": 404, "headers": {}, "body": "{}"}
    monkeypatch.setattr(handler, "verify_job_access", lambda event: (None, error))
    monkeypatch.setattr(handler, "get_json", lambda key: (_ for _ in ()).throw(AssertionError("must not read S3")))
    assert handler.lambda_handler({}, None) is error


def test_results_reports_queued_job(monkeypatch):
    job = {"job_id": "b5a1a2c4-4a31-4f8a-a6e1-2e8c1e7d8f90", "status": "queued"}
    monkeypatch.setattr(handler, "verify_job_access", lambda event: (job, None))
    response = handler.lambda_handler({"job_id": job["job_id"], "access_token": "x" * 43}, None)
    assert response["statusCode"] == 202
    assert json.loads(response["body"])["status"] == "queued"


def test_results_reports_failed_job_with_status_payload(monkeypatch):
    job = {
        "job_id": "b5a1a2c4-4a31-4f8a-a6e1-2e8c1e7d8f90",
        "status": "failed",
        "error": "The uploaded inventory is invalid.",
    }
    monkeypatch.setattr(handler, "verify_job_access", lambda event: (job, None))
    response = handler.lambda_handler({"job_id": job["job_id"], "access_token": "x" * 43}, None)
    assert response["statusCode"] == 200
    body = json.loads(response["body"])
    assert body["status"] == "failed"
    assert body["error"] == job["error"]
