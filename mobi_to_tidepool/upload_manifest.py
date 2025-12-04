"""Local manifest helpers to avoid duplicate Tidepool uploads.

The manifest keeps a record of GUIDs that were successfully uploaded so reruns of
the sync do not push the same payloads repeatedly. It intentionally stays
filesystem-only rather than querying Tidepool to remain lightweight and avoid
extra API calls.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, Mapping


class UploadManifest:
    """Persist and filter Tidepool upload GUIDs to prevent duplicates."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.guids: set[str] = set()
        if path.exists():
            try:
                existing = json.loads(path.read_text())
                if isinstance(existing, list):
                    self.guids = {str(item) for item in existing}
            except Exception:  # pragma: no cover - defensive
                self.guids = set()

    def filter_new(self, payloads: Iterable[Mapping[str, object]]) -> list[Mapping[str, object]]:
        """Return only payloads whose ``guid`` is not already recorded."""

        new_payloads: list[Mapping[str, object]] = []
        for payload in payloads:
            guid = payload.get("guid")
            if guid is None or guid not in self.guids:
                new_payloads.append(payload)
        return new_payloads

    def record(self, payloads: Iterable[Mapping[str, object]]) -> None:
        """Persist GUIDs from the provided payloads to disk."""

        for payload in payloads:
            guid = payload.get("guid")
            if guid is not None:
                self.guids.add(str(guid))

        self.path.write_text(json.dumps(sorted(self.guids), indent=2))
