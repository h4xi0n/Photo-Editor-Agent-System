"""Test #13: 50MP (8688x5792) RSS memory ceiling benchmark in isolated subprocess."""

from __future__ import annotations

import subprocess
import sys

import pytest


@pytest.mark.benchmark
def test_50mp_tiled_render_memory_ceiling() -> None:
    """Verify peak RSS delta stays <= 2.5x uncompressed 16-bit 50MP buffer (~750 MB)."""
    script = """
import os, psutil, numpy as np
from peas.engine.renderer import render_tiled_linear
from peas.models import GlobalGradeSpec, PhotoEditRecipe

proc = psutil.Process(os.getpid())
h, w = 5792, 8688  # 50.3 MP
buf_16bit_bytes = h * w * 3 * 2  # ~301.9 MB

rss_before = proc.memory_info().rss
img = np.full((h, w, 3), 0.25, dtype=np.float32)
recipe = PhotoEditRecipe(tile_height=512, global_grade=GlobalGradeSpec(exposure_ev=0.2))
out = render_tiled_linear(img, recipe, in_place=True)
rss_after = proc.memory_info().rss
del out, img

rss_delta = rss_after - rss_before
ratio = rss_delta / float(buf_16bit_bytes)
print(f"RSS_RATIO={ratio:.3f}")
assert ratio <= 2.5, f"Peak RSS delta ratio {ratio:.2f}x exceeded 2.5x"
"""
    proc = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Benchmark failed:\n{proc.stdout}\n{proc.stderr}"
