import json

from functions.catalog import handler
from models.server_record import EC2Instance


def test_catalog_handler_returns_normalized_catalog(monkeypatch):
    monkeypatch.setattr(
        handler,
        "get_instance_catalog",
        lambda region, refresh=False: [
            EC2Instance(instance_type="m7i.large", vcpu=2, memory_gb=8)
        ],
    )
    response = handler.lambda_handler({"region": "ap-south-1"}, None)
    body = json.loads(response["body"])
    assert response["statusCode"] == 200
    assert body["region"] == "ap-south-1"
    assert body["count"] == 1
    assert body["instances"][0]["instance_type"] == "m7i.large"


def test_catalog_handler_rejects_invalid_region(monkeypatch):
    def fail(region, refresh=False):
        raise ValueError("A valid AWS region is required")

    monkeypatch.setattr(handler, "get_instance_catalog", fail)
    response = handler.lambda_handler({"region": " "}, None)
    assert response["statusCode"] == 400
    assert "region" in json.loads(response["body"])["error"]
