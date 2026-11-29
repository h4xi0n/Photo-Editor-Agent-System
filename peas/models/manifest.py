"""RenderManifest contract emitted by Tier 6 Publisher."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from peas.models.recipe import ExportBitDepth, ExportFormat


class ExportedArtifact(BaseModel):
    """Single exported file entry with SHA-256 integrity checksum."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str
    format: ExportFormat
    bit_depth: ExportBitDepth
    color_space: Literal["sRGB", "Display P3", "ACEScg"]
    sha256: str = Field(min_length=64, max_length=64)


class RenderManifest(BaseModel):
    """Final Tier 6 delivery manifest persisted at `.peas/context/<task_id>/render_manifest.json`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    task_id: str
    outputs: tuple[ExportedArtifact, ...]
    recipe_path: str
    qc_report_path: str | None = None
