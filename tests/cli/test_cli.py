"""Test #17: CLI <=1.0s cold start, lazy imports, and end-to-end peas / peas-lite runs."""

from __future__ import annotations

import statistics
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from click.testing import CliRunner
from PIL import Image

from peas.cli.lite import cli as lite_cli
from peas.cli.main import cli as main_cli


def test_cli_help_cold_start_and_lazy_imports() -> None:
    for module in ("peas.cli.main", "peas.cli.lite"):
        timings: list[float] = []
        for _ in range(3):
            t0 = time.perf_counter()
            proc = subprocess.run(
                [sys.executable, "-m", module, "--help"],
                capture_output=True,
                text=True,
                check=False,
            )
            elapsed = time.perf_counter() - t0
            assert proc.returncode == 0, proc.stderr
            timings.append(elapsed)
        assert statistics.median(timings) <= 1.0, f"{module} --help median {timings} > 1.0s"

        # Verify heavy native modules are NOT imported at CLI module top level
        check_script = (
            f"import {module}, sys; "
            "bad = [m for m in ('numpy','cv2','rawpy','PyOpenColorIO','onnxruntime','pyvips') if m in sys.modules]; "
            "assert not bad, f'Eagerly imported: {bad}'"
        )
        imp_proc = subprocess.run(
            [sys.executable, "-c", check_script],
            capture_output=True,
            text=True,
            check=False,
        )
        assert imp_proc.returncode == 0, imp_proc.stderr


def test_cli_run_and_lite_edit_end_to_end(tmp_path: Path, monkeypatch: object) -> None:
    src = tmp_path / "photo.png"
    arr = np.full((64, 64, 3), 120, dtype=np.uint8)
    Image.fromarray(arr, mode="RGB").save(src, format="PNG")

    monkeypatch.chdir(tmp_path)  # type: ignore[attr-defined]
    runner = CliRunner()

    res_full = runner.invoke(
        main_cli,
        ["run", str(src), "--output-dir", str(tmp_path / "out_full"), "--task-id", "cli1"],
    )
    assert res_full.exit_code == 0, res_full.output

    res_lite = runner.invoke(
        lite_cli,
        ["edit", str(src), "--output-dir", str(tmp_path / "out_lite"), "--exposure", "0.2"],
    )
    assert res_lite.exit_code == 0, res_lite.output
