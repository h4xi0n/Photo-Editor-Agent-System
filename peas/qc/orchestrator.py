"""Tier 5 Photo Quality Quartet Orchestrator."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from peas.engine.ingest import load_linear_float32
from peas.models import PhotoProbeManifest, QCAuditReport
from peas.qc.clipping import check_clipping
from peas.qc.metadata import check_metadata_icc
from peas.qc.sharpness_halo import check_sharpness_halo
from peas.qc.skin_tone import check_skin_tone


def evaluate_photo_qc(
    rendered_path: Path | str,
    probe: PhotoProbeManifest | None = None,
    strip_gps: bool = True,
    require_icc: bool = False,
    max_clip_pct: float = 5.0,
    max_skin_oversat_pct: float = 15.0,
    max_halo_ratio: float = 0.35,
) -> QCAuditReport:
    """Run all 4 Photo Quality Quartet checks and determine remediation routing."""
    linear = load_linear_float32(rendered_path)

    c_clip = check_clipping(linear, max_clip_pct=max_clip_pct)
    c_skin = check_skin_tone(linear, max_oversat_pct=max_skin_oversat_pct)
    c_halo = check_sharpness_halo(linear, max_halo_ratio=max_halo_ratio)
    c_meta = check_metadata_icc(
        rendered_path,
        strip_gps=strip_gps,
        require_icc=require_icc,
    )

    checks = {
        "clipping": c_clip,
        "skin_tone": c_skin,
        "sharpness_halo": c_halo,
        "metadata_icc": c_meta,
    }

    all_passed = all(c.passed for c in checks.values())
    remediation_target: Literal["peas-colorist", "peas-local-grader"] | None = None
    if not all_passed:
        if not c_clip.passed or not c_meta.passed:
            remediation_target = "peas-colorist"
        elif not c_skin.passed or not c_halo.passed:
            remediation_target = "peas-local-grader"

    failed_names = [name for name, res in checks.items() if not res.passed]
    notes = (
        "All Photo QC Quartet checks passed."
        if all_passed
        else f"Failed checks: {', '.join(failed_names)} -> route to {remediation_target}"
    )

    return QCAuditReport(
        status="PASS" if all_passed else "FAIL",
        checks=checks,
        remediation_target=remediation_target,
        notes=notes,
    )
