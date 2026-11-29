"""Tier 6 Documenter — builds RenderManifest with SHA-256 checksums."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

from peas.models import ExportedArtifact, RenderManifest
from peas.models.recipe import ExportBitDepth, ExportFormat


def compute_sha256(path: Path | str) -> str:
    """Compute SHA-256 hex digest for *path* in 64KB chunks."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while chunk := handle.read(65536):
            digest.update(chunk)
    return digest.hexdigest()


def build_render_manifest(
    task_id: str,
    exported_files: list[
        tuple[
            Path | str,
            ExportFormat,
            ExportBitDepth,
            Literal["sRGB", "Display P3", "ACEScg"],
        ]
    ],
    recipe_path: Path | str,
    qc_report_path: Path | str | None = None,
) -> RenderManifest:
    """Create an immutable RenderManifest with SHA-256 checksums for all outputs."""
    artifacts = tuple(
        ExportedArtifact(
            path=str(Path(file_path)),
            format=fmt,
            bit_depth=bit_depth,
            color_space=color_space,
            sha256=compute_sha256(file_path),
        )
        for file_path, fmt, bit_depth, color_space in exported_files
    )
    return RenderManifest(
        task_id=task_id,
        outputs=artifacts,
        recipe_path=str(Path(recipe_path)),
        qc_report_path=str(Path(qc_report_path)) if qc_report_path is not None else None,
    )
