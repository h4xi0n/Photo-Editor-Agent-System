"""Optional extra detection and fail-fast guards."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Literal

from peas.models.errors import PeasMissingExtraError

ExtraName = Literal[
    "raw",
    "modern",
    "hdr",
    "color",
    "ai-mask",
    "vips",
    "design",
    "metadata",
]

EXTRA_MODULES: dict[ExtraName, str] = {
    "raw": "rawpy",
    "modern": "pillow_heif",
    "hdr": "OpenEXR",
    "color": "PyOpenColorIO",
    "ai-mask": "onnxruntime",
    "vips": "pyvips",
    "design": "psd_tools",
    "metadata": "piexif",
}

RAW_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".arw",
        ".cr2",
        ".cr3",
        ".crw",
        ".nef",
        ".nrw",
        ".dng",
        ".raf",
        ".orf",
        ".rw2",
        ".rwl",
        ".srw",
        ".pef",
        ".sr2",
        ".srf",
        ".3fr",
        ".fff",
        ".iiq",
        ".x3f",
        ".gpr",
        ".mrw",
        ".erf",
        ".kdc",
        ".dcr",
        ".mef",
        ".mos",
    }
)


def is_raw_path(path: Path | str) -> bool:
    """Return True if *path* has a supported camera RAW file extension."""
    return Path(path).suffix.lower() in RAW_EXTENSIONS


def has_extra(extra: ExtraName) -> bool:
    """Check whether an optional extra's module is importable without importing it."""
    module_name = EXTRA_MODULES[extra]
    return importlib.util.find_spec(module_name) is not None


def require_extra(extra: ExtraName) -> None:
    """Raise PeasMissingExtraError with install hint if *extra* is unavailable."""
    if not has_extra(extra):
        raise PeasMissingExtraError(extra=extra)


def detect_extras() -> dict[ExtraName, bool]:
    """Return availability map for all PEAS optional extras."""
    return {name: has_extra(name) for name in EXTRA_MODULES}
