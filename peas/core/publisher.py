"""Tier 6 Publisher — persists RenderManifest and emits telemetry."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from peas.core.documenter import build_render_manifest
from peas.core.handoff_io import save_model
from peas.models import RenderManifest
from peas.models.recipe import ExportBitDepth, ExportFormat
from peas.utils.paths import PeasPaths
from peas.utils.telemetry import emit_telemetry_event


def publish_delivery(
    task_id: str,
    exported_files: list[
        tuple[
            Path | str,
            ExportFormat,
            ExportBitDepth,
            Literal["sRGB", "Display P3", "ACEScg"],
        ]
    ],
    paths: PeasPaths,
    qc_report_path: Path | str | None = None,
) -> RenderManifest:
    """Write `render_manifest.json` atomically and emit `peas_render_exported`."""
    manifest = build_render_manifest(
        task_id=task_id,
        exported_files=exported_files,
        recipe_path=paths.recipe_file(task_id),
        qc_report_path=qc_report_path,
    )
    save_model(manifest, paths.render_manifest_file(task_id))
    emit_telemetry_event(
        paths.telemetry_file(task_id),
        "peas_render_exported",
        task_id,
        output_count=len(manifest.outputs),
        formats=[item.format for item in manifest.outputs],
    )
    return manifest
