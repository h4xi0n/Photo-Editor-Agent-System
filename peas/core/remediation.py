"""Deterministic QC remediation loop with bounded retry budget."""

from __future__ import annotations

from peas.models import (
    HandoffBrief,
    LocalMaskLayer,
    PeasQCFailedError,
    PhotoEditRecipe,
    QCAuditReport,
)


def apply_qc_remediation(
    brief: HandoffBrief,
    qc_report: QCAuditReport,
    recipe: PhotoEditRecipe,
) -> tuple[HandoffBrief, PhotoEditRecipe]:
    """Advance remediation state or raise PeasQCFailedError if retry budget is exhausted."""
    if qc_report.status == "PASS":
        updated_brief = brief.model_copy(update={"remediation_target": None})
        return updated_brief, recipe

    failed_checks = [name for name, res in qc_report.checks.items() if not res.passed]
    if brief.qc_retry_count >= brief.max_qc_retries:
        raise PeasQCFailedError(failed_checks=failed_checks, retry_count=brief.qc_retry_count)

    target = qc_report.remediation_target or "peas-colorist"
    next_retry = brief.qc_retry_count + 1

    if target == "peas-colorist":
        new_global = recipe.global_grade.model_copy(
            update={
                "exposure_ev": max(-5.0, recipe.global_grade.exposure_ev - 0.35),
                "highlights": max(-1.0, recipe.global_grade.highlights - 0.25),
            }
        )
        new_recipe = recipe.model_copy(update={"global_grade": new_global})
    else:
        new_effects = recipe.effects.model_copy(
            update={"clarity": max(-1.0, min(0.25, recipe.effects.clarity * 0.5))}
        )
        new_layers = tuple(
            LocalMaskLayer(
                mask_id=layer.mask_id,
                opacity=layer.opacity,
                blend_mode=layer.blend_mode,
                exposure_ev=layer.exposure_ev,
                dehaze=layer.dehaze,
                saturation=layer.saturation * 0.75,
                skin_protect=True,
            )
            for layer in recipe.local_layers
        )
        new_recipe = recipe.model_copy(
            update={"effects": new_effects, "local_layers": new_layers}
        )

    updated_brief = brief.model_copy(
        update={
            "qc_retry_count": next_retry,
            "remediation_target": target,
        }
    )
    return updated_brief, new_recipe
