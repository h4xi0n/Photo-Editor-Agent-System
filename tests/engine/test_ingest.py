"""Tests #4 & #8: Ingest fail-fast extra guard, corrupt input handling, and probe."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest
import tifffile

from peas.engine.ingest import probe_photo
from peas.models import PeasCorruptInputError, PeasMissingExtraError


def test_missing_raw_extra_raises_before_tier3(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw_file = tmp_path / "photo.arw"
    raw_file.write_bytes(b"RAWBYTES")
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: None)

    with pytest.raises(PeasMissingExtraError) as exc_info:
        probe_photo(raw_file)
    assert exc_info.value.extra == "raw"


def test_corrupt_and_zero_byte_inputs_raise(tmp_path: Path) -> None:
    empty = tmp_path / "empty.jpg"
    empty.write_bytes(b"")
    with pytest.raises(PeasCorruptInputError):
        probe_photo(empty)

    corrupt = tmp_path / "broken.png"
    corrupt.write_bytes(b"not-a-valid-png")
    with pytest.raises(PeasCorruptInputError):
        probe_photo(corrupt)


def test_probe_16bit_tiff_produces_linear_histogram(tmp_path: Path) -> None:
    tif_path = tmp_path / "test16.tiff"
    arr = np.full((32, 48, 3), 32768, dtype=np.uint16)
    tifffile.imwrite(str(tif_path), arr)

    manifest = probe_photo(tif_path)
    assert manifest.format == "TIFF"
    assert manifest.width == 48
    assert manifest.height == 32
    assert manifest.bit_depth == 16
    assert sum(manifest.histogram_linear.bins_luma) == 32 * 48
