"""Test #7: End-to-end crash recovery via `peas resume` skipping completed_tiers."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from peas.core.coordinator import PeasCoordinator
from peas.models import HandoffBrief, PhotoEditRecipe
from peas.utils.paths import PeasPaths


class _InterruptAtTier3(RuntimeError):
    pass


def test_resume_skips_completed_tiers(tmp_path: Path) -> None:
    img_path = tmp_path / "sample.png"
    arr = np.full((64, 64, 3), 120, dtype=np.uint8)
    Image.fromarray(arr, mode="RGB").save(img_path, format="PNG")

    paths = PeasPaths(tmp_path)
    coord = PeasCoordinator(paths)
    brief = HandoffBrief(
        task_id="res-1",
        mode="full",
        input_path=str(img_path),
        output_dir=str(tmp_path / "out"),
    )

    seen_before_crash: list[int] = []

    def stop_at_3(tier: int, _: HandoffBrief) -> None:
        seen_before_crash.append(tier)
        if tier == 3:
            raise _InterruptAtTier3("Simulated crash after Tier 3")

    with pytest.raises(_InterruptAtTier3):
        coord.run(brief, recipe=PhotoEditRecipe(), on_tier_complete=stop_at_3)

    assert seen_before_crash == [1, 2, 3]

    seen_on_resume: list[int] = []
    manifest = coord.resume(
        "res-1",
        on_tier_complete=lambda tier, _: seen_on_resume.append(tier),
    )
    assert seen_on_resume == [4, 5, 6]
    assert len(manifest.outputs) == 1
    assert Path(manifest.outputs[0].path).exists()
