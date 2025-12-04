"""Minimal Nightscout client to pull treatments for conversion."""

from __future__ import annotations

import hashlib
import json
import logging
import os
from datetime import datetime, timezone
from typing import List, Mapping, MutableMapping

import requests


class NightscoutError(RuntimeError):
    """Raised when Nightscout communication fails."""


class NightscoutClient:
    """Fetch Nightscout treatments via the REST API."""

    logger = logging.getLogger(__name__)

    def __init__(self, base_url: str, secret: str | None = None, verify: bool | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.secret = secret or os.environ.get("NIGHTSCOUT_SECRET")
        self.verify = verify
        if not self.secret:
            raise NightscoutError("Nightscout secret is required")

    def _headers(self) -> MutableMapping[str, str]:
        return {"api-secret": hashlib.sha1(self.secret.encode()).hexdigest()}

    def _format_time(self, value: datetime | None) -> str | None:
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.isoformat()

    def fetch_treatments(
        self,
        *,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        count: int = 10000,
    ) -> List[Mapping[str, object]]:
        """Return Nightscout treatments between ``start_time`` and ``end_time``."""

        params: MutableMapping[str, object] = {"count": count}
        start_iso = self._format_time(start_time)
        end_iso = self._format_time(end_time)
        if start_iso:
            params["find[created_at][$gte]"] = start_iso
        if end_iso:
            params["find[created_at][$lte]"] = end_iso

        response = requests.get(
            f"{self.base_url}/api/v1/treatments",
            params=params,
            headers=self._headers(),
            verify=self.verify,
            timeout=30,
        )
        if response.status_code != 200:
            raise NightscoutError(
                f"Nightscout treatments fetch failed ({response.status_code}): {response.text[:200]}"
            )

        data = response.json()
        if not isinstance(data, list):
            raise NightscoutError("Unexpected Nightscout response format; expected a list")
        return data

    def upload_entry(self, ns_format: Mapping[str, object] | List[Mapping[str, object]], entity: str = "treatments") -> None:
        """Upload a Nightscout entry and persist a local export copy for debugging."""

        try:
            filename = f"export_{entity}.json"
            with open(filename, "w") as f:
                json.dump(ns_format, f, indent=2, default=str)
        except Exception as exc:  # pragma: no cover - best-effort logging only
            self.logger.warning("Failed to write Nightscout export file: %s", exc)

        response = requests.post(
            f"{self.base_url}/api/v1/{entity}",
            params={"api_secret": self.secret},
            json=ns_format,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                **self._headers(),
            },
            verify=self.verify,
            timeout=30,
        )
        if response.status_code != 200:
            raise NightscoutError(
                f"Nightscout upload {entity} failed ({response.status_code}): {response.text[:200]}"
            )


__all__ = ["NightscoutClient", "NightscoutError"]
