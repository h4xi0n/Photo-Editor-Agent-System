"""Test #1: Pydantic v2 immutability, extra='forbid', field bounds, and JSON round-trips."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from peas.models import (
    ExifMetadata,
    ExportedArtifact,
    ExportTarget,
    HandoffBrief,
    HistogramSummary,
    MaskDescriptor,
    PhotoEditRecipe,
    PhotoProbeManifest,
    QCAuditReport,
    QCCheckResult,
    RenderManifest,
)


def test_handoff_brief_immutable_and_extra_forbid() -> None:
    brief = HandoffBrief(task_id="t1", input_path="a.jpg", output_dir="out")
    with pytest.raises(ValidationError):
        brief.task_id = "t2"  # type: ignore[misc]
    with pytest.raises(ValidationError):
        HandoffBrief(task_id="t1", input_path="a.jpg", output_dir="out", unknown_key=1)  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        HandoffBrief(task_id="t1", input_path="a.jpg", output_dir="out", current_tier=7)

    roundtrip = HandoffBrief.model_validate_json(brief.model_dump_json())
    assert roundtrip == brief


def test_recipe_bounds_and_roundtrip() -> None:
    with pytest.raises(ValidationError):
        PhotoEditRecipe(tile_height=128)
    with pytest.raises(ValidationError):
        PhotoEditRecipe(tile_height=2048)
    with pytest.raises(ValidationError):
        ExportTarget(bit_depth=12)  # type: ignore[arg-type]

    recipe = PhotoEditRecipe(tile_height=512, exports=(ExportTarget(format="TIFF", bit_depth=16),))
    assert PhotoEditRecipe.model_validate_json(recipe.model_dump_json()) == recipe


def test_probe_mask_qc_and_render_manifest_roundtrip() -> None:
    zeros = (0,) * 256
    probe = PhotoProbeManifest(
        source_path="in.png",
        format="PNG",
        is_raw=False,
        width=100,
        height=80,
        bit_depth=16,
        color_space="sRGB",
        icc_profile_name="sRGB",
        exif=ExifMetadata(camera_make="TestCam"),
        histogram_linear=HistogramSummary(
            bins_r=zeros,
            bins_g=zeros,
            bins_b=zeros,
            bins_luma=zeros,
            highlight_clip_pct=0.0,
            shadow_crush_pct=0.0,
        ),
    )
    assert PhotoProbeManifest.model_validate_json(probe.model_dump_json()) == probe

    mask = MaskDescriptor(
        mask_id="subject",
        label="subject",
        mask_path="masks/subject.png",
        proxy_width=512,
        proxy_height=512,
        feather_px=4.0,
        area_pct=25.0,
        backend="color_range",
    )
    assert MaskDescriptor.model_validate_json(mask.model_dump_json()) == mask

    qc = QCAuditReport(
        status="PASS",
        checks={
            "clipping": QCCheckResult(
                name="clipping", passed=True, metric_value=0.1, threshold=5.0
            )
        },
    )
    assert QCAuditReport.model_validate_json(qc.model_dump_json()) == qc

    manifest = RenderManifest(
        task_id="t1",
        outputs=(
            ExportedArtifact(
                path="out/a.tiff",
                format="TIFF",
                bit_depth=16,
                color_space="sRGB",
                sha256="a" * 64,
            ),
        ),
        recipe_path=".peas/context/t1/recipe.json",
    )
    assert RenderManifest.model_validate_json(manifest.model_dump_json()) == manifest
