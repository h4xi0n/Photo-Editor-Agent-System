"""Fast single-command PEAS Lite CLI (`peas-lite`). Heavy engine modules are lazy-imported."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import click

from peas.models import PeasError


@click.group(help="PEAS Lite — Fast single-command photo editing CLI.")
def cli() -> None:
    pass


@cli.command("edit", help="Edit a photo in one command (skips Tier 5 QC unless --qc is passed).")
@click.argument("input_path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--output-dir", "-o", type=click.Path(file_okay=False, path_type=Path), default=Path("output"))
@click.option("--exposure", type=float, default=0.0, help="Global exposure offset in EV.")
@click.option("--contrast", type=float, default=0.0, help="Global contrast [-1.0, 1.0].")
@click.option("--format", "fmt", type=click.Choice(["JPEG", "PNG", "TIFF", "WEBP"]), default="JPEG")
@click.option("--bit-depth", type=click.Choice(["8", "16"]), default="8")
@click.option("--qc", is_flag=True, default=False, help="Opt in to Tier 5 Photo QC Quartet.")
@click.option("--keep-gps", is_flag=True, default=False, help="Retain GPS EXIF instead of stripping.")
def edit_cmd(
    input_path: Path,
    output_dir: Path,
    exposure: float,
    contrast: float,
    fmt: str,
    bit_depth: str,
    qc: bool,
    keep_gps: bool,
) -> None:
    from peas.core.coordinator import PeasCoordinator
    from peas.models import ExportTarget, GlobalGradeSpec, HandoffBrief, PhotoEditRecipe
    from peas.utils.extras import is_raw_path
    from peas.utils.paths import PeasPaths

    tid = f"lite-{uuid.uuid4().hex[:8]}"
    brief = HandoffBrief(
        task_id=tid,
        mode="lite",
        input_path=str(input_path),
        output_dir=str(output_dir),
        raw_ingest=is_raw_path(input_path),
        mask_segment=False,
        run_qc=qc,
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
