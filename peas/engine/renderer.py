"""Tier 4 Tiled Float32 Linear Renderer & 8/16-bit Exporter with EXIF/ICC & GPS strip."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from peas.engine.color import (
    apply_effects,
    apply_global_grade,
    apply_local_layer,
    linear_to_srgb,
    transform_working_space,
)
from peas.engine.geometry import apply_geometry
from peas.engine.ingest import load_linear_float32
from peas.engine.restorer import MAX_KERNEL_RADIUS, apply_restoration
from peas.models import MaskDescriptor, PeasMissingExtraError, PhotoEditRecipe
from peas.models.recipe import ExportBitDepth, ExportFormat
from peas.utils.extras import has_extra, is_raw_path

if TYPE_CHECKING:
    import numpy as np


def compute_overlap_px(recipe: PhotoEditRecipe) -> int:
    """Compute required tile overlap padding: >= 2 * max_kernel_radius."""
    return max(16, 2 * MAX_KERNEL_RADIUS)


def _load_proxy_masks(masks: dict[str, MaskDescriptor] | None) -> dict[str, np.ndarray]:
    import numpy as np
    from PIL import Image

    loaded: dict[str, np.ndarray] = {}
    if not masks:
        return loaded
    for mask_id, desc in masks.items():
        p = Path(desc.mask_path)
        if p.exists():
            with Image.open(p) as img:
                loaded[mask_id] = np.asarray(img.convert("L"), dtype=np.float32) / 255.0
    return loaded


def _upscale_mask_tile(
    proxy_mask: np.ndarray,
    full_h: int,
    full_w: int,
    y_start: int,
    y_end: int,
) -> np.ndarray:
    """Upscale only the `[y_start:y_end]` strip of a proxy mask to keep RSS low."""
    import cv2
    import numpy as np

    ph, pw = proxy_mask.shape[:2]
    strip_h = y_end - y_start
    if ph == full_h and pw == full_w:
        return proxy_mask[y_start:y_end, :]

    # Map full-res strip coordinates back to proxy fractional coordinates
    map_y = ((np.arange(y_start, y_end, dtype=np.float32) + 0.5) * (ph / float(full_h))) - 0.5
    map_x = ((np.arange(0, full_w, dtype=np.float32) + 0.5) * (pw / float(full_w))) - 0.5
    grid_x, grid_y = np.meshgrid(map_x, map_y)
    tile_mask = cv2.remap(
        proxy_mask,
        grid_x.astype(np.float32),
        grid_y.astype(np.float32),
        interpolation=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )
    return np.clip(tile_mask, 0.0, 1.0).reshape((strip_h, full_w)).astype(np.float32)


def render_tiled_linear(
    linear_img: np.ndarray,
    recipe: PhotoEditRecipe,
    proxy_masks: dict[str, np.ndarray] | None = None,
    in_place: bool = False,
) -> np.ndarray:
    """Execute the full PhotoEditRecipe in horizontal float32 tiles with overlap padding."""
    import numpy as np

    working = apply_geometry(linear_img.astype(np.float32, copy=False), recipe.geometry)
    full_h, full_w = working.shape[:2]
    tile_h = recipe.tile_height
    overlap = compute_overlap_px(recipe)
    masks_map = proxy_masks or {}

    can_overwrite = in_place and working is linear_img
    output = working if can_overwrite else np.empty((full_h, full_w, 3), dtype=np.float32)
    prev_tail: np.ndarray | None = None

    for y0 in range(0, full_h, tile_h):
        y1 = min(full_h, y0 + tile_h)
        pad_top = max(0, y0 - overlap)
        pad_bot = min(full_h, y1 + overlap)

        if can_overwrite and prev_tail is not None and pad_top < y0:
            top_ctx = prev_tail[-(y0 - pad_top) :, :, :]
            tile = np.concatenate([top_ctx, working[y0:pad_bot, :, :]], axis=0)
        else:
            tile = working[pad_top:pad_bot, :, :].copy()

        if can_overwrite and y1 < full_h:
            # Preserve bottom overlap rows before in-place write so next tile reads ungraded context
            tail_start = max(y0, y1 - overlap)
            prev_tail = working[tail_start:y1, :, :].copy()

        if recipe.working_space == "ACEScg":
            tile = transform_working_space(tile, "ACEScg", direction="to_working")

        if (
            recipe.restoration.denoise_luma > 0.0
            or recipe.restoration.denoise_chroma > 0.0
            or recipe.restoration.ca_fix
        ):
            tile = apply_restoration(tile, recipe.restoration)

        tile = apply_global_grade(tile, recipe.global_grade)

        for layer in recipe.local_layers:
            if layer.mask_id in masks_map:
                mask_tile = _upscale_mask_tile(
                    masks_map[layer.mask_id],
                    full_h=full_h,
                    full_w=full_w,
                    y_start=pad_top,
                    y_end=pad_bot,
                )
                tile = apply_local_layer(tile, mask_tile, layer)

        tile = apply_effects(
            tile,
            recipe.effects,
            full_shape=(full_h, full_w),
            y_offset=pad_top,
        )

        if recipe.working_space == "ACEScg":
            tile = transform_working_space(tile, "ACEScg", direction="from_working")

        inner_start = y0 - pad_top
        inner_end = inner_start + (y1 - y0)
        output[y0:y1, :, :] = tile[inner_start:inner_end, :, :]

    return output


def _extract_raw_exif_bytes(source_path: Path, strip_gps: bool) -> tuple[bytes | None, bytes | None]:
    if not has_extra("metadata") or importlib.util.find_spec("exifread") is None:
        return None, None
    try:
        import exifread
        import piexif

        with open(source_path, "rb") as handle:
            tags = exifread.process_file(handle, details=False)

        zeroth: dict[int, object] = {}
        exif_ifd: dict[int, object] = {}

        if "Image Make" in tags:
            zeroth[piexif.ImageIFD.Make] = str(tags["Image Make"]).strip().encode("utf-8")
        if "Image Model" in tags:
            zeroth[piexif.ImageIFD.Model] = str(tags["Image Model"]).strip().encode("utf-8")
        if "EXIF DateTimeOriginal" in tags:
            exif_ifd[piexif.ExifIFD.DateTimeOriginal] = (
                str(tags["EXIF DateTimeOriginal"]).strip().encode("utf-8")
            )
        if "EXIF ISOSpeedRatings" in tags:
            try:
                exif_ifd[piexif.ExifIFD.ISOSpeedRatings] = int(
                    str(tags["EXIF ISOSpeedRatings"]).strip()
                )
            except (TypeError, ValueError):
                pass

        exif_dict: dict[str, object] = {"0th": zeroth, "Exif": exif_ifd}
        if not strip_gps:
            # GPS IFD 34853 is omitted when strip_gps=True
            pass
        return piexif.dump(exif_dict), None
    except Exception:
        return None, None


def _extract_sanitized_exif_and_icc(
    source_path: Path,
    strip_gps: bool,
) -> tuple[bytes | None, bytes | None]:
    from PIL import Image

    if is_raw_path(source_path):
        return _extract_raw_exif_bytes(source_path, strip_gps=strip_gps)

    try:
        with Image.open(source_path) as img:
            icc_bytes = img.info.get("icc_profile")
            exif = img.getexif()
            if exif:
                if strip_gps and 34853 in exif:
                    del exif[34853]
                exif_bytes = exif.tobytes()
            else:
                exif_bytes = None
            return exif_bytes, icc_bytes
    except Exception:
        return None, None


def _write_export_file(
    linear_img: np.ndarray,
    out_path: Path,
    fmt: ExportFormat,
    bit_depth: ExportBitDepth,
    quality: int,
    exif_bytes: bytes | None,
    icc_bytes: bytes | None,
) -> None:
    import cv2
    import numpy as np
    from PIL import Image

    if fmt == "EXR":
        linear_f32 = np.ascontiguousarray(linear_img, dtype=np.float32)
        if has_extra("hdr"):
            import Imath
            import OpenEXR

            h, w = linear_f32.shape[:2]
            header = OpenEXR.Header(w, h)
            pt = Imath.PixelType(Imath.PixelType.FLOAT)
            header["channels"] = {
                "R": Imath.Channel(pt),
                "G": Imath.Channel(pt),
                "B": Imath.Channel(pt),
            }
            out = OpenEXR.OutputFile(str(out_path), header)
            out.writePixels(
                {
                    "R": linear_f32[:, :, 0].tobytes(),
                    "G": linear_f32[:, :, 1].tobytes(),
                    "B": linear_f32[:, :, 2].tobytes(),
                }
            )
            out.close()
            return
        if importlib.util.find_spec("imageio") is not None:
            import imageio.v3 as iio

            iio.imwrite(str(out_path), linear_f32)
            return
        bgr_f32 = cv2.cvtColor(linear_f32, cv2.COLOR_RGB2BGR)
        if cv2.imwrite(str(out_path), bgr_f32):
            return
        raise PeasMissingExtraError("hdr")

    if fmt == "TIFF":
        import tifffile

        extratags = []
        if icc_bytes:
            extratags.append((34675, "B", len(icc_bytes), icc_bytes, False))
        if bit_depth == 32:
            data = np.ascontiguousarray(linear_img, dtype=np.float32)
        else:
            encoded = linear_to_srgb(linear_img)
            clipped = np.clip(encoded, 0.0, 1.0)
            if bit_depth == 16:
                data = np.round(clipped * 65535.0).astype(np.uint16)
            else:
                data = np.round(clipped * 255.0).astype(np.uint8)
        tifffile.imwrite(str(out_path), data, extratags=extratags)
        return

    encoded = linear_to_srgb(linear_img)
    clipped = np.clip(encoded, 0.0, 1.0)

    if fmt == "PNG" and bit_depth == 16:
        data16 = np.round(clipped * 65535.0).astype(np.uint16)
        bgr16 = cv2.cvtColor(data16, cv2.COLOR_RGB2BGR)
        cv2.imwrite(str(out_path), bgr16)
        return

    if fmt == "JP2":
        if bit_depth == 16:
            data16 = np.round(clipped * 65535.0).astype(np.uint16)
            bgr16 = cv2.cvtColor(data16, cv2.COLOR_RGB2BGR)
            if cv2.imwrite(str(out_path), bgr16):
                return
        data8 = np.round(clipped * 255.0).astype(np.uint8)
        Image.fromarray(data8, mode="RGB").save(out_path, format="JPEG2000")
        return

    if fmt in ("HEIF", "AVIF"):
        if importlib.util.find_spec("pillow_heif") is None:
            raise PeasMissingExtraError("modern")
        import pillow_heif

        pillow_heif.register_heif_opener()
        data8 = np.round(clipped * 255.0).astype(np.uint8)
        pil_img = Image.fromarray(data8, mode="RGB")
        save_kwargs: dict[str, object] = {"quality": quality}
        if exif_bytes is not None:
            save_kwargs["exif"] = exif_bytes
        if icc_bytes is not None:
            save_kwargs["icc_profile"] = icc_bytes
        pil_img.save(out_path, format=fmt, **save_kwargs)
        return

    if fmt == "JXL":
        if importlib.util.find_spec("pillow_jxl") is None:
            raise PeasMissingExtraError("modern")
        import pillow_jxl  # noqa: F401

        data8 = np.round(clipped * 255.0).astype(np.uint8)
        Image.fromarray(data8, mode="RGB").save(out_path, format="JXL", quality=quality)
        return

    data8 = np.round(clipped * 255.0).astype(np.uint8)
    pil_img = Image.fromarray(data8, mode="RGB")
    save_kwargs = {}
    if fmt in ("JPEG", "WEBP"):
        save_kwargs["quality"] = quality
    if exif_bytes is not None:
        save_kwargs["exif"] = exif_bytes
    if icc_bytes is not None:
        save_kwargs["icc_profile"] = icc_bytes
    pil_img.save(out_path, format=fmt, **save_kwargs)


def render_recipe(
    input_path: Path | str,
    output_dir: Path | str,
    recipe: PhotoEditRecipe,
    masks: dict[str, MaskDescriptor] | None = None,
    stem: str | None = None,
) -> list[
    tuple[
        Path,
        ExportFormat,
        ExportBitDepth,
        Literal["sRGB", "Display P3", "ACEScg"],
    ]
]:
    """Decode *input_path*, execute tiled float32 render, and export all recipe targets."""
    src = Path(input_path)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    base_stem = stem or src.stem

    linear = load_linear_float32(src)
    proxy_masks = _load_proxy_masks(masks)
    rendered_linear = render_tiled_linear(linear, recipe, proxy_masks=proxy_masks, in_place=True)

    ext_map: dict[ExportFormat, str] = {
        "TIFF": ".tiff",
        "PNG": ".png",
        "JPEG": ".jpg",
        "WEBP": ".webp",
        "JP2": ".jp2",
        "AVIF": ".avif",
        "HEIF": ".heif",
        "JXL": ".jxl",
        "EXR": ".exr",
    }
    exported: list[
        tuple[
            Path,
            ExportFormat,
            ExportBitDepth,
            Literal["sRGB", "Display P3", "ACEScg"],
        ]
    ] = []

    for idx, target in enumerate(recipe.exports):
        suffix = ext_map[target.format]
        name = f"{base_stem}{suffix}" if idx == 0 else f"{base_stem}_{idx}{suffix}"
        out_path = out_dir / name
        exif_bytes, icc_bytes = _extract_sanitized_exif_and_icc(src, strip_gps=target.strip_gps)
        _write_export_file(
            rendered_linear,
            out_path=out_path,
            fmt=target.format,
            bit_depth=target.bit_depth,
            quality=target.quality,
            exif_bytes=exif_bytes,
            icc_bytes=icc_bytes,
        )
        exported.append((out_path, target.format, target.bit_depth, target.color_space))

    return exported
