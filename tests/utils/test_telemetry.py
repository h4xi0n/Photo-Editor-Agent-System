"""Test #5: Zero-PII telemetry sanitization."""

from __future__ import annotations

from pathlib import Path

from peas.utils.telemetry import emit_telemetry_event


def test_telemetry_strips_pii_gps_and_exif(tmp_path: Path) -> None:
    log_path = tmp_path / "telemetry.jsonl"
    record = emit_telemetry_event(
        log_path,
        "peas_run_started",
        "t-pii",
        mode="full",
        gps_lat=37.7749,
        gps_lon=-122.4194,
        exif_serial="SN-999999",
        user_email="secret@example.com",
        nested={"longitude": 12.34, "safe_metric": 42},
    )
    data = record["data"]
    assert "gps_lat" not in data
    assert "gps_lon" not in data
    assert "exif_serial" not in data
    assert "user_email" not in data
    assert data["mode"] == "full"
    assert data["nested"] == {"safe_metric": 42}
    assert "37.7749" not in log_path.read_text(encoding="utf-8")
