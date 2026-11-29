"""Test #12: Tiled float32 render parity (<=1e-5 vs untiled), 16-bit export, and GPS strip."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import tifffile
from PIL import Image

from peas.engine.renderer import render_recipe, render_tiled_linear
from peas.models import (
    EffectsSpec,
    ExportTarget,
    GlobalGradeSpec,
    PhotoEditRecipe,
    RestorationSpec,
)


def test_tiled_render_matches_untiled_within_1e5() -> None:
    rng = np.random.default_rng(12)
    img = rng.uniform(0.05, 0.85, size=(777, 1000, 3)).astype(np.float32)

    tiled_recipe = PhotoEditRecipe(
        tile_height=256,
        restoration=RestorationSpec(denoise_luma=0.4, denoise_chroma=0.4, ca_fix=True),
        global_grade=GlobalGradeSpec(exposure_ev=0.25, contrast=0.15, highlights=-0.2),
        effects=EffectsSpec(clarity=0.2, vignette=-0.15, grain_amount=0.1),
    )
    untiled_recipe = tiled_recipe.model_copy(update={"tile_height": 1024})

    tiled_out = render_tiled_linear(img, tiled_recipe)
    untiled_out = render_tiled_linear(img, untiled_recipe)

    assert tiled_out.shape == img.shape
    max_diff = float(np.max(np.abs(tiled_out - untiled_out)))
    assert max_diff <= 1e-5


def test_render_exports_16bit_tiff_and_strips_gps_by_default(tmp_path: Path) -> None:
    src = tmp_path / "with_gps.jpg"
    arr = np.full((64, 64, 3), 128, dtype=np.uint8)
    pil = Image.fromarray(arr, mode="RGB")
    exif = pil.getexif()
    exif[271] = "TestMake"
    exif[34853] = {1: "N", 2: (37.0, 0.0, 0.0)}  # GPSInfo IFD
    pil.save(src, format="JPEG", exif=exif.tobytes())

    recipe = PhotoEditRecipe(
        exports=(
            ExportTarget(format="TIFF", bit_depth=16, strip_gps=True),
            ExportTarget(format="JPEG", bit_depth=8, strip_gps=True),
            ExportTarget(format="JPEG", bit_depth=8, strip_gps=False),
        )
    )
    outputs = render_recipe(src, tmp_path / "out", recipe)
    assert len(outputs) == 3

    # 16-bit TIFF check
    tiff_data = tifffile.imread(str(outputs[0][0]))
    assert tiff_data.dtype == np.uint16

    # Default strip_gps=True removes GPSInfo (34853) while keeping Make (271)
    with Image.open(outputs[1][0]) as stripped_img:
        stripped_exif = stripped_img.getexif()
        assert 34853 not in stripped_exif
        assert stripped_exif.get(271) == "TestMake"

    # strip_gps=False retains GPSInfo (34853)
    with Image.open(outputs[2][0]) as kept_img:
        kept_exif = kept_img.getexif()
        assert 34853 in kept_exif
