"""Test #11: Linear float32 HDR headroom, 3D .cube LUT trilinear interp, skin protection, ACEScg."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from peas.engine.color import (
    apply_cube_lut_trilinear,
    apply_global_grade,
    apply_local_layer,
    parse_cube_lut,
    transform_working_space,
)
from peas.models import GlobalGradeSpec, LocalMaskLayer


def test_hdr_headroom_recovered_by_negative_ev() -> None:
    # Input exceeds 1.0 in linear float32 (1.6)
    hdr = np.full((8, 8, 3), 1.6, dtype=np.float32)
    graded = apply_global_grade(hdr, GlobalGradeSpec(exposure_ev=-1.0))
    assert graded.dtype == np.float32
    assert np.allclose(graded, 0.8, atol=1e-5)


def test_cube_lut_trilinear_and_skin_protection(tmp_path: Path) -> None:
    # Identity 2x2x2 .cube LUT
    lut_file = tmp_path / "id.cube"
    lines = ["LUT_3D_SIZE 2"]
    for b in (0.0, 1.0):
        for g in (0.0, 1.0):
            for r in (0.0, 1.0):
                lines.append(f"{r:.1f} {g:.1f} {b:.1f}")
    lut_file.write_text("\n".join(lines), encoding="utf-8")

    table, size = parse_cube_lut(str(lut_file))
    sample = np.array([[[0.25, 0.5, 0.75]]], dtype=np.float32)
    out = apply_cube_lut_trilinear(sample, table, size, strength=1.0)
    assert np.allclose(out, sample, atol=1e-5)

    # Skin protection attenuates saturation boost on skin-like colors
    skin = np.full((16, 16, 3), [0.45, 0.25, 0.17], dtype=np.float32)
    mask = np.ones((16, 16), dtype=np.float32)
    protected = apply_local_layer(skin, mask, LocalMaskLayer(mask_id="skin", saturation=0.8, skin_protect=True))
    unprotected = apply_local_layer(skin, mask, LocalMaskLayer(mask_id="skin", saturation=0.8, skin_protect=False))
    assert np.mean(np.abs(protected - skin)) < np.mean(np.abs(unprotected - skin))


def test_acescg_roundtrip_matrix_fallback() -> None:
    lin = np.array([[[0.2, 0.4, 0.6]]], dtype=np.float32)
    aces = transform_working_space(lin, "ACEScg", direction="to_working")
    back = transform_working_space(aces, "ACEScg", direction="from_working")
    assert np.allclose(back, lin, atol=1e-4)
