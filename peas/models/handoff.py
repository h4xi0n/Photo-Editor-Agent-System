"""HandoffBrief contract for deterministic 6-tier orchestration."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HandoffBrief(BaseModel):
    """Immutable state and routing predicates persisted at `.peas/handoffs/<task_id>.json`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    task_id: str = Field(min_length=1)
    mode: Literal["full", "lite"] = "full"
    input_path: str = Field(min_length=1)
    output_dir: str = Field(min_length=1)
    intent: str = ""
    current_tier: int = Field(default=0, ge=0, le=6)
    completed_tiers: tuple[int, ...] = ()

    # Deterministic routing predicates
    batch_plan: bool = False
    raw_ingest: bool = False
    raw_develop: bool = False
    analyze_reference: bool = False
    mask_segment: bool = True
    depth_estimate: bool = False
    hdr_merge: bool = False
    focus_stack: bool = False
    pano_stitch: bool = False
    geometry: bool = False
    restore: bool = False
    inpaint: bool = False
    upscale: bool = False
    global_grade: bool = True
    local_grade: bool = False
    retouch: bool = False
    film_emulation: bool = False
    bw_master: bool = False
    effects: bool = False
    social_crop: bool = False
    print_master: bool = False
    watermark: bool = False
    run_qc: bool = True
    export_variants: bool = False

    # QC remediation loop state
    qc_retry_count: int = Field(default=0, ge=0)
    max_qc_retries: int = Field(default=2, ge=0, le=5)
    remediation_target: Literal["peas-colorist", "peas-local-grader"] | None = None
