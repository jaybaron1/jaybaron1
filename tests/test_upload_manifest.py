from pathlib import Path

from mobi_to_tidepool.upload_manifest import UploadManifest


def test_manifest_filters_and_persists(tmp_path: Path):
    manifest_path = tmp_path / "manifest.json"
    manifest = UploadManifest(manifest_path)

    payloads = [
        {"guid": "a", "val": 1},
        {"guid": "b", "val": 2},
        {"val": 3},
    ]

    new_payloads = manifest.filter_new(payloads)
    assert len(new_payloads) == 3

    manifest.record(new_payloads)
    assert manifest_path.exists()

    # Reload manifest and ensure duplicates are skipped
    manifest_reloaded = UploadManifest(manifest_path)
    skipped = manifest_reloaded.filter_new(payloads)
    assert len(skipped) == 1  # only the guid-less payload remains
