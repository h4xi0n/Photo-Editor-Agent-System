"""Tier 1 Ingest — universal RAW/HDR/raster probing and linear float32 decoding."""

from __future__ import annotations

import importlib.util
import io
from pathlib import Path
from typing import TYPE_CHECKING

from peas.models import (
    ExifMetadata,
    HistogramSummary,
    PeasCorruptInputError,
    PeasMissingExtraError,
    PhotoProbeManifest,
)
from peas.models.probe import SupportedFormat
from peas.utils.extras import has_extra, is_raw_path, require_extra

if TYPE_CHECKING:
    import numpy as np

_EXT_TO_FORMAT: dict[str, SupportedFormat] = {
    # Camera RAW (26 extensions)
    ".arw": "ARW",
    ".cr2": "CR2",
    ".cr3": "CR3",
    ".crw": "RAW",
    ".nef": "NEF",
    ".nrw": "RAW",
    ".dng": "DNG",
    ".raf": "RAF",
    ".orf": "ORF",
    ".rw2": "RW2",
    ".rwl": "RAW",
    ".srw": "SRW",
    ".pef": "PEF",
    ".sr2": "RAW",
    ".srf": "RAW",
    ".3fr": "RAW",
    ".fff": "RAW",
    ".iiq": "RAW",
    ".x3f": "RAW",
    ".gpr": "RAW",
    ".mrw": "RAW",
    ".erf": "RAW",
    ".kdc": "RAW",
    ".dcr": "RAW",
    ".mef": "RAW",
    ".mos": "RAW",
    # Modern & HDR
    ".heic": "HEIF",
    ".heif": "HEIF",
    ".hif": "HEIF",
    ".avif": "AVIF",
    ".jxl": "JXL",
    ".exr": "EXR",
    ".hdr": "HDR",
    # Pro, Standard & Legacy Raster
    ".tif": "TIFF",
    ".tiff": "TIFF",
    ".png": "PNG",
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".webp": "WEBP",
    ".jp2": "JP2",
    ".j2k": "JP2",
    ".bmp": "BMP",
    ".tga": "TGA",
    ".gif": "GIF",
    ".ico": "BMP",
    ".ppm": "PNM",
    ".pgm": "PNM",
    ".pbm": "PNM",
    ".pnm": "PNM",
    # Design
    ".psd": "PSD",
    ".svg": "SVG",
}


def _detect_format(path: Path) -> SupportedFormat:
    fmt = _EXT_TO_FORMAT.get(path.suffix.lower())
    if fmt is None:
        raise PeasCorruptInputError(path, f"Unsupported image extension '{path.suffix}'")
    return fmt


def _validate_nonempty_file(path: Path) -> None:
    if not path.exists() or not path.is_file():
        raise PeasCorruptInputError(path, "File does not exist")
    if path.stat().st_size == 0:
        raise PeasCorruptInputError(path, "File is 0 bytes")


def _ensure_rgb_3ch(arr: np.ndarray, src: Path) -> np.ndarray:
    import numpy as np

    if arr.ndim == 2:
        arr = np.stack([arr, arr, arr], axis=-1)
    elif arr.ndim == 3 and arr.shape[2] == 1:
        arr = np.repeat(arr, 3, axis=-1)
    elif arr.ndim == 3 and arr.shape[2] >= 4:
        arr = arr[:, :, :3]
    elif arr.ndim != 3 or arr.shape[2] < 3:
        raise PeasCorruptInputError(src, f"Unsupported image shape {arr.shape}")
    return np.ascontiguousarray(arr[:, :, :3], dtype=np.float32)


def _decode_pillow_image(img: object, src: Path) -> np.ndarray:
    import numpy as np

    from peas.engine.color import srgb_to_linear

    if getattr(img, "n_frames", 1) > 1 and hasattr(img, "seek"):
        img.seek(0)  # type: ignore[attr-defined]
    img.load()  # type: ignore[attr-defined]
    arr = np.asarray(img)
    mode = getattr(img, "mode", "")
    if mode in ("I;16", "I;16B", "I;16L") or arr.dtype == np.uint16:
        return _ensure_rgb_3ch(arr, src) / 65535.0
    rgb = img.convert("RGB")  # type: ignore[attr-defined]
    arr_u8 = np.asarray(rgb, dtype=np.float32) / 255.0
    return np.ascontiguousarray(srgb_to_linear(arr_u8), dtype=np.float32)


