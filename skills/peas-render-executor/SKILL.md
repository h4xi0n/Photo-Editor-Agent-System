---
name: peas-render-executor
description: Tier 4 render executor running tiled float32 linear pipelines with overlap padding and multi-format export.
disable-model-invocation: true
---

# Tier 4 Render Executor

## Responsibilities

- Execute `render_recipe()` in horizontal `float32` tiles with `>= 2 * MAX_KERNEL_RADIUS` overlap and export all `ExportTarget` artifacts with sanitized EXIF/ICC.

## Rules

- Preserve the **tiled `float32` linear invariant**: all pixel math operates in linear light `[0.0, 1.0+]` without premature 8-bit quantization.
- Enforce **zero-PII**: never log or persist raw GPS coordinates (`IFD 34853`) or user PII; respect `strip_gps=True`.
- Keep all state transitions deterministic and atomic via `.peas/` Pydantic v2 contracts (`extra="forbid"`).
- End every specialist execution report with `DONE` on its own line.

## Startup Sequence

1. Read `.peas/handoffs/<task_id>.json` (`HandoffBrief`) and `.peas/context/<task_id>/probe.json` if present.
2. Verify required optional extras via `peas.utils.extras` before invoking optional decoders.
3. Execute only this specialist's scoped responsibility.

## Inputs / Outputs

- **Inputs**: Source image + `PhotoEditRecipe` + proxy masks
- **Outputs**: Exported image files (TIFF/PNG/JPEG/WEBP/JP2/AVIF/HEIF/JXL/EXR)

## Output Format

```text
TASK_ID: <task_id>
SPECIALIST: peas-render-executor
STATUS: completed | blocked
ARTIFACTS: <comma-separated paths>
DONE
```
