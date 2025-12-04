import json
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any

import pytest

from mobi_to_tidepool.nightscout_client import NightscoutClient, NightscoutError


class DummyResponse(SimpleNamespace):
    def json(self) -> Any:  # pragma: no cover - trivial wrapper
        return self._json


def test_fetch_treatments_builds_query(monkeypatch):
    captured = {}

    def fake_get(url, params=None, headers=None, verify=None, timeout=None):
        captured["url"] = url
        captured["params"] = params
        captured["headers"] = headers
        return DummyResponse(status_code=200, _json=[{"foo": "bar"}])

    monkeypatch.setattr("mobi_to_tidepool.nightscout_client.requests.get", fake_get)

    client = NightscoutClient("https://example.com", secret="secret")
    start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    end = datetime(2024, 1, 2, tzinfo=timezone.utc)

    treatments = client.fetch_treatments(start_time=start, end_time=end)

    assert treatments == [{"foo": "bar"}]
    assert captured["url"] == "https://example.com/api/v1/treatments"
    assert captured["params"]["find[created_at][$gte]"] == start.isoformat()
    assert captured["params"]["find[created_at][$lte]"] == end.isoformat()
    assert "api-secret" in captured["headers"]


def test_fetch_treatments_rejects_non_list(monkeypatch):
    def fake_get(url, params=None, headers=None, verify=None, timeout=None):
        return DummyResponse(status_code=200, _json={})

    monkeypatch.setattr("mobi_to_tidepool.nightscout_client.requests.get", fake_get)

    client = NightscoutClient("https://example.com", secret="secret")
    with pytest.raises(NightscoutError):
        client.fetch_treatments()


def test_upload_entry_writes_export_and_posts(tmp_path, monkeypatch):
    captured = {}

    def fake_post(url, params=None, json=None, headers=None, verify=None, timeout=None):
        captured["url"] = url
        captured["params"] = params
        captured["json"] = json
        captured["headers"] = headers
        return DummyResponse(status_code=200, _json={})

    monkeypatch.setattr("mobi_to_tidepool.nightscout_client.requests.post", fake_post)
    monkeypatch.chdir(tmp_path)

    client = NightscoutClient("https://example.com", secret="secret")
    payload = {"foo": "bar"}

    client.upload_entry(payload, entity="treatments")

    export_path = tmp_path / "export_treatments.json"
    assert export_path.exists()
    assert json.loads(export_path.read_text()) == payload
    assert captured["url"] == "https://example.com/api/v1/treatments"
    assert captured["params"] == {"api_secret": "secret"}
    assert captured["json"] == payload
    assert "api-secret" in captured["headers"]
