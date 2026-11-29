"""Zero-PII structured telemetry logger for PEAS."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

TelemetryEventName = Literal[
    "peas_run_started",
    "peas_tier_completed",
    "peas_qc_evaluated",
    "peas_render_exported",
    "peas_run_failed",
]

_FORBIDDEN_KEY_SUBSTRINGS = (
    "gps",
    "latitude",
    "longitude",
    "exif",
    "serial",
    "owner",
    "artist",
    "copyright",
    "email",
    "phone",
    "user",
    "home",
)


def sanitize_telemetry_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Strip any PII, GPS coordinates, or raw EXIF keys recursively."""
    clean: dict[str, Any] = {}
    for key, value in payload.items():
        lowered = key.lower()
        if any(token in lowered for token in _FORBIDDEN_KEY_SUBSTRINGS):
            continue
        if isinstance(value, dict):
            clean[key] = sanitize_telemetry_payload(value)
        elif isinstance(value, (list, tuple)):
            clean[key] = [
                sanitize_telemetry_payload(item) if isinstance(item, dict) else item
                for item in value
            ]
        elif isinstance(value, Path):
            clean[key] = value.name
        else:
            clean[key] = value
    return clean


def build_telemetry_event(
    event: TelemetryEventName,
    task_id: str,
    **fields: Any,
) -> dict[str, Any]:
    """Build a sanitized telemetry record."""
    return {
        "timestamp": datetime.now(UTC).isoformat(),
        "event": event,
        "task_id": task_id,
        "data": sanitize_telemetry_payload(fields),
    }


def emit_telemetry_event(
    log_path: Path | str,
    event: TelemetryEventName,
    task_id: str,
    **fields: Any,
) -> dict[str, Any]:
    """Append a sanitized telemetry JSONL event to *log_path*."""
    record = build_telemetry_event(event=event, task_id=task_id, **fields)
    dest = Path(log_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, sort_keys=True) + "\n"
    with open(dest, "a", encoding="utf-8") as handle:
        handle.write(line)
        handle.flush()
        os.fsync(handle.fileno())
    return record
