---
name: peas-publisher
description: Tier 6 publisher atomically persisting render_manifest.json and emitting peas_render_exported telemetry.
disable-model-invocation: true
---

# Tier 6 Publisher

## Responsibilities

- Atomically persist `render_manifest.json` via `save_model()` and emit `peas_render_exported` telemetry.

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

- **Inputs**: Exported file list + `PeasPaths`
- **Outputs**: `.peas/context/<task_id>/render_manifest.json`

## Output Format

```text
TASK_ID: <task_id>
SPECIALIST: peas-publisher
STATUS: completed | blocked
ARTIFACTS: <comma-separated paths>
DONE
```
