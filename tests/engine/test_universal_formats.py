"""Universal file & RAW ingest/export format tests."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import tifffile
from PIL import Image

from peas.engine.ingest import _EXT_TO_FORMAT, load_linear_float32, probe_photo
from peas.engine.renderer import render_recipe
from peas.models import ExportTarget, PeasCorruptInputError, PeasMissingExtraError, PhotoEditRecipe
from peas.utils.extras import RAW_EXTENSIONS


@pytest.mark.parametrize("ext,expected_fmt", sorted(_EXT_TO_FORMAT.items()))
def test_ext_to_format_mapping(ext: str, expected_fmt: str) -> None:
    assert _EXT_TO_FORMAT[ext] == expected_fmt
    assert len(_EXT_TO_FORMAT) >= 40


def test_raw_extensions_complete() -> None:
    assert len(RAW_EXTENSIONS) == 26
    for ext in RAW_EXTENSIONS:
        assert ext in _EXT_TO_FORMAT


@pytest.mark.parametrize(
    "filename,pil_fmt",
    [
        ("sample.png", "PNG"),
        ("sample.jpg", "JPEG"),
        ("sample.webp", "WEBP"),
        ("sample.bmp", "BMP"),
        ("sample.tga", "TGA"),
        ("sample.ppm", "PPM"),
    ],
)
def test_core_raster_decode_contiguous_float32(
    tmp_path: Path, filename: str, pil_fmt: str
) -> None:
    arr = np.full((16, 20, 3), 128, dtype=np.uint8)
    path = tmp_path / filename
    Image.fromarray(arr, mode="RGB").save(path, format=pil_fmt)

    linear = load_linear_float32(path)
    assert linear.dtype == np.float32
    assert linear.shape == (16, 20, 3)
    assert linear.flags["C_CONTIGUOUS"]
    probe = probe_photo(path)
    assert probe.width == 20
    assert probe.height == 16
    assert probe.bit_depth == 8


def test_grayscale_and_rgba_normalization(tmp_path: Path) -> None:
    gray = np.full((12, 14), 180, dtype=np.uint8)
    gray_path = tmp_path / "gray.png"
    Image.fromarray(gray, mode="L").save(gray_path)
    out_gray = load_linear_float32(gray_path)
    assert out_gray.shape == (12, 14, 3)
    assert out_gray.dtype == np.float32

    rgba = np.full((12, 14, 4), 200, dtype=np.uint8)
    rgba_path = tmp_path / "rgba.png"
    Image.fromarray(rgba, mode="RGBA").save(rgba_path)
    out_rgba = load_linear_float32(rgba_path)
    assert out_rgba.shape == (12, 14, 3)
    assert out_rgba.dtype == np.float32


def test_multiframe_gif_and_multipage_tiff_frame_zero(tmp_path: Path) -> None:
    f0 = Image.fromarray(np.zeros((8, 8, 3), dtype=np.uint8), mode="RGB")
    f1 = Image.fromarray(np.full((8, 8, 3), 255, dtype=np.uint8), mode="RGB")
    gif_path = tmp_path / "anim.gif"
    f0.save(gif_path, save_all=True, append_images=[f1], duration=100, loop=0)
    gif_arr = load_linear_float32(gif_path)
    assert gif_arr.shape == (8, 8, 3)
    assert float(np.mean(gif_arr)) < 0.05

    tiff_path = tmp_path / "multi.tiff"
    pages = np.stack(
        [
            np.zeros((8, 8, 3), dtype=np.uint16),
            np.full((8, 8, 3), 65535, dtype=np.uint16),
        ],
        axis=0,
    )
    tifffile.imwrite(str(tiff_path), pages)
    tiff_arr = load_linear_float32(tiff_path)
    assert tiff_arr.shape == (8, 8, 3)
    assert float(np.mean(tiff_arr)) < 0.01


def test_tiff_32f_and_hdr_preserve_above_one(tmp_path: Path) -> None:
    hdr_arr = np.full((10, 12, 3), 2.5, dtype=np.float32)
    tiff32_path = tmp_path / "hdr32.tiff"
    tifffile.imwrite(str(tiff32_path), hdr_arr)

    loaded = load_linear_float32(tiff32_path)
    assert loaded.dtype == np.float32
    assert float(np.max(loaded)) > 2.0
    probe = probe_photo(tiff32_path)
    assert probe.bit_depth == 32

    recipe = PhotoEditRecipe(
        exports=(
            ExportTarget(format="TIFF", bit_depth=32),
            ExportTarget(format="PNG", bit_depth=16),
            ExportTarget(format="JP2", bit_depth=8),
        )
    )
    exported = render_recipe(tiff32_path, tmp_path / "out", recipe)
    assert len(exported) == 3
    reloaded_32 = load_linear_float32(exported[0][0])
    assert float(np.max(reloaded_32)) > 2.0
    assert exported[1][0].exists()
    assert exported[2][0].exists()


def test_corrupt_and_zero_byte_inputs(tmp_path: Path) -> None:
    empty = tmp_path / "empty.png"
    empty.write_bytes(b"")
    with pytest.raises(PeasCorruptInputError):
        load_linear_float32(empty)

    bad = tmp_path / "corrupt.jpg"
    bad.write_bytes(b"not-a-jpeg")
    with pytest.raises(PeasCorruptInputError):
        load_linear_float32(bad)


def test_missing_optional_extras_raise_peas_missing_extra(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("peas.engine.ingest.has_extra", lambda _name: False)
    monkeypatch.setattr("peas.engine.ingest.require_extra", lambda extra: (_ for _ in ()).throw(PeasMissingExtraError(extra)))
    monkeypatch.setattr("importlib.util.find_spec", lambda _name: None)

    raw_file = tmp_path / "test.arw"
    raw_file.write_bytes(b"RAWBYTES")
    with pytest.raises(PeasMissingExtraError) as raw_exc:
        load_linear_float32(raw_file)
    assert "peas[raw]" in str(raw_exc.value)

    heic_file = tmp_path / "test.heic"
    heic_file.write_bytes(b"HEICBYTES")
    with pytest.raises(PeasMissingExtraError) as mod_exc:
        load_linear_float32(heic_file)
    assert "peas[modern]" in str(mod_exc.value)

    svg_file = tmp_path / "test.svg"
    svg_file.write_text("<svg></svg>", encoding="utf-8")
    with pytest.raises(PeasMissingExtraError) as des_exc:
        load_linear_float32(svg_file)
    assert "peas[design]" in str(des_exc.value)