def _extract_exif_pillow(img: object) -> tuple[ExifMetadata, str | None]:
    from PIL import ExifTags

    exif_data: dict[int, object] = {}
    has_gps = False
    icc_name: str | None = None

    info = getattr(img, "info", {}) or {}
    if "icc_profile" in info and info["icc_profile"]:
        icc_bytes = info["icc_profile"]
        if b"Display P3" in icc_bytes:
            icc_name = "Display P3"
        elif b"sRGB" in icc_bytes:
            icc_name = "sRGB"
        else:
            icc_name = "Embedded ICC"

    getexif = getattr(img, "getexif", None)
    if callable(getexif):
        try:
            raw_exif = getexif()
            if raw_exif:
                for tag_id, val in raw_exif.items():
                    exif_data[int(tag_id)] = val
                # Tag 34853 is GPSInfo IFD
                if 34853 in raw_exif or any(
                    ExifTags.TAGS.get(k) == "GPSInfo" for k in raw_exif
                ):
                    has_gps = True
        except Exception:
            pass

    tag_by_name = {v: k for k, v in ExifTags.TAGS.items()}

    def _get_str(name: str) -> str | None:
        val = exif_data.get(tag_by_name.get(name, -1))
        return str(val).strip() if val is not None else None

    def _get_int(name: str) -> int | None:
        val = exif_data.get(tag_by_name.get(name, -1))
        if val is None:
            return None
        try:
            return int(val)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return None

    def _get_float(name: str) -> float | None:
        val = exif_data.get(tag_by_name.get(name, -1))
        if val is None:
            return None
        try:
            return float(val)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return None

    meta = ExifMetadata(
        camera_make=_get_str("Make"),
        camera_model=_get_str("Model"),
        iso=_get_int("ISOSpeedRatings"),
        shutter_speed=_get_str("ExposureTime"),
        aperture=_get_float("FNumber"),
        focal_length_mm=_get_float("FocalLength"),
        wb_kelvin=None,
        has_gps=has_gps,
    )
    return meta, icc_name


def _extract_exif_raw(src: Path) -> ExifMetadata:
    if importlib.util.find_spec("exifread") is None:
        return ExifMetadata()
    try:
        import exifread

        with open(src, "rb") as handle:
            tags = exifread.process_file(handle, details=False)
        has_gps = any(k.startswith("GPS ") for k in tags)

        def _tag_str(key: str) -> str | None:
            val = tags.get(key)
            return str(val).strip() if val is not None else None

        iso_val: int | None = None
        if "EXIF ISOSpeedRatings" in tags:
            try:
                iso_val = int(str(tags["EXIF ISOSpeedRatings"]).strip())
            except (TypeError, ValueError):
                iso_val = None

        return ExifMetadata(
            camera_make=_tag_str("Image Make"),
            camera_model=_tag_str("Image Model"),
            iso=iso_val,
            shutter_speed=_tag_str("EXIF ExposureTime"),
            has_gps=has_gps,
        )
    except Exception:
        return ExifMetadata()


def _decode_raw(src: Path, allow_raw_preview_fallback: bool) -> np.ndarray:
    import numpy as np

    if has_extra("raw"):
        import rawpy

        try:
            with rawpy.imread(str(src)) as raw:
                rgb16 = raw.postprocess(
                    output_bps=16,
                    gamma=(1, 1),
                    no_auto_bright=True,
                    use_camera_wb=True,
                )
            return np.ascontiguousarray(rgb16, dtype=np.float32) / 65535.0
        except Exception as exc:
            raise PeasCorruptInputError(src, f"RAW decode failed: {exc}") from exc

    if allow_raw_preview_fallback:
        from PIL import Image, UnidentifiedImageError

        if importlib.util.find_spec("exifread") is not None:
            try:
                import exifread

                with open(src, "rb") as handle:
                    tags = exifread.process_file(handle, details=False)
                thumb = tags.get("JPEGThumbnail")
                if isinstance(thumb, (bytes, bytearray)) and len(thumb) > 0:
                    with Image.open(io.BytesIO(thumb)) as img:
                        return _decode_pillow_image(img, src)
            except Exception:
                pass
        try:
            with Image.open(src) as img:
                return _decode_pillow_image(img, src)
        except (UnidentifiedImageError, OSError, ValueError):
            pass

    require_extra("raw")
    raise PeasMissingExtraError("raw")  # pragma: no cover


def _decode_modern(src: Path, fmt: SupportedFormat) -> np.ndarray:
    from PIL import Image, UnidentifiedImageError

    if fmt in ("HEIF", "AVIF") and importlib.util.find_spec("pillow_heif") is not None:
        import pillow_heif

        pillow_heif.register_heif_opener()
        try:
            with Image.open(src) as img:
                return _decode_pillow_image(img, src)
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            raise PeasCorruptInputError(src, f"{fmt} decode failed: {exc}") from exc

    if fmt == "JXL" and importlib.util.find_spec("pillow_jxl") is not None:
        import pillow_jxl  # noqa: F401

        try:
            with Image.open(src) as img:
                return _decode_pillow_image(img, src)
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            raise PeasCorruptInputError(src, f"JXL decode failed: {exc}") from exc

    if has_extra("vips"):
        import numpy as np
        import pyvips

        from peas.engine.color import srgb_to_linear

        try:
            vimg = pyvips.Image.new_from_file(str(src))
            arr = vimg.numpy()
            if arr.dtype == np.uint16:
                return _ensure_rgb_3ch(arr, src) / 65535.0
            arr_u8 = _ensure_rgb_3ch(arr, src) / 255.0
            return np.ascontiguousarray(srgb_to_linear(arr_u8), dtype=np.float32)
        except Exception as exc:
            raise PeasCorruptInputError(src, f"pyvips decode failed: {exc}") from exc

    raise PeasMissingExtraError("modern")


