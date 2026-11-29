"""Linear float32 color grading, 3D LUT trilinear interp, OCIO/ICC transforms, and skin protection."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from peas.models import EffectsSpec, GlobalGradeSpec, LocalMaskLayer
from peas.utils.extras import has_extra

if TYPE_CHECKING:
    import numpy as np

# Exact linear sRGB (D65) <-> ACEScg (AP1, D60-adapted Bradford) 3x3 matrices
_LINEAR_SRGB_TO_ACESCG = (
    (0.613097, 0.339523, 0.047379),
    (0.070194, 0.916354, 0.013452),
    (0.020616, 0.109570, 0.869815),
)

_ACESCG_TO_LINEAR_SRGB = (
    (1.705051, -0.621792, -0.083259),
    (-0.130256, 1.140805, -0.010548),
    (-0.024003, -0.128969, 1.152972),
)


def srgb_to_linear(arr: np.ndarray) -> np.ndarray:
    """Convert sRGB `[0, 1+]` float32 to linear light without clamping HDR > 1.0."""
    import numpy as np

    x = arr.astype(np.float32, copy=False)
    sign = np.sign(x)
    abs_x = np.abs(x)
    linear = np.where(
        abs_x <= 0.04045,
        abs_x / 12.92,
        np.power((abs_x + 0.055) / 1.055, 2.4),
    )
    return (sign * linear).astype(np.float32)


def linear_to_srgb(arr: np.ndarray) -> np.ndarray:
    """Convert linear light `[0, 1+]` float32 to sRGB encoding."""
    import numpy as np

    x = np.maximum(arr.astype(np.float32, copy=False), 0.0)
    srgb = np.where(
        x <= 0.0031308,
        x * 12.92,
        1.055 * np.power(x, 1.0 / 2.4) - 0.055,
    )
    return srgb.astype(np.float32)


def transform_working_space(
    img: np.ndarray,
    target_space: Literal["ACEScg", "linear_srgb"],
    direction: Literal["to_working", "from_working"] = "to_working",
) -> np.ndarray:
    """Transform between linear_srgb and working space using OCIO or 3x3 matrix fallback."""
    import numpy as np

    if target_space == "linear_srgb":
        return img.astype(np.float32, copy=False)

    if has_extra("color"):
        try:
            import PyOpenColorIO as ocio

            config = ocio.Config.CreateFromBuiltinConfig("ocio://studio-config-v2.1.0_aces-v1.3_ocio-v2.3")
            src_name = "Linear Rec.709 (sRGB)" if direction == "to_working" else "ACEScg"
            dst_name = "ACEScg" if direction == "to_working" else "Linear Rec.709 (sRGB)"
            proc = config.getProcessor(src_name, dst_name).getDefaultCPUProcessor()
            buf = np.ascontiguousarray(img, dtype=np.float32)
            proc.applyRGB(buf)
            return buf
        except Exception:
            pass

    mat = np.array(
        _LINEAR_SRGB_TO_ACESCG if direction == "to_working" else _ACESCG_TO_LINEAR_SRGB,
        dtype=np.float32,
    )
    return np.einsum("...c,dc->...d", img.astype(np.float32, copy=False), mat).astype(np.float32)


@lru_cache(maxsize=8)
def parse_cube_lut(lut_path: str) -> tuple[np.ndarray, int]:
    """Parse an Adobe `.cube` 3D LUT into a `(N, N, N, 3)` float32 array."""
    import numpy as np

    size = 0
    rows: list[list[float]] = []
    with open(lut_path, encoding="utf-8") as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("LUT_3D_SIZE"):
                size = int(line.split()[1])
                continue
            if line.startswith(("TITLE", "DOMAIN_MIN", "DOMAIN_MAX", "LUT_1D_SIZE")):
                continue
            parts = line.split()
            if len(parts) == 3:
                rows.append([float(parts[0]), float(parts[1]), float(parts[2])])

    if size <= 1 or len(rows) != size**3:
        raise ValueError(f"Invalid .cube LUT '{lut_path}': expected {size**3} entries, got {len(rows)}")

    # .cube order: R varies fastest, then G, then B -> reshape (B, G, R, 3) then transpose to (R, G, B, 3)
    table = np.array(rows, dtype=np.float32).reshape((size, size, size, 3))
    table = np.transpose(table, (2, 1, 0, 3)).copy()
    return table, size


def apply_cube_lut_trilinear(
    img: np.ndarray,
    lut: np.ndarray,
    size: int,
    strength: float = 1.0,
) -> np.ndarray:
    """Apply a 3D LUT via trilinear interpolation in float32."""
    import numpy as np

    if strength <= 0.0:
        return img

    scaled = np.clip(img, 0.0, 1.0) * float(size - 1)
    idx0 = np.floor(scaled).astype(np.int32)
    idx0 = np.clip(idx0, 0, size - 2)
    frac = scaled - idx0.astype(np.float32)

    r0, g0, b0 = idx0[..., 0], idx0[..., 1], idx0[..., 2]
    r1, g1, b1 = r0 + 1, g0 + 1, b0 + 1
    fr, fg, fb = frac[..., 0:1], frac[..., 1:2], frac[..., 2:3]

    c000 = lut[r0, g0, b0]
    c100 = lut[r1, g0, b0]
    c010 = lut[r0, g1, b0]
    c110 = lut[r1, g1, b0]
    c001 = lut[r0, g0, b1]
    c101 = lut[r1, g0, b1]
    c011 = lut[r0, g1, b1]
    c111 = lut[r1, g1, b1]

    c00 = c000 * (1.0 - fr) + c100 * fr
    c10 = c010 * (1.0 - fr) + c110 * fr
    c01 = c001 * (1.0 - fr) + c101 * fr
    c11 = c011 * (1.0 - fr) + c111 * fr

    c0 = c00 * (1.0 - fg) + c10 * fg
    c1 = c01 * (1.0 - fg) + c11 * fg

    mapped = c0 * (1.0 - fb) + c1 * fb
    # Preserve HDR headroom above 1.0 by adding excess delta
    hdr_excess = np.maximum(img - 1.0, 0.0)
    blended = img * (1.0 - strength) + (mapped + hdr_excess) * strength
    return blended.astype(np.float32)


def apply_global_grade(img: np.ndarray, spec: GlobalGradeSpec) -> np.ndarray:
    """Apply WB gains, EV exposure, highlights/shadows, contrast, and optional .cube LUT in float32."""
    import numpy as np

    out = img.astype(np.float32, copy=True)

    # 1. White balance gains in linear space
    if abs(spec.wb_temp_delta) > 1e-4 or abs(spec.wb_tint_delta) > 1e-4:
        temp_scale = spec.wb_temp_delta / 2000.0
        tint_scale = spec.wb_tint_delta / 150.0
        r_gain = max(0.2, 1.0 + 0.35 * temp_scale + 0.10 * tint_scale)
        g_gain = max(0.2, 1.0 - 0.15 * tint_scale)
        b_gain = max(0.2, 1.0 - 0.35 * temp_scale + 0.10 * tint_scale)
        out *= np.array([r_gain, g_gain, b_gain], dtype=np.float32)

    # 2. Exposure in stops (preserves > 1.0 HDR headroom!)
    if abs(spec.exposure_ev) > 1e-6:
        out *= np.float32(2.0**spec.exposure_ev)

    # 3. Highlight & shadow recovery in linear luminance
    if abs(spec.highlights) > 1e-4 or abs(spec.shadows) > 1e-4:
        luma = np.maximum(0.2126 * out[:, :, 0] + 0.7152 * out[:, :, 1] + 0.0722 * out[:, :, 2], 1e-6)
        hi_weight = np.clip((luma - 0.5) / 0.5, 0.0, 1.0)
        sh_weight = np.clip((0.25 - luma) / 0.25, 0.0, 1.0)
        gain = np.power(2.0, spec.highlights * hi_weight + spec.shadows * sh_weight)
        out *= gain[..., None]

    # 4. Contrast pivot around 18% mid-gray
    if abs(spec.contrast) > 1e-4:
        pivot = np.float32(0.18)
        power = np.float32(1.0 + spec.contrast * 0.65)
        positive = np.maximum(out, 1e-6)
        out = np.where(out > 0.0, pivot * np.power(positive / pivot, power), out)

    # 5. Optional 3D LUT
    if spec.lut_path:
        lut_file = Path(spec.lut_path)
        if lut_file.exists():
            table, size = parse_cube_lut(str(lut_file))
            out = apply_cube_lut_trilinear(out, table, size, strength=spec.lut_strength)

    return np.maximum(out, 0.0).astype(np.float32)


def _estimate_skin_weight(linear_img: np.ndarray) -> np.ndarray:
    """Estimate smooth [0, 1] skin-tone weight in YCrCb space."""
    import cv2
    import numpy as np

    srgb_u8 = np.clip(np.round(linear_to_srgb(linear_img) * 255.0), 0, 255).astype(np.uint8)
    ycrcb = cv2.cvtColor(srgb_u8, cv2.COLOR_RGB2YCrCb).astype(np.float32)
    cr = ycrcb[:, :, 1]
    cb = ycrcb[:, :, 2]
    # Gaussian falloff around canonical skin chroma center (Cr=153, Cb=102)
    dist2 = ((cr - 153.0) / 22.0) ** 2 + ((cb - 102.0) / 22.0) ** 2
    return np.exp(-0.5 * dist2).astype(np.float32)


def apply_local_layer(
    base_img: np.ndarray,
    mask_f32: np.ndarray,
    layer: LocalMaskLayer,
) -> np.ndarray:
    """Apply a local mask layer with optional skin-tone protection."""
    import numpy as np

    if layer.opacity <= 0.0:
        return base_img

    graded = base_img.astype(np.float32, copy=True)
    if abs(layer.exposure_ev) > 1e-6:
        graded *= np.float32(2.0**layer.exposure_ev)

    if abs(layer.dehaze) > 1e-4:
        black_lift = np.float32(layer.dehaze * 0.03)
        graded = np.maximum(graded - black_lift, 0.0) * np.float32(1.0 + layer.dehaze * 0.15)

    if abs(layer.saturation) > 1e-4:
        luma = (0.2126 * graded[:, :, 0] + 0.7152 * graded[:, :, 1] + 0.0722 * graded[:, :, 2])[..., None]
        sat_scale = 1.0 + layer.saturation
        if layer.skin_protect:
            skin_w = _estimate_skin_weight(base_img)[..., None]
            # Limit saturation boost/shift on skin pixels to 25%
            sat_scale_map = 1.0 + layer.saturation * (1.0 - 0.75 * skin_w)
            graded = luma + (graded - luma) * sat_scale_map
        else:
            graded = luma + (graded - luma) * np.float32(sat_scale)

    alpha = np.clip(mask_f32 * layer.opacity, 0.0, 1.0)[..., None]
    if layer.blend_mode == "multiply":
        blended = base_img * np.clip(graded, 0.0, 2.0)
    elif layer.blend_mode == "screen":
        b_c = np.clip(base_img, 0.0, 1.0)
        g_c = np.clip(graded, 0.0, 1.0)
        blended = 1.0 - (1.0 - b_c) * (1.0 - g_c)
    elif layer.blend_mode == "soft_light":
        b_c = np.clip(base_img, 0.0, 1.0)
        g_c = np.clip(graded, 0.0, 1.0)
        blended = (1.0 - 2.0 * g_c) * (b_c**2) + 2.0 * g_c * b_c
    else:
        blended = graded

    return (base_img * (1.0 - alpha) + blended * alpha).astype(np.float32)


def apply_effects(
    img: np.ndarray,
    spec: EffectsSpec,
    full_shape: tuple[int, int] | None = None,
    y_offset: int = 0,
) -> np.ndarray:
    """Apply clarity, radial vignette, and film grain in linear float32."""
    import cv2
    import numpy as np

    out = img.astype(np.float32, copy=True)

    if abs(spec.clarity) > 1e-4:
        blurred = cv2.GaussianBlur(out, (9, 9), sigmaX=2.5)
        detail = out - blurred
        out = np.maximum(out + detail * np.float32(spec.clarity * 0.6), 0.0)

    if abs(spec.vignette) > 1e-4:
        tile_h, tile_w = out.shape[:2]
        total_h, total_w = full_shape if full_shape is not None else (tile_h, tile_w)
        ys = (np.arange(y_offset, y_offset + tile_h, dtype=np.float32) + 0.5) / float(total_h) - 0.5
        xs = (np.arange(0, tile_w, dtype=np.float32) + 0.5) / float(total_w) - 0.5
        r2 = (ys[:, None] ** 2) + (xs[None, :] ** 2)
        vig_gain = np.clip(1.0 + spec.vignette * (r2 * 2.2), 0.1, 2.0)
        out *= vig_gain[..., None]

    if spec.grain_amount > 1e-4:
        tile_h, tile_w = out.shape[:2]
        noise = np.empty((tile_h, tile_w, 1), dtype=np.float32)
        for row_idx in range(tile_h):
            rng = np.random.default_rng(1337 + y_offset + row_idx)
            noise[row_idx, :, 0] = rng.normal(0.0, spec.grain_amount * 0.025, size=tile_w)
        out = np.maximum(out + noise, 0.0)

    return out.astype(np.float32)
