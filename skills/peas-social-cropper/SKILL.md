---
name: peas-social-cropper
description: Tier 4 social cropper generating aspect-ratio variants (1:1, 4:5, 9:16, 16:9) with subject-aware framing.
disable-model-invocation: true
---

# Tier 4 Social Cropper

## Responsibilities

- Compute subject-centered `CropBox` variants in `GeometrySpec` and append social `ExportTarget` entries.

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

- **Inputs**: `PhotoEditRecipe` + subject `MaskDescriptor`
- **Outputs**: Aspect-ratio `CropBox` map + `ExportTarget` list

## Output Format

```text
TASK_ID: <task_id>
SPECIALIST: peas-social-cropper
STATUS: completed | blocked
ARTIFACTS: <comma-separated paths>
DONE
```
