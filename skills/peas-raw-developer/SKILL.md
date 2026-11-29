---
name: peas-raw-developer
description: Tier 1 camera RAW developer configuring demosaic, highlight recovery, and linear camera-to-working-space transforms.
disable-model-invocation: true
---

# Tier 1 RAW Developer

## Responsibilities

- Configure `rawpy` 16-bit linear demosaic (`gamma=(1, 1)`, `no_auto_bright=True`), camera white balance, and highlight recovery.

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

- **Inputs**: RAW file path + `PhotoProbeManifest`
- **Outputs**: Linear `float32` developed buffer + RAW decode parameters

## Output Format

```text
TASK_ID: <task_id>
SPECIALIST: peas-raw-developer
STATUS: completed | blocked
ARTIFACTS: <comma-separated paths>
DONE
```
