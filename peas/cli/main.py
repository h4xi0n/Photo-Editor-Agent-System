"""Full 6-tier PEAS CLI (`peas`). Heavy engine modules are lazy-imported."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import click

from peas.models import PeasError


@click.group(help="PEAS — Photo Editor Agent System (6-tier deterministic photo pipeline).")
def cli() -> None:
    pass


@cli.command("run", help="Run the full 6-tier PEAS pipeline on an input photo.")
@click.argument("input_path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--output-dir", "-o", type=click.Path(file_okay=False, path_type=Path), default=Path("output"))
@click.option("--task-id", type=str, default=None, help="Explicit task ID (auto-generated if omitted).")
@click.option("--intent", type=str, default="", help="Editorial intent description.")
@click.option("--exposure", type=float, default=0.0, help="Global exposure offset in EV.")
@click.option("--contrast", type=float, default=0.0, help="Global contrast [-1.0, 1.0].")
@click.option("--format", "fmt", type=click.Choice(["JPEG", "PNG", "TIFF", "WEBP"]), default="JPEG")
@click.option("--bit-depth", type=click.Choice(["8", "16"]), default="8")
@click.option("--keep-gps", is_flag=True, default=False, help="Retain GPS EXIF instead of stripping.")
@click.option("--no-qc", is_flag=True, default=False, help="Skip Tier 5 Photo QC Quartet.")
def run_cmd(
    input_path: Path,
    output_dir: Path,
    task_id: str | None,
    intent: str,
    exposure: float,
    contrast: float,
    fmt: str,
    bit_depth: str,
    keep_gps: bool,
    no_qc: bool,
) -> None:
    from peas.core.coordinator import PeasCoordinator
    from peas.models import ExportTarget, GlobalGradeSpec, HandoffBrief, PhotoEditRecipe
    from peas.utils.extras import is_raw_path
    from peas.utils.paths import PeasPaths

    tid = task_id or f"peas-{uuid.uuid4().hex[:8]}"
    brief = HandoffBrief(
        task_id=tid,
        mode="full",
        input_path=str(input_path),
        output_dir=str(output_dir),
        intent=intent,
        raw_ingest=is_raw_path(input_path),
        run_qc=not no_qc,
    )
    recipe = PhotoEditRecipe(
        global_grade=GlobalGradeSpec(exposure_ev=exposure, contrast=contrast),
        exports=(
            ExportTarget(
                format=fmt,  # type: ignore[arg-type]
                bit_depth=int(bit_depth),  # type: ignore[arg-type]
                strip_gps=not keep_gps,
            ),
        ),
    )
    try:
        manifest = PeasCoordinator(PeasPaths(".")).run(brief, recipe=recipe)
    except PeasError as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(json.dumps(manifest.model_dump(mode="json"), indent=2))


@cli.command("resume", help="Resume an interrupted PEAS task from `.peas/handoffs/<task_id>.json`.")
@click.argument("task_id", type=str)
def resume_cmd(task_id: str) -> None:
    from peas.core.coordinator import PeasCoordinator
    from peas.utils.paths import PeasPaths

    try:
        manifest = PeasCoordinator(PeasPaths(".")).resume(task_id)
    except PeasError as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(json.dumps(manifest.model_dump(mode="json"), indent=2))


@cli.command("probe", help="Run Tier 1 ingest probe and print PhotoProbeManifest JSON.")
@click.argument("input_path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
def probe_cmd(input_path: Path) -> None:
    from peas.engine.ingest import probe_photo

    try:
        manifest = probe_photo(input_path)
    except PeasError as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(json.dumps(manifest.model_dump(mode="json"), indent=2))


@cli.command("qc", help="Run Tier 5 Photo Quality Quartet on a rendered image.")
@click.argument("rendered_path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--keep-gps", is_flag=True, default=False)
def qc_cmd(rendered_path: Path, keep_gps: bool) -> None:
    from peas.qc.orchestrator import evaluate_photo_qc

    try:
        report = evaluate_photo_qc(rendered_path, strip_gps=not keep_gps)
    except PeasError as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(json.dumps(report.model_dump(mode="json"), indent=2))
    if report.status == "FAIL":
        raise SystemExit(1)


@cli.command("models", help="Inspect installed optional extras and local ONNX models.")
def models_cmd() -> None:
    from peas.utils.extras import detect_extras

    click.echo(json.dumps({"extras": detect_extras()}, indent=2))
