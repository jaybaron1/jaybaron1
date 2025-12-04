"""Conversion utilities for moving Nightscout exports into Tidepool compatible bolus events.

This module focuses on translating Nightscout ``treatments.json`` exports (as produced by
``export_treatments.json``) into a Tidepool-style data payload that can be uploaded via
Tidepool's data ingestion API. The converter intentionally keeps the payload
simple and focuses on the fields needed for Mobi Control-IQ auto/bolus records.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List, Mapping, MutableMapping, Sequence

from dateutil import parser

DEFAULT_DEVICE_ID = "tconnect-mobi"
DEFAULT_COMBO_SPLIT = 0.5
DEFAULT_COMBO_DURATION_MINUTES = 0


@dataclass
class ConversionSettings:
    """Settings for converting Nightscout treatments into Tidepool bolus records."""

    device_id: str = DEFAULT_DEVICE_ID
    upload_id: str | None = None
    combo_split_fraction: float = DEFAULT_COMBO_SPLIT
    combo_duration_minutes: int = DEFAULT_COMBO_DURATION_MINUTES

    def resolved_upload_id(self) -> str:
        """Return a stable upload id for the conversion run."""

        return self.upload_id or f"mobi-to-tidepool-{uuid.uuid4()}"


class ConversionError(RuntimeError):
    """Raised when a treatment cannot be converted."""


# Nightscout -> Tidepool event type keywords we handle
COMBO_KEYWORDS = {"combo bolus", "dual/square", "extended"}
BOLUS_KEYWORDS = {"bolus", "correction", "auto bolus"}


def _parse_datetime(value: str) -> datetime:
    """Parse Nightscout ``created_at`` values into a timezone-aware datetime."""

    dt = parser.parse(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _timezone_offset_minutes(dt: datetime) -> int:
    """Return the timezone offset in minutes from UTC."""

    offset = dt.utcoffset()
    if offset is None:
        return 0
    return int(offset.total_seconds() // 60)


def _device_time(dt: datetime) -> str:
    """Return the Tidepool ``deviceTime`` (local time without timezone)."""

    return dt.replace(tzinfo=None).isoformat()


def _is_combo(event_type: str) -> bool:
    normalized = event_type.strip().lower()
    return any(keyword in normalized for keyword in COMBO_KEYWORDS)


def _is_bolus(event_type: str) -> bool:
    normalized = event_type.strip().lower()
    return any(keyword in normalized for keyword in BOLUS_KEYWORDS)


def convert_treatment(
    treatment: Mapping[str, object],
    settings: ConversionSettings | None = None,
) -> MutableMapping[str, object]:
    """Convert a Nightscout treatment into a Tidepool bolus entry.

    Parameters
    ----------
    treatment:
        A single Nightscout treatment dictionary from a ``treatments.json`` export.
    settings:
        Conversion options. Defaults to :class:`ConversionSettings` with sensible values.

    Returns
    -------
    dict
        A Tidepool compatible bolus payload.
    """

    if settings is None:
        settings = ConversionSettings()

    event_type = str(treatment.get("eventType", "")).strip()
    if not event_type:
        raise ConversionError("Missing eventType on Nightscout treatment")

    insulin = float(treatment.get("insulin", 0))
    if insulin <= 0:
        raise ConversionError(f"Ignoring treatment with non-positive insulin amount: {insulin}")

    dt = _parse_datetime(str(treatment.get("created_at")))
    time_iso = dt.isoformat()

    base: MutableMapping[str, object] = {
        "type": "bolus",
        "source": treatment.get("enteredBy", "nightscout"),
        "deviceId": settings.device_id,
        "time": time_iso,
        "deviceTime": _device_time(dt),
        "timezoneOffset": _timezone_offset_minutes(dt),
        "uploadId": settings.resolved_upload_id(),
        "guid": str(uuid.uuid4()),
        "payload": {
            "pumpEventId": treatment.get("pump_event_id"),
            "notes": treatment.get("notes"),
            "originalTreatment": treatment,
        },
    }

    if "glucose" in treatment:
        try:
            base["bgInput"] = float(treatment["glucose"])  # type: ignore[index]
        except (TypeError, ValueError):
            base["payload"]["rawGlucose"] = treatment.get("glucose")

    if "carbs" in treatment:
        try:
            base["carbInput"] = float(treatment["carbs"])  # type: ignore[index]
        except (TypeError, ValueError):
            base["payload"]["rawCarbs"] = treatment.get("carbs")

    if _is_combo(event_type):
        normal = round(insulin * settings.combo_split_fraction, 3)
        extended = round(insulin - normal, 3)
        base.update(
            {
                "subType": "dual/square",
                "normal": normal,
                "extended": extended,
                "duration": int(settings.combo_duration_minutes * 60 * 1000),
                "expectedNormal": normal,
                "expectedExtended": extended,
            }
        )
        base["annotations"] = [
            {
                "code": "mobi-to-tidepool/assumed-combo-split",
                "value": settings.combo_split_fraction,
                "durationMinutes": settings.combo_duration_minutes,
                "insulinTotal": insulin,
            }
        ]
    elif _is_bolus(event_type):
        base.update({"subType": "normal", "normal": insulin})
    else:
        raise ConversionError(f"Unsupported eventType: {event_type}")

    return base


def convert_treatments(
    treatments: Sequence[Mapping[str, object]],
    settings: ConversionSettings | None = None,
) -> List[MutableMapping[str, object]]:
    """Convert a list of Nightscout treatments to Tidepool bolus entries."""

    settings = settings or ConversionSettings()
    converted: List[MutableMapping[str, object]] = []
    for treatment in treatments:
        try:
            converted.append(convert_treatment(treatment, settings))
        except ConversionError:
            continue
    return converted


__all__ = [
    "ConversionError",
    "ConversionSettings",
    "convert_treatment",
    "convert_treatments",
]
