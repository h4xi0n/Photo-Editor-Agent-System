"""PhotoEditRecipe contract for non-destructive tiled float32 rendering."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ExportFormat = Literal["TIFF", "PNG", "JPEG", "WEBP", "JP2", "AVIF", "HEIF", "JXL", "EXR"]
ExportBitDepth = Literal[8, 16, 32]


class CropBox(BaseModel):
    """Normalized crop box in [0.0, 1.0] coordinates."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)
    width: float = Field(gt=0.0, le=1.0)
    height: float = Field(gt=0.0, le=1.0)


class GeometrySpec(BaseModel):
    """Geometric transformations applied before color grading."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    rotation_deg: float = Field(default=0.0, ge=-45.0, le=45.0)
    crops: dict[str, CropBox] = Field(default_factory=dict)


class RestorationSpec(BaseModel):
    """Spatial restoration parameters executed in linear float32."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    denoise_luma: float = Field(default=0.0, ge=0.0, le=1.0)
    denoise_chroma: float = Field(default=0.0, ge=0.0, le=1.0)
    ca_fix: bool = False


class GlobalGradeSpec(BaseModel):
    """Global linear color grading parameters."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    wb_temp_delta: float = Field(default=0.0, ge=-2000.0, le=2000.0)
    wb_tint_delta: float = Field(default=0.0, ge=-150.0, le=150.0)
    exposure_ev: float = Field(default=0.0, ge=-5.0, le=5.0)
    contrast: float = Field(default=0.0, ge=-1.0, le=1.0)
    highlights: float = Field(default=0.0, ge=-1.0, le=1.0)
    shadows: float = Field(default=0.0, ge=-1.0, le=1.0)
    lut_path: str | None = None
    lut_strength: float = Field(default=1.0, ge=0.0, le=1.0)


class LocalMaskLayer(BaseModel):
    """Per-mask local grading layer."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mask_id: str = Field(min_length=1)
    opacity: float = Field(default=1.0, ge=0.0, le=1.0)
    blend_mode: Literal["normal", "soft_light", "multiply", "screen"] = "normal"
    exposure_ev: float = Field(default=0.0, ge=-3.0, le=3.0)
    dehaze: float = Field(default=0.0, ge=-1.0, le=1.0)
    saturation: float = Field(default=0.0, ge=-1.0, le=1.0)
    skin_protect: bool = True


class EffectsSpec(BaseModel):
    """Finishing spatial effects."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    clarity: float = Field(default=0.0, ge=-1.0, le=1.0)
    vignette: float = Field(default=0.0, ge=-1.0, le=1.0)
    grain_amount: float = Field(default=0.0, ge=0.0, le=1.0)


class ExportTarget(BaseModel):
    """Output export specification."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    format: ExportFormat = "JPEG"
    bit_depth: ExportBitDepth = 8
    color_space: Literal["sRGB", "Display P3", "ACEScg"] = "sRGB"
    quality: int = Field(default=95, ge=1, le=100)
    strip_gps: bool = True


class PhotoEditRecipe(BaseModel):
    """Full non-destructive recipe persisted at `.peas/context/<task_id>/recipe.json`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    recipe_version: Literal["1.0"] = "1.0"
    working_space: Literal["ACEScg", "linear_srgb"] = "linear_srgb"
    tile_height: int = Field(default=512, ge=256, le=1024)
    geometry: GeometrySpec = Field(default_factory=GeometrySpec)
    restoration: RestorationSpec = Field(default_factory=RestorationSpec)
    global_grade: GlobalGradeSpec = Field(default_factory=GlobalGradeSpec)
    local_layers: tuple[LocalMaskLayer, ...] = ()
    effects: EffectsSpec = Field(default_factory=EffectsSpec)
    exports: tuple[ExportTarget, ...] = Field(default_factory=lambda: (ExportTarget(),))
