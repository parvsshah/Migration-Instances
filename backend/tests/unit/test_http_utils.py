import base64
import json

from functions.http_utils import parse_function_url_payload


def test_function_url_event_parses_json_body():
    event = {
        "requestContext": {"http": {"method": "POST"}},
        "body": json.dumps({"region": "us-east-1"}),
        "isBase64Encoded": False,
    }
    payload, error = parse_function_url_payload(event)
    assert payload == {"region": "us-east-1"}
    assert error is None


def test_function_url_event_parses_base64_body():
    body = base64.b64encode(b'{"job_id":"abc"}').decode("ascii")
    payload, error = parse_function_url_payload({
        "requestContext": {"http": {"method": "POST"}},
        "body": body,
        "isBase64Encoded": True,
    })
    assert payload == {"job_id": "abc"}
    assert error is None


def test_function_url_rejects_non_post():
    payload, error = parse_function_url_payload({"requestContext": {"http": {"method": "GET"}}})
    assert payload == {}
    assert error["statusCode"] == 405


def test_direct_lambda_payload_remains_supported():
    source = {"region": "us-east-1"}
    payload, error = parse_function_url_payload(source)
    assert payload is source
    assert error is None
