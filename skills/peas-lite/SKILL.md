---
name: peas-lite
description: Run PEAS Lite fast single-pass photo editing (Tiers 1, 3, 4, 6) skipping multi-agent QC remediation for rapid iteration.
---

# PEAS Lite — Fast Single-Pass Photo Editing

Use `peas-lite edit <input_path>` or `HandoffBrief(mode="lite")` for fast single-pass edits:
- Executes Tier 1 (`peas-ingest`), optional Tier 2 (`peas-masker`), Tier 3 (`peas-colorist` / active edit predicates), Tier 4 (`peas-render-executor`), and Tier 6 (`peas-documenter`, `peas-publisher`).
- Preserves the tiled `float32` linear invariant and GPS stripping while skipping Tier 5 QC remediation loops.
