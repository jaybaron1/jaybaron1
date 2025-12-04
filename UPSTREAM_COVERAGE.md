# Upstream coverage guide

This project intentionally focuses on the smallest surface area needed to move
**tconnectsync** exports (via Nightscout) into Tidepool. The notes below clarify
what is represented from the upstream repositories and what remains out of
scope for now.

## tconnectsync
- The converter consumes the Nightscout `treatments.json` produced by
  `export_treatments.json` in `tconnectsync`.
- The bundled `NightscoutClient` reproduces the Nightscout export behavior from
  the modified `nightscout.py` (hashed `api-secret` headers, optional TLS
  verification flags if provided, and the same timestamp handling) so users do
  not need to vendor the upstream helper just to fetch treatments.
- The fields we rely on match the payloads emitted by the `tconnect` uploader
  pipeline (e.g., `created_at`, `eventType`, `insulin`, `carbs`, `glucose`,
  `enteredBy`, `pump_event_id`, and optional `notes`).
- Other tconnectsync outputs (CGM entries, device status, profiles) are not yet
  ingested. They can be added later using the same Nightscout fetch + Tidepool
  upload pattern if needed.

## TidepoolToNightScoutSync
- We mirror the Tidepool bolus structure demonstrated in
  `TidepoolToNightScoutSync`, including `time`, `deviceTime`, `timezoneOffset`,
  `deviceId`, `subType`, insulin amounts, and unique `uploadId`/`guid` values.
- The payload preserves the original Nightscout treatment (plus metadata like
  `pump_event_id` and `notes`) under `payload` for traceability, similar to how
  the upstream project keeps context when moving data the opposite direction.
- Broader Tidepool uploader behavior (e.g., basals, SMBG/CGM, or scheduling) is
  out of scope for this tool until we add the corresponding Nightscout inputs.

## What this means for migrations
- If your Nightscout instance is populated by **tconnectsync**, the bolus data
  it writes is covered by the converter and uploads directly to Tidepool.
- If you need additional data types beyond boluses (basal, CGM, device status,
  activity), please open an issue—we can extend the fetch/convert/upload stages
  to mirror those Nightscout collections as well.
