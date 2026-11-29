---
description: Run the full 6-tier PEAS photo editing pipeline with Photo Quality Quartet verification.
---

Use `skills/peas/SKILL.md` and `peas run <input_path>` (or `PeasCoordinator`) to execute Tiers 0–6 with deterministic routing, tiled `float32` linear grading, and bounded QC remediation (`max_qc_retries=2`).
