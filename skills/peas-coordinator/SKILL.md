---
name: peas-coordinator
description: Tier 0 deterministic orchestrator evaluating HandoffBrief routing predicates and managing atomic .peas/ checkpoints.
disable-model-invocation: true
---

# Tier 0 Coordinator

## Responsibilities

- Evaluate HandoffBrief boolean predicates via `evaluate_routing_predicates()`, manage `.peas/` atomic checkpoints, and route Tiers 1–6 without LLM overhead.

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

- **Inputs**: `.peas/handoffs/<task_id>.json`
- **Outputs**: Updated `.peas/handoffs/<task_id>.json` and `.peas/telemetry/<task_id>.jsonl`

## Output Format

```text
TASK_ID: <task_id>
SPECIALIST: peas-coordinator
STATUS: completed | blocked
ARTIFACTS: <comma-separated paths>
DONE
```