def _decode_hdr(src: Path, fmt: SupportedFormat) -> np.ndarray:
    import cv2
    import numpy as np

    if fmt == "EXR" and has_extra("hdr"):
        import Imath
        import OpenEXR

        try:
            exr = OpenEXR.InputFile(str(src))
            dw = exr.header()["dataWindow"]
            width = dw.max.x - dw.min.x + 1
            height = dw.max.y - dw.min.y + 1
            pt = Imath.PixelType(Imath.PixelType.FLOAT)
            channels = exr.header()["channels"]
            r_bytes, g_bytes, b_bytes = (
                exr.channel(ch, pt) if ch in channels else None for ch in ("R", "G", "B")
            )
            if r_bytes is None or g_bytes is None or b_bytes is None:
                raise PeasCorruptInputError(src, "EXR missing RGB channels")
            r = np.frombuffer(r_bytes, dtype=np.float32).reshape((height, width))
            g = np.frombuffer(g_bytes, dtype=np.float32).reshape((height, width))
            b = np.frombuffer(b_bytes, dtype=np.float32).reshape((height, width))
            return np.ascontiguousarray(np.stack([r, g, b], axis=-1), dtype=np.float32)
        except PeasCorruptInputError:
            raise
        except Exception as exc:
            raise PeasCorruptInputError(src, f"EXR decode failed: {exc}") from exc

    if importlib.util.find_spec("imageio") is not None:
        try:
            import imageio.v3 as iio

            arr = iio.imread(str(src))
            return _ensure_rgb_3ch(np.asarray(arr, dtype=np.float32), src)
        except Exception:
            pass

    arr = cv2.imread(str(src), cv2.IMREAD_UNCHANGED)
    if arr is not None:
        if arr.ndim == 3 and arr.shape[2] >= 3:
            arr = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_BGR2RGB)
        return _ensure_rgb_3ch(arr, src)

    if not has_extra("hdr"):
        raise PeasMissingExtraError("hdr")
    raise PeasCorruptInputError(src, f"{fmt} decode failed")


def _decode_design(src: Path, fmt: SupportedFormat) -> np.ndarray:
    from PIL import Image, UnidentifiedImageError

    if fmt == "PSD":
        if has_extra("design"):
            from psd_tools import PSDImage

            try:
                psd = PSDImage.open(str(src))
                pil_img = psd.composite()
                return _decode_pillow_image(pil_img, src)
            except Exception as exc:
                raise PeasCorruptInputError(src, f"PSD decode failed: {exc}") from exc
        try:
            with Image.open(src) as img:
                return _decode_pillow_image(img, src)
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            raise PeasMissingExtraError("design") from exc

    # SVG
    if importlib.util.find_spec("cairosvg") is not None:
        import cairosvg

        try:
            png_bytes = cairosvg.svg2png(url=str(src))
            with Image.open(io.BytesIO(png_bytes)) as img:
                return _decode_pillow_image(img, src)
        except Exception as exc:
            raise PeasCorruptInputError(src, f"SVG decode failed: {exc}") from exc

    if has_extra("vips"):
        import numpy as np
        import pyvips

        from peas.engine.color import srgb_to_linear

        try:
            vimg = pyvips.Image.new_from_file(str(src))
            arr = _ensure_rgb_3ch(vimg.numpy(), src) / 255.0
            return np.ascontiguousarray(srgb_to_linear(arr), dtype=np.float32)
        except Exception as exc:
            raise PeasCorruptInputError(src, f"SVG pyvips decode failed: {exc}") from exc

    raise PeasMissingExtraError("design")


