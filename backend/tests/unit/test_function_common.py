from functions import common


def test_token_digest_is_sha256_hex():
    digest = common.token_digest("a" * 43)
    assert len(digest) == 64
    assert digest == common.token_digest("a" * 43)


def test_verify_job_access_accepts_correct_capability(monkeypatch):
    token = "t" * 43
    job = {
        "job_id": "b5a1a2c4-4a31-4f8a-a6e1-2e8c1e7d8f90",
        "access_token_hash": common.token_digest(token),
        "expires_at": 9999999999,
    }
    monkeypatch.setattr(common, "get_job", lambda job_id: job)
    found, error = common.verify_job_access({"job_id": job["job_id"], "access_token": token})
    assert found is job
    assert error is None


def test_verify_job_access_hides_wrong_token_as_not_found(monkeypatch):
    token = "t" * 43
    job = {
        "job_id": "b5a1a2c4-4a31-4f8a-a6e1-2e8c1e7d8f90",
        "access_token_hash": common.token_digest(token),
        "expires_at": 9999999999,
    }
    monkeypatch.setattr(common, "get_job", lambda job_id: job)
    found, error = common.verify_job_access({"job_id": job["job_id"], "access_token": "x" * 43})
    assert found is None
    assert error["statusCode"] == 404


def test_verify_job_access_rejects_malformed_job_id():
    found, error = common.verify_job_access({"job_id": "not-a-uuid", "access_token": "x" * 43})
    assert found is None
    assert error["statusCode"] == 400


def test_verify_job_access_rejects_expired_job(monkeypatch):
    token = "t" * 43
    job = {
        "job_id": "b5a1a2c4-4a31-4f8a-a6e1-2e8c1e7d8f90",
        "access_token_hash": common.token_digest(token),
        "expires_at": 1,
    }
    monkeypatch.setattr(common, "get_job", lambda job_id: job)
    found, error = common.verify_job_access({"job_id": job["job_id"], "access_token": token})
    assert found is None
    assert error["statusCode"] == 410
