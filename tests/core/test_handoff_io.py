"""Test #3: Atomic writes, simulated mid-write crash safety, and corrupt state handling."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from peas.core.handoff_io import load_handoff, save_handoff
from peas.models import HandoffBrief, PeasStateCorruptError
from peas.utils.atomic import atomic_write_json
from peas.utils.paths import PeasPaths


def test_atomic_write_preserves_prior_on_crash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    paths = PeasPaths(tmp_path)
    original = HandoffBrief(task_id="crash1", input_path="a.png", output_dir="out", current_tier=1)
    save_handoff(original, paths)

    def boom(src: Path, dst: Path) -> None:
        raise OSError("Simulated power loss before os.replace")

    monkeypatch.setattr(os, "replace", boom)
    updated = original.model_copy(update={"current_tier": 4})
    with pytest.raises(OSError, match="Simulated power loss"):
        atomic_write_json(paths.handoff_file("crash1"), updated.model_dump(mode="json"))

    monkeypatch.undo()
    reloaded = load_handoff("crash1", paths)
    assert reloaded == original
    # Temp files cleaned up on failure
    assert list(paths.handoffs_dir.glob("*.tmp")) == []


def test_corrupt_handoff_raises_state_corrupt_error(tmp_path: Path) -> None:
    paths = PeasPaths(tmp_path)
    paths.ensure_task_dirs("bad1")
    paths.handoff_file("bad1").write_text("{truncated json", encoding="utf-8")
    with pytest.raises(PeasStateCorruptError):
        load_handoff("bad1", paths)

    paths.handoff_file("bad1").write_text('{"task_id": "bad1", "extra_bad": 1}', encoding="utf-8")
    with pytest.raises(PeasStateCorruptError):
        load_handoff("bad1", paths)
