"""QC Check 4: Metadata, ICC profile, and GPS-strip verification."""

from __future__ import annotations

from pathlib import Path

from peas.models import QCCheckResult


def check_metadata_icc(
    rendered_path: Path | str,
    strip_gps: bool = True,
    require_icc: bool = False,
) -> QCCheckResult:
    """Verify GPS EXIF is stripped when *strip_gps=True* and ICC is present if required."""
    src = Path(rendered_path)
    has_gps = False
    has_icc = False

    if src.suffix.lower() in {".tif", ".tiff"}:
        import tifffile

        with tifffile.TiffFile(str(src)) as tif:
            page = tif.pages[0]
            has_icc = "ICCProfile" in page.tags
            has_gps = "GPSTag" in page.tags
    else:
        from PIL import Image

        with Image.open(src) as img:
            has_icc = bool(img.info.get("icc_profile"))
            exif = img.getexif()
            if exif and 34853 in exif:
                has_gps = True

    gps_ok = (not strip_gps) or (not has_gps)
    icc_ok = (not require_icc) or has_icc
    passed = gps_ok and icc_ok

    reasons: list[str] = []
    if not gps_ok:
        reasons.append("GPS EXIF leaked despite strip_gps=True")
    if not icc_ok:
        reasons.append("Missing required ICC profile")

    return QCCheckResult(
        name="metadata_icc",
        passed=passed,
        metric_value=0.0 if passed else 1.0,
        threshold=0.0,
        detail="; ".join(reasons) if reasons else "Metadata & GPS privacy verified",
    )
