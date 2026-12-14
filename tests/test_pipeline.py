
import json

import pytest
import requests

import pipeline


_DEFAULT_METADATA = object()


def make_asset(
    asset_id="ast-101",
    tenant_id="Tenant_A",
    risk_score=85,
    metadata=_DEFAULT_METADATA,
):
    if metadata is _DEFAULT_METADATA:
        metadata = {"region": "us-east-1"}

    return {
        "asset_id": asset_id,
        "name": "Production Server",
        "tenant_id": tenant_id,
        "owner_id": "own-1",
        "provider": "AWS",
        "risk_score": risk_score,
        "metadata": metadata,
    }


# 1. Database initialization

def test_db_initializes_owners(tmp_path):
    conn = pipeline.init_db(str(tmp_path / "test.db"))

    assert conn.execute(
        "SELECT COUNT(*) FROM asset_owners"
    ).fetchone()[0] == 3

    conn.close()


# 2. Asset table primary key

def test_asset_id_is_primary_key(tmp_path):
    conn = pipeline.init_db(str(tmp_path / "test.db"))

    columns = conn.execute(
        "PRAGMA table_info(cloud_assets)"
    ).fetchall()

    asset_id = next(c for c in columns if c[1] == "asset_id")

    assert asset_id[5] == 1

    conn.close()


# 3. PII and secret sanitization

def test_clean_record_removes_sensitive_data():
    raw = make_asset(
        metadata={
            "region": "us-east-1",
            "api_key": "sk-live-998877665544",
            "contact_email": "alice.admin@acme.com",
            "description": "Contact alice.admin@acme.com",
        }
    )

    cleaned = pipeline.clean_record(raw)

    metadata = json.loads(cleaned["raw_metadata"])
    serialized = cleaned["raw_metadata"]

    assert "sk-live-" not in serialized
    assert "alice.admin@acme.com" not in serialized
    assert "api_key" not in metadata
    assert metadata["contact_email"] == "[REDACTED_EMAIL]"


# 4. Nested JSON secret sanitization

def test_nested_json_secret_is_removed():
    raw = make_asset(
        metadata={
            "region": "eastus",
            "raw_config": json.dumps({
                "secret_token": "tok_secret_xyz123",
                "environment": "production",
            }),
        }
    )

    cleaned = pipeline.clean_record(raw)
    serialized = cleaned["raw_metadata"]

    assert "tok_secret_xyz123" not in serialized
    assert "secret_token" not in serialized
    assert "production" in serialized


# 5. Tenant normalization

def test_tenant_id_is_normalized():
    cleaned = pipeline.clean_record(
        make_asset(tenant_id="  TENANT_A  ")
    )

    assert cleaned["tenant_id"] == "tenant_a"


# 6. Missing metadata and risk score

def test_missing_metadata_and_risk_score():
    raw = make_asset(
        risk_score=None,
        metadata=None,
    )

    cleaned = pipeline.clean_record(raw)

    assert cleaned["risk_score"] is None
    assert cleaned["region"] is None
    assert json.loads(cleaned["raw_metadata"]) == {}


# 7. String risk score

def test_string_risk_score_is_converted():
    cleaned = pipeline.clean_record(
        make_asset(risk_score="42")
    )

    assert cleaned["risk_score"] == 42


# 8. Invalid risk scores

@pytest.mark.parametrize(
    "value",
    [
        "invalid",
        -1,
        101,
        42.5,
        float("nan"),
        float("inf"),
        True,
    ],
)
def test_invalid_risk_scores_become_none(value):
    assert pipeline.parse_risk_score(value) is None


# 9. Duplicate asset update

def test_duplicate_asset_updates_existing_record(tmp_path):
    conn = pipeline.init_db(str(tmp_path / "test.db"))

    first = pipeline.clean_record(
        make_asset(risk_score=85)
    )

    updated = pipeline.clean_record(
        make_asset(risk_score=92)
    )

    pipeline.save_assets(conn, [first])
    pipeline.save_assets(conn, [updated])

    result = conn.execute("""
        SELECT COUNT(*), MAX(risk_score)
        FROM cloud_assets
        WHERE asset_id = 'ast-101'
    """).fetchone()

    assert result == (1, 92)

    conn.close()


