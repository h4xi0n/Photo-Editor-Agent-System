"""Cross-platform `.peas/` path helpers."""

from __future__ import annotations

from pathlib import Path


class PeasPaths:
    """Resolves canonical `.peas/` state, context, and render artifact paths."""

    def __init__(self, root: Path | str = ".") -> None:
        self.root = Path(root).resolve()

    @property
    def peas_dir(self) -> Path:
        return self.root / ".peas"

    @property
    def handoffs_dir(self) -> Path:
        return self.peas_dir / "handoffs"

    def handoff_file(self, task_id: str) -> Path:
        return self.handoffs_dir / f"{task_id}.json"

    def context_dir(self, task_id: str) -> Path:
        return self.peas_dir / "context" / task_id

    def probe_file(self, task_id: str) -> Path:
        return self.context_dir(task_id) / "probe.json"

    def recipe_file(self, task_id: str) -> Path:
        return self.context_dir(task_id) / "recipe.json"

    def qc_file(self, task_id: str) -> Path:
        return self.context_dir(task_id) / "qc.json"

    def render_manifest_file(self, task_id: str) -> Path:
        return self.context_dir(task_id) / "render_manifest.json"

    def telemetry_file(self, task_id: str) -> Path:
        return self.context_dir(task_id) / "telemetry.jsonl"

    def renders_dir(self, task_id: str) -> Path:
        return self.peas_dir / "renders" / task_id

    def masks_dir(self, task_id: str) -> Path:
        return self.renders_dir(task_id) / "masks"

    def ensure_task_dirs(self, task_id: str) -> None:
        self.handoffs_dir.mkdir(parents=True, exist_ok=True)
        self.context_dir(task_id).mkdir(parents=True, exist_ok=True)
        self.masks_dir(task_id).mkdir(parents=True, exist_ok=True)
