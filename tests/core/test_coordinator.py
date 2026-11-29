"""Test #6: Zero-token deterministic predicate routing."""

from __future__ import annotations

from peas.core.coordinator import evaluate_routing_predicates
from peas.models import HandoffBrief


def test_evaluate_routing_predicates_full_and_lite() -> None:
    full_all = HandoffBrief(
        task_id="t-all",
        mode="full",
        input_path="a.png",
        output_dir="out",
        mask_segment=True,
        geometry=True,
        restore=True,
        global_grade=True,
        local_grade=True,
        effects=True,
        run_qc=True,
    )
    assert evaluate_routing_predicates(full_all) == [
        "peas-ingest",
        "peas-masker",
        "peas-geometry",
        "peas-restorer",
        "peas-colorist",
        "peas-local-grader",
        "peas-effects",
        "peas-render-executor",
        "peas-qc-auditor",
        "peas-color-auditor",
        "peas-artifact-auditor",
        "peas-privacy-auditor",
        "peas-master-reviewer",
        "peas-documenter",
        "peas-publisher",
    ]

    lite_min = HandoffBrief(
        task_id="t-lite",
        mode="lite",
        input_path="a.png",
        output_dir="out",
        mask_segment=False,
        global_grade=True,
        run_qc=True,  # lite mode skips QC auditor
    )
    assert evaluate_routing_predicates(lite_min) == [
        "peas-ingest",
        "peas-colorist",
        "peas-render-executor",
        "peas-documenter",
        "peas-publisher",
    ]