# 10. Pipeline database idempotency

def test_save_assets_is_idempotent(tmp_path):
    conn = pipeline.init_db(str(tmp_path / "test.db"))

    records = [
        pipeline.clean_record(
            make_asset("ast-101", "Tenant_A", 92)
        ),
        pipeline.clean_record(
            make_asset("ast-102", "tenant_a", "42")
        ),
        pipeline.clean_record(
            make_asset("ast-103", "Tenant_B", None)
        ),
        pipeline.clean_record(
            make_asset("ast-104", "tenant_b", 60)
        ),
    ]

    pipeline.save_assets(conn, records)
    pipeline.save_assets(conn, records)

    count = conn.execute(
        "SELECT COUNT(*) FROM cloud_assets"
    ).fetchone()[0]

    assert count == 4

    conn.close()


# 11. Correct tenant risk summary join

def test_tenant_risk_summary(tmp_path):
    conn = pipeline.init_db(str(tmp_path / "test.db"))

    records = [
        pipeline.clean_record(
            make_asset("ast-101", "tenant_a", 92)
        ),
        pipeline.clean_record(
            make_asset("ast-102", "tenant_a", 42)
        ),
    ]

    pipeline.save_assets(conn, records)

    summary = pipeline.get_tenant_risk_summary(conn)

    assert ("tenant_a", "Security", 2, 67.0) in summary

    conn.close()


# 12. API pagination and 429 retry

def test_fetch_all_assets_handles_pagination_and_429(monkeypatch):
    class FakeResponse:
        def __init__(self, status_code, data=None, headers=None):
            self.status_code = status_code
            self._data = data or {}
            self.headers = headers or {}

        def json(self):
            return self._data

        def raise_for_status(self):
            if self.status_code >= 400:
                raise requests.HTTPError(
                    f"HTTP {self.status_code}"
                )

    responses = [
        FakeResponse(200, {"data": [{"asset_id": "ast-101"}]}),
        FakeResponse(429, headers={"Retry-After": "1"}),
        FakeResponse(200, {"data": [{"asset_id": "ast-102"}]}),
        FakeResponse(200, {"data": []}),
    ]

    calls = []
    delays = []

    def fake_get(url, params, timeout):
        calls.append(params["page"])
        return responses.pop(0)

    monkeypatch.setattr(pipeline.requests, "get", fake_get)
    monkeypatch.setattr(
        pipeline.time,
        "sleep",
        lambda delay: delays.append(delay),
    )

    result = pipeline.fetch_all_assets(
        "http://fake-api/assets"
    )

    assert len(result) == 2
    assert calls == [1, 2, 2, 3]
    assert delays == [1.0]


# 13. API 500 retry

def test_fetch_all_assets_retries_server_error(monkeypatch):
    class FakeResponse:
        def __init__(self, status_code, data=None):
            self.status_code = status_code
            self._data = data or {}
            self.headers = {}

        def json(self):
            return self._data

        def raise_for_status(self):
            if self.status_code >= 400:
                raise requests.HTTPError(
                    f"HTTP {self.status_code}"
                )

    responses = [
        FakeResponse(500),
        FakeResponse(200, {"data": []}),
    ]

    calls = []
    delays = []

    def fake_get(url, params, timeout):
        calls.append(params["page"])
        return responses.pop(0)

    monkeypatch.setattr(pipeline.requests, "get", fake_get)
    monkeypatch.setattr(
        pipeline.time,
        "sleep",
        lambda delay: delays.append(delay),
    )

    result = pipeline.fetch_all_assets(
        "http://fake-api/assets"
    )

    assert result == []
    assert calls == [1, 1]
    assert delays == [1]
