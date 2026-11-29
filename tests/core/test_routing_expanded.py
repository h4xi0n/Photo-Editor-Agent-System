"""Expanded deterministic routing tests across Tiers 0-6 and v0.1.0 compatibility."""

from __future__ import annotations

from peas.core.coordinator import evaluate_routing_predicates
from peas.models import HandoffBrief


def test_expanded_routing_predicates_canonical_order() -> None:
    brief = HandoffBrief(
        task_id="peas-expanded-01",
        mode="full",
        input_path="photo.arw",
        output_dir="out",
        batch_plan=True,
        raw_develop=True,
        analyze_reference=True,
        mask_segment=True,
        depth_estimate=True,
        hdr_merge=True,
        focus_stack=True,
        pano_stitch=True,
        geometry=True,
        restore=True,
        inpaint=True,
        upscale=True,
        global_grade=True,
        local_grade=True,
        retouch=True,
        film_emulation=True,
        bw_master=True,
        effects=True,
        social_crop=True,
        print_master=True,
        watermark=True,
        run_qc=True,
    )
    assert evaluate_routing_predicates(brief) == [
        "peas-batch-planner",
        "peas-ingest",
        "peas-raw-developer",
        "peas-reference-analyzer",
        "peas-masker",
        "peas-depth-estimator",
        "peas-hdr-merger",
        "peas-focus-stacker",
        "peas-pano-stitcher",
        "peas-geometry",
        "peas-restorer",
        "peas-inpaint",
        "peas-upscaler",
        "peas-colorist",
        "peas-local-grader",
        "peas-retoucher",
        "peas-film-emulator",
        "peas-bw-master",
        "peas-effects",
        "peas-social-cropper",
        "peas-print-master",
        "peas-watermark",
        "peas-render-executor",
        "peas-qc-auditor",
        "peas-color-auditor",
        "peas-artifact-auditor",
        "peas-privacy-auditor",
        "peas-master-reviewer",
        "peas-documenter",
        "peas-publisher",
    ]


def test_v010_handoff_brief_backwards_compatibility() -> None:
    v010_payload = {
        "task_id": "legacy-001",
        "mode": "lite",
        "input_path": "img.jpg",
        "output_dir": "out",
        "intent": "warm",
        "current_tier": 0,
        "completed_tiers": [],
        "raw_ingest": False,
        "mask_segment": False,
        "geometry": False,
        "restore": False,
        "global_grade": True,
        "local_grade": False,
        "effects": False,
        "run_qc": True,
        "export_variants": False,
        "qc_retry_count": 0,
        "max_qc_retries": 2,
        "remediation_target": None,
    }
    brief = HandoffBrief.model_validate(v010_payload)
    assert brief.batch_plan is False
    assert brief.raw_develop is False
    assert brief.watermark is False
    assert evaluate_routing_predicates(brief) == [
        "peas-ingest",
        "peas-colorist",
        "peas-render-executor",
        "peas-documenter",
        "peas-publisher",
    ]
