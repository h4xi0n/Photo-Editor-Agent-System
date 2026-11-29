"""Zero-token deterministic 6-tier coordinator and resume state machine."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from peas.core.handoff_io import load_handoff, load_model, save_handoff, save_model
from peas.core.publisher import publish_delivery
from peas.core.remediation import apply_qc_remediation
from peas.models import (
    HandoffBrief,
    MaskDescriptor,
    PhotoEditRecipe,
    PhotoProbeManifest,
    QCAuditReport,
    RenderManifest,
)
from peas.utils.extras import is_raw_path, require_extra
from peas.utils.paths import PeasPaths
from peas.utils.telemetry import emit_telemetry_event


def evaluate_routing_predicates(brief: HandoffBrief) -> list[str]:
    """Deterministically map HandoffBrief boolean predicates to ordered specialist IDs.

    Executes with zero LLM calls across Tiers 0-6.
    """
    specialists: list[str] = []

    if brief.batch_plan:
        specialists.append("peas-batch-planner")

    # Tier 1: Ingest & Reference
    specialists.append("peas-ingest")
    if brief.raw_develop:
        specialists.append("peas-raw-developer")
    if brief.analyze_reference:
        specialists.append("peas-reference-analyzer")

    # Tier 2: Scene & Multi-Frame
    if brief.mask_segment:
        specialists.append("peas-masker")
    if brief.depth_estimate:
        specialists.append("peas-depth-estimator")
    if brief.hdr_merge:
        specialists.append("peas-hdr-merger")
    if brief.focus_stack:
        specialists.append("peas-focus-stacker")
    if brief.pano_stitch:
        specialists.append("peas-pano-stitcher")

    # Tier 3: Edit & Grade
    if brief.geometry:
        specialists.append("peas-geometry")
    if brief.restore:
        specialists.append("peas-restorer")
    if brief.inpaint:
        specialists.append("peas-inpaint")
    if brief.upscale:
        specialists.append("peas-upscaler")
    if brief.global_grade:
        specialists.append("peas-colorist")
    if brief.local_grade:
        specialists.append("peas-local-grader")
    if brief.retouch:
        specialists.append("peas-retoucher")
    if brief.film_emulation:
        specialists.append("peas-film-emulator")
    if brief.bw_master:
        specialists.append("peas-bw-master")
    if brief.effects:
        specialists.append("peas-effects")

    # Tier 4: Export & Render
    if brief.social_crop:
        specialists.append("peas-social-cropper")
    if brief.print_master:
        specialists.append("peas-print-master")
    if brief.watermark:
        specialists.append("peas-watermark")
    specialists.append("peas-render-executor")

    # Tier 5: Photo QC Quartet + Master Reviewer
    if brief.mode == "full" and brief.run_qc:
        specialists.append("peas-qc-auditor")
        specialists.append("peas-color-auditor")
        specialists.append("peas-artifact-auditor")
        specialists.append("peas-privacy-auditor")
        specialists.append("peas-master-reviewer")

    # Tier 6: Documentation & Publishing
    specialists.append("peas-documenter")
    specialists.append("peas-publisher")
    return specialists


TierHook = Callable[[int, HandoffBrief], None]


class PeasCoordinator:
    """Deterministic 6-tier orchestrator with atomic `.peas/` checkpoints and resume."""

    def __init__(self, paths: PeasPaths | None = None) -> None:
        self.paths = paths or PeasPaths(".")

    def run(
        self,
        brief: HandoffBrief,
        recipe: PhotoEditRecipe | None = None,
        on_tier_complete: TierHook | None = None,
    ) -> RenderManifest:
        """Execute Tiers 1-6 from *brief* and return the final RenderManifest."""
        self.paths.ensure_task_dirs(brief.task_id)
        save_handoff(brief, self.paths)
        active_recipe = recipe or PhotoEditRecipe()
        save_model(active_recipe, self.paths.recipe_file(brief.task_id))
        emit_telemetry_event(
            self.paths.telemetry_file(brief.task_id),
            "peas_run_started",
            brief.task_id,
            mode=brief.mode,
            specialists=evaluate_routing_predicates(brief),
        )
        return self._execute_from_state(brief, active_recipe, on_tier_complete)

    def resume(
        self,
        task_id: str,
        on_tier_complete: TierHook | None = None,
    ) -> RenderManifest:
        """Resume an interrupted run from `.peas/handoffs/<task_id>.json`."""
        brief = load_handoff(task_id, self.paths)
        recipe_path = self.paths.recipe_file(task_id)
        recipe = (
            load_model(PhotoEditRecipe, recipe_path)
            if recipe_path.exists()
            else PhotoEditRecipe()
        )
        return self._execute_from_state(brief, recipe, on_tier_complete)

    def _mark_tier_done(
        self,
        brief: HandoffBrief,
        tier: int,
        on_tier_complete: TierHook | None,
    ) -> HandoffBrief:
        completed = tuple(sorted(set(brief.completed_tiers) | {tier}))
        updated = brief.model_copy(
            update={"current_tier": min(6, tier + 1), "completed_tiers": completed}
        )
        save_handoff(updated, self.paths)
        emit_telemetry_event(
            self.paths.telemetry_file(brief.task_id),
            "peas_tier_completed",
            brief.task_id,
            tier=tier,
        )
        if on_tier_complete is not None:
            on_tier_complete(tier, updated)
        return updated

    def _execute_from_state(
        self,
        brief: HandoffBrief,
        recipe: PhotoEditRecipe,
        on_tier_complete: TierHook | None,
    ) -> RenderManifest:
        from peas.engine.ingest import probe_photo
        from peas.engine.masker import generate_masks
        from peas.engine.renderer import render_recipe
        from peas.qc.orchestrator import evaluate_photo_qc

        input_path = Path(brief.input_path)
        output_dir = Path(brief.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Pre-Tier 3 optional extra guard for camera RAW files.
        if brief.raw_ingest or is_raw_path(input_path):
            require_extra("raw")

        # Tier 1: Ingest & Probe
        probe_path = self.paths.probe_file(brief.task_id)
        if 1 not in brief.completed_tiers or not probe_path.exists():
            probe: PhotoProbeManifest = probe_photo(input_path)
            save_model(probe, probe_path)
            brief = self._mark_tier_done(brief, 1, on_tier_complete)
        else:
            probe = load_model(PhotoProbeManifest, probe_path)

        # Tier 2: Proxy Masking (<= 1024px)
        masks: dict[str, MaskDescriptor] = {}
        if 2 not in brief.completed_tiers:
            if brief.mask_segment:
                masks = generate_masks(
                    input_path=input_path,
                    masks_dir=self.paths.masks_dir(brief.task_id),
                )
            brief = self._mark_tier_done(brief, 2, on_tier_complete)
        else:
            for mask_json in sorted(self.paths.masks_dir(brief.task_id).glob("*.json")):
                desc = load_model(MaskDescriptor, mask_json)
                masks[desc.mask_id] = desc

        # Tier 3: Recipe Planning / Adjustment (deterministic checkpoint)
        if 3 not in brief.completed_tiers:
            save_model(recipe, self.paths.recipe_file(brief.task_id))
            brief = self._mark_tier_done(brief, 3, on_tier_complete)

        # Tier 4 & Tier 5: Tiled Render + Photo QC Quartet + Remediation Loop
        exported_files = []
        qc_report_path: Path | None = None
        while True:
            if 4 not in brief.completed_tiers:
                exported_files = render_recipe(
                    input_path=input_path,
                    output_dir=output_dir,
                    recipe=recipe,
                    masks=masks,
                    stem=f"{input_path.stem}_{brief.task_id}",
                )
                brief = self._mark_tier_done(brief, 4, on_tier_complete)
            else:
                exported_files = render_recipe(
                    input_path=input_path,
                    output_dir=output_dir,
                    recipe=recipe,
                    masks=masks,
                    stem=f"{input_path.stem}_{brief.task_id}",
                )

            if brief.mode == "full" and brief.run_qc:
                primary_output = exported_files[0][0]
                primary_target = recipe.exports[0]
                qc_report: QCAuditReport = evaluate_photo_qc(
                    rendered_path=primary_output,
                    probe=probe,
                    strip_gps=primary_target.strip_gps,
                )
                qc_report_path = self.paths.qc_file(brief.task_id)
                save_model(qc_report, qc_report_path)
                emit_telemetry_event(
                    self.paths.telemetry_file(brief.task_id),
                    "peas_qc_evaluated",
                    brief.task_id,
                    status=qc_report.status,
                    retry_count=brief.qc_retry_count,
                )
                if qc_report.status == "FAIL":
                    brief, recipe = apply_qc_remediation(brief, qc_report, recipe)
                    save_model(recipe, self.paths.recipe_file(brief.task_id))
                    # Re-render Tier 4 with remediated recipe
                    completed_without_4 = tuple(t for t in brief.completed_tiers if t != 4)
                    brief = brief.model_copy(
                        update={"current_tier": 4, "completed_tiers": completed_without_4}
                    )
                    save_handoff(brief, self.paths)
                    continue
                if 5 not in brief.completed_tiers:
                    brief = self._mark_tier_done(brief, 5, on_tier_complete)
            else:
                if 5 not in brief.completed_tiers:
                    brief = self._mark_tier_done(brief, 5, on_tier_complete)
            break

        # Tier 6: Documenter & Publisher
        manifest = publish_delivery(
            task_id=brief.task_id,
            exported_files=exported_files,
            paths=self.paths,
            qc_report_path=qc_report_path,
        )
        if 6 not in brief.completed_tiers:
            self._mark_tier_done(brief, 6, on_tier_complete)
        return manifest
