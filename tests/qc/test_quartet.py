"""Test #14: Photo Quality Quartet checks and deterministic remediation routing."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from peas.qc.orchestrator import evaluate_photo_qc


def test_quartet_pass_and_failure_routing(tmp_path: Path) -> None:
    # 1. Clean image -> PASS
    clean_path = tmp_path / "clean.png"
    clean = np.full((64, 64, 3), 128, dtype=np.uint8)
    Image.fromarray(clean, mode="RGB").save(clean_path, format="PNG")
    report_ok = evaluate_photo_qc(clean_path)
    assert report_ok.status == "PASS"
    assert report_ok.remediation_target is None

    # 2. Clipped highlights -> FAIL -> peas-colorist
    clipped_path = tmp_path / "clipped.png"
    clipped = np.full((64, 64, 3), 255, dtype=np.uint8)
    Image.fromarray(clipped, mode="RGB").save(clipped_path, format="PNG")
    report_clip = evaluate_photo_qc(clipped_path)
    assert report_clip.status == "FAIL"
    assert report_clip.checks["clipping"].passed is False
    assert report_clip.remediation_target == "peas-colorist"

    # 3. Halo overshoot -> FAIL -> peas-local-grader
    halo_path = tmp_path / "halo.png"
    halo = np.zeros((64, 64, 3), dtype=np.uint8)
    halo[::2, ::2, :] = 250
    Image.fromarray(halo, mode="RGB").save(halo_path, format="PNG")
    report_halo = evaluate_photo_qc(halo_path, max_halo_ratio=0.1)
    assert report_halo.status == "FAIL"
    assert report_halo.checks["sharpness_halo"].passed is False
    assert report_halo.remediation_target == "peas-local-grader"

    # 4. Leaked GPS when strip_gps=True -> FAIL
    gps_path = tmp_path / "gps.jpg"
    pil = Image.fromarray(clean, mode="RGB")
    exif = pil.getexif()
    exif[34853] = {1: "N"}
    pil.save(gps_path, format="JPEG", exif=exif.tobytes())
    report_gps = evaluate_photo_qc(gps_path, strip_gps=True)
    assert report_gps.status == "FAIL"
    assert report_gps.checks["metadata_icc"].passed is False
