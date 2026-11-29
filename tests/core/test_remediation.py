"""Test #15: Bounded QC remediation loop (max_qc_retries=2)."""

from __future__ import annotations

import pytest

from peas.core.remediation import apply_qc_remediation
from peas.models import (
    HandoffBrief,
    LocalMaskLayer,
    PeasQCFailedError,
    PhotoEditRecipe,
    QCAuditReport,
    QCCheckResult,
)


def test_remediation_caps_at_max_qc_retries() -> None:
    brief = HandoffBrief(task_id="rem1", input_path="a.png", output_dir="out", max_qc_retries=2)
    recipe = PhotoEditRecipe(
        local_layers=(LocalMaskLayer(mask_id="skin", saturation=0.6, skin_protect=False),)
    )
    fail_clip = QCAuditReport(
        status="FAIL",
        checks={"clipping": QCCheckResult(name="clipping", passed=False, metric_value=12.0, threshold=5.0)},
        remediation_target="peas-colorist",
    )

    brief, recipe = apply_qc_remediation(brief, fail_clip, recipe)
    assert brief.qc_retry_count == 1
    assert recipe.global_grade.exposure_ev < 0.0

    brief, recipe = apply_qc_remediation(brief, fail_clip, recipe)
    assert brief.qc_retry_count == 2

    with pytest.raises(PeasQCFailedError) as exc_info:
        apply_qc_remediation(brief, fail_clip, recipe)
    assert exc_info.value.retry_count == 2
    assert exc_info.value.failed_checks == ["clipping"]
