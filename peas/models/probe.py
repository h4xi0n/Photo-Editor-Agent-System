"""PhotoProbeManifest contract emitted by Tier 1 ingest."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SupportedFormat = Literal[
    # Camera RAW
    "ARW",
    "CR2",
    "CR3",
    "NEF",
    "DNG",
    "RAF",
    "ORF",
    "RW2",
    "SRW",
    "PEF",
    "RAW",
    # Modern & HDR
    "HEIF",
    "AVIF",
    "JXL",
    "EXR",
    "HDR",
    # Pro, Standard & Legacy Raster
    "TIFF",
    "PNG",
    "JPEG",
    "WEBP",
    "JP2",
    "BMP",
    "TGA",
    "GIF",
    "PNM",
    # Design
    "PSD",
    "SVG",
]


class ExifMetadata(BaseModel):
    """Sanitized EXIF metadata extracted during Tier 1 probe."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    camera_make: str | None = None
    camera_model: str | None = None
    iso: int | None = None
    shutter_speed: str | None = None
    aperture: float | None = None
    focal_length_mm: float | None = None
    wb_kelvin: int | None = None
    has_gps: bool = False


class HistogramSummary(BaseModel):
    """256-bin linear histogram summary and clipping metrics."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    bins_r: tuple[int, ...] = Field(min_length=256, max_length=256)
    bins_g: tuple[int, ...] = Field(min_length=256, max_length=256)
    bins_b: tuple[int, ...] = Field(min_length=256, max_length=256)
    bins_luma: tuple[int, ...] = Field(min_length=256, max_length=256)
    highlight_clip_pct: float = Field(ge=0.0, le=100.0)
    shadow_crush_pct: float = Field(ge=0.0, le=100.0)


class PhotoProbeManifest(BaseModel):
    """Immutable Tier 1 ingest manifest persisted at `.peas/context/<task_id>/probe.json`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source_path: str
    format: SupportedFormat
    is_raw: bool
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    bit_depth: int = Field(ge=8, le=32)
    color_space: str
    icc_profile_name: str | None = None
    exif: ExifMetadata
    histogram_linear: HistogramSummary
