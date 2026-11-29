---
name: peas-focus-stacker
description: Tier 2 focus stacker aligning focus-bracketed frames and blending sharpest regions in linear light.
disable-model-invocation: true
---

# Tier 2 Focus Stacker

## Responsibilities

- Align focus-bracketed frames and composite high-frequency sharp regions without haloing.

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

- **Inputs**: Focus bracket file paths
- **Outputs**: Focus-stacked `float32` linear buffer

## Output Format

```text
TASK_ID: <task_id>
SPECIALIST: peas-focus-stacker
STATUS: completed | blocked
ARTIFACTS: <comma-separated paths>
DONE
```
