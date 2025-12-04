import pytest

from mobi_to_tidepool.converter import ConversionSettings, convert_treatment, convert_treatments


def test_convert_combo_bolus_splits_default():
    sample = {
        "eventType": "Combo Bolus",
        "created_at": "2025-12-04 10:05:03-05:00",
        "carbs": 0,
        "insulin": 0.85,
        "notes": "Automatic Bolus",
        "enteredBy": "Pump (tconnectsync)",
        "pump_event_id": "513404,513389,513390,513391",
        "glucose": "181",
    }

    settings = ConversionSettings(upload_id="fixed-upload")
    bolus = convert_treatment(sample, settings)

    assert bolus["subType"] == "dual/square"
    assert bolus["normal"] == pytest.approx(0.425)
    assert bolus["extended"] == pytest.approx(0.425)
    assert bolus["timezoneOffset"] == -300
    assert bolus["deviceTime"] == "2025-12-04T10:05:03"
    assert bolus["uploadId"] == "fixed-upload"
    assert bolus["deviceId"] == settings.device_id
    assert bolus["bgInput"] == 181.0


def test_convert_treatments_filters_invalid_entries():
    treatments = [
        {"eventType": "Combo Bolus", "created_at": "2025-01-01T00:00:00Z", "insulin": 1},
        {"eventType": "unknown", "created_at": "2025-01-01T00:00:00Z", "insulin": 1},
        {"eventType": "Bolus", "created_at": "2025-01-01T00:00:00Z", "insulin": 0},
    ]

    results = convert_treatments(treatments, ConversionSettings(upload_id="fixed"))
    assert len(results) == 1
    assert results[0]["subType"] == "dual/square"
    assert results[0]["uploadId"] == "fixed"


def test_original_metadata_preserved_in_payload():
    sample = {
        "eventType": "Bolus",
        "created_at": "2025-12-04 10:05:03-05:00",
        "carbs": "12",
        "insulin": 2,
        "notes": "Correction",
        "enteredBy": "Pump (tconnectsync)",
        "pump_event_id": "abc123",
        "glucose": "181",
    }

    bolus = convert_treatment(sample, ConversionSettings(upload_id="fixed"))

    assert bolus["payload"]["pumpEventId"] == "abc123"
    assert bolus["payload"]["notes"] == "Correction"
    assert bolus["payload"]["originalTreatment"]["enteredBy"] == "Pump (tconnectsync)"
    assert bolus["bgInput"] == 181.0
    assert bolus["carbInput"] == 12.0