def load_linear_float32(
    path: Path | str,
    allow_raw_preview_fallback: bool = False,
) -> np.ndarray:
    """Decode *path* into a contiguous RGB `np.float32` array in linear light `[0.0, 1.0+]`."""
    import numpy as np

    src = Path(path)
    _validate_nonempty_file(src)
    fmt = _detect_format(src)

    if is_raw_path(src):
        return _decode_raw(src, allow_raw_preview_fallback=allow_raw_preview_fallback)

    if fmt in ("HEIF", "AVIF", "JXL"):
        return _decode_modern(src, fmt)

    if fmt in ("EXR", "HDR"):
        return _decode_hdr(src, fmt)

    if fmt in ("PSD", "SVG"):
        return _decode_design(src, fmt)

    from peas.engine.color import srgb_to_linear

    if fmt == "TIFF":
        import tifffile

        try:
            arr = tifffile.imread(str(src))
        except Exception as exc:
            raise PeasCorruptInputError(src, f"TIFF decode failed: {exc}") from exc

        if arr.ndim == 4:
            arr = arr[0]
        arr_3ch = _ensure_rgb_3ch(arr, src) if np.issubdtype(arr.dtype, np.floating) else None
        if arr_3ch is not None:
            return arr_3ch

        if arr.ndim == 2:
            arr = np.stack([arr, arr, arr], axis=-1)
        elif arr.ndim == 3 and arr.shape[2] >= 4:
            arr = arr[:, :, :3]
        elif arr.ndim != 3 or arr.shape[2] < 3:
            raise PeasCorruptInputError(src, f"Unsupported TIFF shape {arr.shape}")

        if arr.dtype == np.uint16:
            return np.ascontiguousarray(arr, dtype=np.float32) / 65535.0
        if arr.dtype == np.uint8:
            return np.ascontiguousarray(
                srgb_to_linear(arr.astype(np.float32) / 255.0),
                dtype=np.float32,
            )
        raise PeasCorruptInputError(src, f"Unsupported TIFF dtype {arr.dtype}")

    from PIL import Image, UnidentifiedImageError

    try:
        with Image.open(src) as img:
            return _decode_pillow_image(img, src)
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise PeasCorruptInputError(src, f"Image decode failed: {exc}") from exc


def probe_photo(path: Path | str) -> PhotoProbeManifest:
    """Probe *path* and return an immutable PhotoProbeManifest."""
    import numpy as np

    src = Path(path)
    _validate_nonempty_file(src)
    fmt = _detect_format(src)
    raw_flag = is_raw_path(src)

    if raw_flag:
        require_extra("raw")

    linear = load_linear_float32(src)
    height, width = int(linear.shape[0]), int(linear.shape[1])

    bit_depth = 8
    exif = ExifMetadata()
    icc_name: str | None = None

    if raw_flag:
        bit_depth = 16
        exif = _extract_exif_raw(src)
    elif fmt in ("EXR", "HDR"):
        bit_depth = 32
    elif fmt == "TIFF":
        import tifffile

        with tifffile.TiffFile(str(src)) as tif:
            page = tif.pages[0]
            bit_depth = int(page.bitspersample)
            if "ICCProfile" in page.tags:
                icc_name = "Embedded ICC"
            if "GPSTag" in page.tags:
                exif = exif.model_copy(update={"has_gps": True})
    elif fmt not in ("HEIF", "AVIF", "JXL", "SVG"):
        from PIL import Image

        try:
            with Image.open(src) as img:
                if img.mode in ("I;16", "I;16B", "I;16L"):
                    bit_depth = 16
                exif, icc_name = _extract_exif_pillow(img)
        except Exception:
            pass

    clipped = np.clip(linear, 0.0, 1.0)
    bins_r, _ = np.histogram(clipped[:, :, 0], bins=256, range=(0.0, 1.0))
    bins_g, _ = np.histogram(clipped[:, :, 1], bins=256, range=(0.0, 1.0))
    bins_b, _ = np.histogram(clipped[:, :, 2], bins=256, range=(0.0, 1.0))
    luma = 0.2126 * clipped[:, :, 0] + 0.7152 * clipped[:, :, 1] + 0.0722 * clipped[:, :, 2]
    bins_luma, _ = np.histogram(luma, bins=256, range=(0.0, 1.0))

    total_px = float(width * height)
    highlight_clip_pct = float(np.sum(np.max(linear, axis=2) >= 0.995) / total_px * 100.0)
    shadow_crush_pct = float(np.sum(np.min(linear, axis=2) <= 0.002) / total_px * 100.0)

    histogram = HistogramSummary(
        bins_r=tuple(int(x) for x in bins_r),
        bins_g=tuple(int(x) for x in bins_g),
        bins_b=tuple(int(x) for x in bins_b),
        bins_luma=tuple(int(x) for x in bins_luma),
        highlight_clip_pct=round(highlight_clip_pct, 4),
        shadow_crush_pct=round(shadow_crush_pct, 4),
    )

    return PhotoProbeManifest(
        source_path=str(src),
        format=fmt,
        is_raw=raw_flag,
        width=width,
        height=height,
        bit_depth=bit_depth,
        color_space=icc_name or ("ACEScg" if fmt in ("EXR", "HDR") else "sRGB"),
        icc_profile_name=icc_name,
        exif=exif,
        histogram_linear=histogram,
    )
