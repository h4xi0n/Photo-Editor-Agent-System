"""MaskDescriptor contract emitted by Tier 2 proxy masking."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class MaskDescriptor(BaseModel):
    """Metadata for a proxy-resolution feathered mask PNG."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mask_id: str = Field(min_length=1)
    label: Literal["subject", "sky", "skin", "background", "luma"]
    mask_path: str = Field(min_length=1)
    proxy_width: int = Field(gt=0, le=1024)
    proxy_height: int = Field(gt=0, le=1024)
    feather_px: float = Field(ge=0.0)
    area_pct: float = Field(ge=0.0, le=100.0)
    backend: Literal["onnx", "color_range"]
