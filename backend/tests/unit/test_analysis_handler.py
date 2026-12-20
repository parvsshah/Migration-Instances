import json
from decimal import Decimal
from types import SimpleNamespace

from functions.analysis import handler


class FakeTable:
    def __init__(self):
        self.items = []
        self.status = "queued"
        self.attributes = {}

    def update_item(self, **kwargs):
        expression = kwargs.get("UpdateExpression", "")
        values = kwargs.get("ExpressionAttributeValues", {})
        names = kwargs.get("ExpressionAttributeNames", {})
        if ":awaiting_upload" in values and "ConditionExpression" in kwargs and "#status = :awaiting_upload" in kwargs["ConditionExpression"]:
            self.status = "queued"
        if "SET #status = :analyzing" in expression:
            self.status = "analyzing"
        for placeholder, field in names.items():
            value_match = None
            index = placeholder.removeprefix("#field")
            if index.isdigit():
                value_match = values.get(f":value{index}")
            if value_match is not None or f":value{index}" in values:
                self.attributes[field] = value_match
                if field == "status":
                    self.status = value_match
        return {}

    def put_item(self, **kwargs):
        item = kwargs["Item"].copy()
        self.items.append(item)
        self.status = item.get("status", self.status)


def make_job():
    return {
        "job_id": "b5a1a2c4-4a31-4f8a-a6e1-2e8c1e7d8f90",
        "user_id": "public",
        "status": "queued",
        "s3_key": "uploads/job/inventory.csv",
        "file_name": "inventory.csv",
        "region": "ap-south-1",
        "optimization_strategy": "cost_optimized",
        "headroom": Decimal("0.2"),
        "created_at": "2026-01-01T00:00:00+00:00",
    }


def test_analysis_worker_processes_sqs_job_and_persists_result(monkeypatch):
    table = FakeTable()
    job = make_job()
    monkeypatch.setattr(handler, "get_job", lambda job_id: job)
    monkeypatch.setattr(handler, "get_table", lambda: table)
    monkeypatch.setattr(handler, "get_file", lambda key: b"inventory")
    record = SimpleNamespace(region=None, optimization_strategy=None)
    monkeypatch.setattr(handler, "parse_file", lambda content, name: [record])
    monkeypatch.setattr(handler, "validate_records", lambda records: (records, []))
    monkeypatch.setattr(handler, "get_instance_catalog", lambda region: ["catalog-item"])
    monkeypatch.setattr(handler, "map_inventory", lambda records, catalog, headroom: [{"server_id": "srv-1", "recommendation": {"instance_type": "m7i.large"}}])
    stored = {}
    monkeypatch.setattr(handler, "put_json", lambda key, value: stored.update({key: value}))

    handler._process_analysis_job(job["job_id"])

    assert record.region == "ap-south-1"
    assert record.optimization_strategy == "cost_optimized"
    assert list(stored.values())[0]["mapped_records"] == 1
    assert list(stored.values())[0]["headroom"] == 0.2
    assert table.status == "completed"
    assert table.attributes["status"] == "completed"
    assert table.attributes["lease_until"] == 0


def test_analysis_worker_marks_invalid_inventory_failed(monkeypatch):
    table = FakeTable()
    job = make_job()
    monkeypatch.setattr(handler, "get_job", lambda job_id: job)
    monkeypatch.setattr(handler, "get_table", lambda: table)
    monkeypatch.setattr(handler, "get_file", lambda key: b"data")
    monkeypatch.setattr(handler, "parse_file", lambda content, name: [object()])
    monkeypatch.setattr(handler, "validate_records", lambda records: ([], ["Record 1 is invalid"]))

    handler._process_analysis_job(job["job_id"])
    assert table.status == "failed"
    assert table.attributes["status"] == "failed"
    assert "No valid server records" in table.attributes["error"]


def test_analysis_function_url_enqueues_only_job_id(monkeypatch):
    table = FakeTable()
    job = {"job_id": "b5a1a2c4-4a31-4f8a-a6e1-2e8c1e7d8f90", "status": "awaiting_upload"}
    monkeypatch.setattr(handler, "verify_job_access", lambda payload: (job, None))
    monkeypatch.setattr(handler, "get_table", lambda: table)
    monkeypatch.setattr(handler, "get_job", lambda job_id: {**job, "status": table.status})
    monkeypatch.setenv("ANALYSIS_QUEUE_URL", "https://sqs.us-east-1.amazonaws.com/123/queue")

    class FakeSqs:
        message = None
        def send_message(self, **kwargs):
            self.message = kwargs
            return {"MessageId": "message-1"}

    fake_sqs = FakeSqs()
    monkeypatch.setattr(handler, "_sqs_client", lambda: fake_sqs)

    response = handler._enqueue_analysis({"job_id": job["job_id"], "access_token": "s" * 40})
    body = json.loads(response["body"])

    assert response["statusCode"] == 202
    assert body["status"] == "queued"
    assert json.loads(fake_sqs.message["MessageBody"]) == {"job_id": job["job_id"]}
    assert "access_token" not in fake_sqs.message["MessageBody"]


def test_sqs_handler_reports_failed_records_for_retry(monkeypatch):
    def fail(job_id):
        raise RuntimeError("temporary AWS error")

    monkeypatch.setattr(handler, "_process_analysis_job", fail)
    event = {
        "Records": [{
            "messageId": "msg-1",
            "body": json.dumps({"job_id": "job-1"}),
            "attributes": {"ApproximateReceiveCount": "1"},
        }]
    }
    result = handler._handle_sqs_event(event)
    assert result == {"batchItemFailures": [{"itemIdentifier": "msg-1"}]}
