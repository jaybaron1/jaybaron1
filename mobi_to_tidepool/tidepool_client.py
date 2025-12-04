"""Lightweight Tidepool API client for uploading converted bolus events.

This client intentionally limits its scope to authentication and uploading bolus
records produced by ``mobi_to_tidepool.converter``. It mirrors the patterns used
by tconnectsync and tidepooltoNightScoutSync while avoiding dependencies on the
full Tidepool Uploader codebase.
"""

from __future__ import annotations

import os
from typing import Iterable, Mapping

import requests


class TidepoolAuthenticationError(RuntimeError):
    """Raised when Tidepool authentication fails."""


class TidepoolUploadError(RuntimeError):
    """Raised when uploading data to Tidepool fails."""


class TidepoolUploader:
    """Authenticate and upload bolus payloads to Tidepool."""

    def __init__(self, base_url: str = "https://api.tidepool.org") -> None:
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.user_id: str | None = None

    def login(self, username: str | None = None, password: str | None = None) -> None:
        """Authenticate against the Tidepool platform and store the session token."""

        username = username or os.environ.get("TIDEPOOL_USERNAME")
        password = password or os.environ.get("TIDEPOOL_PASSWORD")

        if not username or not password:
            raise TidepoolAuthenticationError(
                "Tidepool credentials are required (username/password or TIDEPOOL_USERNAME/TIDEPOOL_PASSWORD)"
            )

        response = self.session.post(
            f"{self.base_url}/auth/login", data=username, headers={"x-tidepool-pass": password}
        )
        if response.status_code != 200:
            raise TidepoolAuthenticationError(f"Login failed with status {response.status_code}: {response.text}")

        session_token = response.headers.get("x-tidepool-session-token")
        self.user_id = response.headers.get("x-tidepool-userid")
        if not session_token or not self.user_id:
            raise TidepoolAuthenticationError("Missing session token or user id in Tidepool response")

        self.session.headers.update({"x-tidepool-session-token": session_token})

    def upload_boluses(self, boluses: Iterable[Mapping[str, object]]) -> None:
        """Upload bolus payloads to Tidepool using the authenticated session."""

        if not self.user_id:
            raise TidepoolUploadError("Must login before uploading bolus data")

        response = self.session.post(f"{self.base_url}/data/{self.user_id}", json=list(boluses))
        if response.status_code >= 300:
            raise TidepoolUploadError(
                f"Upload failed with status {response.status_code}: {response.text[:200]}"
            )

    def verify_write_access(self) -> None:
        """Check that the authenticated user can read/write their data bucket."""

        if not self.user_id:
            raise TidepoolUploadError("Must login before verifying write access")

        response = self.session.get(f"{self.base_url}/data/{self.user_id}", params={"size": 1})
        if response.status_code == 403:
            raise TidepoolUploadError("Authenticated user lacks Tidepool data access (403)")
        if response.status_code >= 300:
            raise TidepoolUploadError(
                f"Unable to verify Tidepool permissions (status {response.status_code}): {response.text[:200]}"
            )

