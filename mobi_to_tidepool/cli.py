"""Command line interface for the Mobi-To-Tidepool converter."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Sequence

from dateutil import parser
from dotenv import load_dotenv

from .converter import ConversionSettings, convert_treatments
from .nightscout_client import NightscoutClient
from .tidepool_client import TidepoolUploader
from .upload_manifest import UploadManifest


def _load_treatments(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text())
    if not isinstance(data, list):
        raise ValueError("Expected a JSON array from Nightscout export_treatments.json")
    return data


def _parse_datetime(value: str | None, default: datetime | None = None) -> datetime | None:
    if value is None:
        return default
    dt = parser.parse(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Convert Nightscout treatments to Tidepool uploads")

    parser.add_argument("treatments", type=Path, nargs="?", help="Path to Nightscout treatments JSON export (omit when using --nightscout-url)")
    parser.add_argument("output", type=Path, nargs="?", default=Path("tidepool_upload.json"), help="Path for converted Tidepool JSON payload")

    ns_group = parser.add_argument_group("Nightscout source", "Fetch data directly from a Nightscout instance instead of a local file")
    ns_group.add_argument("--nightscout-url", help="Nightscout base URL (e.g., https://example.herokuapp.com)")
    ns_group.add_argument("--nightscout-secret", help="Nightscout API secret; defaults to NIGHTSCOUT_SECRET env var if missing")
    ns_group.add_argument(
        "--start-date",
        help="ISO8601 start datetime for export (default: 365 days ago, UTC)",
    )
    ns_group.add_argument("--end-date", help="ISO8601 end datetime for export (default: now, UTC)")
    ns_group.add_argument(
        "--nightscout-export",
        type=Path,
        default=Path("export_treatments.json"),
        help="Where to store the Nightscout export before conversion",
    )
    ns_group.add_argument(
        "--skip-nightscout-export-file",
        action="store_true",
        help="Do not persist the Nightscout export to disk (convert in-memory only)",
    )

    parser.add_argument("--device-id", default=None, help="Tidepool deviceId to use (default: tconnect-mobi)")
    parser.add_argument(
        "--combo-split",
        type=float,
        default=None,
        help="Fraction of combo bolus considered immediate insulin (0.0-1.0). Default: 0.5",
    )
    parser.add_argument(
        "--combo-duration",
        type=int,
        default=None,
        help="Duration in minutes for combo bolus extended portion (default: 0 for unknown)",
    )
    parser.add_argument("--upload", action="store_true", help="Attempt to upload to Tidepool after conversion")
    parser.add_argument(
        "--tidepool-base-url",
        default="https://api.tidepool.org",
        help="Tidepool API host (default: https://api.tidepool.org)",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path(".tidepool_upload_manifest.json"),
        help="Path to manifest that tracks uploaded GUIDs to prevent duplicates",
    )
    parser.add_argument(
        "--skip-manifest",
        action="store_true",
        help="Disable manifest dedupe checks when uploading",
    )
    parser.add_argument(
        "--username",
        default=None,
        help="Tidepool username; required when using --upload if not set in TIDEPOOL_USERNAME",
    )
    parser.add_argument(
        "--password",
        default=None,
        help="Tidepool password; required when using --upload if not set in TIDEPOOL_PASSWORD",
    )
    parser.add_argument(
        "--skip-write-check",
        action="store_true",
        help="Skip verifying Tidepool data-bucket read/write access before upload",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    load_dotenv()
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.nightscout_url:
        args.nightscout_url = os.environ.get("NIGHTSCOUT_URL")
    if args.nightscout_url and not args.nightscout_secret:
        args.nightscout_secret = os.environ.get("NIGHTSCOUT_SECRET")

    settings = ConversionSettings(
        device_id=args.device_id or ConversionSettings().device_id,
        combo_split_fraction=args.combo_split if args.combo_split is not None else ConversionSettings().combo_split_fraction,
        combo_duration_minutes=args.combo_duration if args.combo_duration is not None else ConversionSettings().combo_duration_minutes,
    )

    treatments: list[dict[str, Any]]

    if args.nightscout_url:
        if not args.nightscout_secret:
            parser.error("--nightscout-url requires --nightscout-secret or NIGHTSCOUT_SECRET")

        start = _parse_datetime(args.start_date, default=datetime.now(tz=timezone.utc) - timedelta(days=365))
        end = _parse_datetime(args.end_date, default=datetime.now(tz=timezone.utc))

        client = NightscoutClient(args.nightscout_url, args.nightscout_secret)
        treatments = client.fetch_treatments(start_time=start, end_time=end)
        if not args.skip_nightscout_export_file:
            args.nightscout_export.write_text(json.dumps(treatments, indent=2, default=str))
            print(f"Fetched {len(treatments)} Nightscout treatments into {args.nightscout_export}")
        else:
            print(f"Fetched {len(treatments)} Nightscout treatments (not written to disk)")
    else:
        if not args.treatments:
            parser.error("Provide a treatments file or Nightscout connection details.")
        treatments = _load_treatments(args.treatments)
    converted = convert_treatments(treatments, settings)

    args.output.write_text(json.dumps(converted, indent=2))
    print(f"Wrote {len(converted)} Tidepool events to {args.output}")

    if args.upload:
        manifest = None if args.skip_manifest else UploadManifest(args.manifest)
        upload_payload = converted
        if manifest:
            upload_payload = manifest.filter_new(converted)
            skipped = len(converted) - len(upload_payload)
            if skipped:
                print(f"Skipping {skipped} events already present in manifest {args.manifest}")
        if not upload_payload:
            print("No new events to upload; exiting without Tidepool write")
            return 0

        uploader = TidepoolUploader(args.tidepool_base_url)
        username = args.username
        password = args.password
        uploader.login(username=username, password=password)
        if not args.skip_write_check:
            uploader.verify_write_access()
        uploader.upload_boluses(upload_payload)
        if manifest:
            manifest.record(upload_payload)
            print(f"Recorded {len(upload_payload)} uploaded events in {args.manifest}")
        uploader.upload_boluses(converted)
        print("Upload complete")

    return 0


if __name__ == "__main__":
    sys.exit(main())
