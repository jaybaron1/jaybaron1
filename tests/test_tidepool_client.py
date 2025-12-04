from types import SimpleNamespace

import pytest

from mobi_to_tidepool.tidepool_client import (
    TidepoolAuthenticationError,
    TidepoolUploadError,
    TidepoolUploader,
)


class DummyResponse(SimpleNamespace):
    pass


def test_verify_write_access_happy_path(monkeypatch):
    calls = {}

    def fake_post(self, url, data=None, headers=None):
        calls["post"] = {"url": url, "data": data, "headers": headers}
        return DummyResponse(status_code=200, headers={"x-tidepool-session-token": "token", "x-tidepool-userid": "user"})

    def fake_get(self, url, params=None):
        calls["get"] = {"url": url, "params": params}
        return DummyResponse(status_code=200, text="ok")

    monkeypatch.setattr("mobi_to_tidepool.tidepool_client.requests.Session.post", fake_post)
    monkeypatch.setattr("mobi_to_tidepool.tidepool_client.requests.Session.get", fake_get)

    uploader = TidepoolUploader("https://api.example.com")
    uploader.login(username="user@example.com", password="pass")
    uploader.verify_write_access()

    assert calls["get"]["url"] == "https://api.example.com/data/user"
    assert calls["get"]["params"] == {"size": 1}


def test_verify_write_access_raises_on_forbidden(monkeypatch):
    def fake_post(self, url, data=None, headers=None):
        return DummyResponse(status_code=200, headers={"x-tidepool-session-token": "token", "x-tidepool-userid": "user"})

    def fake_get(self, url, params=None):
        return DummyResponse(status_code=403, text="forbidden")

    monkeypatch.setattr("mobi_to_tidepool.tidepool_client.requests.Session.post", fake_post)
    monkeypatch.setattr("mobi_to_tidepool.tidepool_client.requests.Session.get", fake_get)

    uploader = TidepoolUploader("https://api.example.com")
    uploader.login(username="user@example.com", password="pass")
    with pytest.raises(TidepoolUploadError):
        uploader.verify_write_access()


def test_login_requires_credentials(monkeypatch):
    monkeypatch.delenv("TIDEPOOL_USERNAME", raising=False)
    monkeypatch.delenv("TIDEPOOL_PASSWORD", raising=False)

    uploader = TidepoolUploader("https://api.example.com")
    with pytest.raises(TidepoolAuthenticationError):
        uploader.login()
