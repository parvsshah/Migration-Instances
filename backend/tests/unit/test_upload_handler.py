import json

from functions.upload import handler


class FakeTable:
    def __init__(self):
        self.items = []

    def put_item(self, **kwargs):
        self.items.append(kwargs["Item"])


def event(**overrides):
    payload = {
        "file_name": "inventory.csv",
        "content_type": "text/csv",
        "file_size": 128,
        "region": "ap-south-1",
        "optimization_strategy": "standard",
        "headroom": 0.2,
    }
    payload.update(overrides)
    return payload


def test_upload_creates_presigned_job_and_returns_capability_token(monkeypatch):
    table = FakeTable()
    monkeypatch.setattr(handler, "get_table", lambda: table)
    monkeypatch.setattr(handler, "generate_presigned_put_url", lambda *a, **k: "https://s3.example/upload")

    response = handler.lambda_handler(event(), None)
    body = json.loads(response["body"])

    assert response["statusCode"] == 201
    assert body["upload_method"] == "PUT"
    assert body["upload_url"] == "https://s3.example/upload"
    assert len(body["access_token"]) >= 32
    assert table.items[0]["status"] == "awaiting_upload"
    assert str(table.items[0]["headroom"]) == "0.2"
    assert table.items[0]["access_token_hash"] != body["access_token"]
    assert table.items[0]["s3_key"].startswith("uploads/")


def test_upload_rejects_unsupported_extension(monkeypatch):
    monkeypatch.setattr(handler, "get_table", lambda: FakeTable())
    response = handler.lambda_handler(event(file_name="inventory.xls"), None)
    assert response["statusCode"] == 400


def test_upload_rejects_size_above_limit(monkeypatch):
    response = handler.lambda_handler(event(file_size=handler.MAX_UPLOAD_BYTES + 1), None)
    assert response["statusCode"] == 400


def test_upload_rejects_invalid_strategy():
    response = handler.lambda_handler(event(optimization_strategy="random"), None)
    assert response["statusCode"] == 400


def test_upload_rejects_invalid_headroom():
    response = handler.lambda_handler(event(headroom=1.5), None)
    assert response["statusCode"] == 400
