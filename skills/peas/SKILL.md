---
name: peas
description: Run the full 6-tier PEAS (Photo Editor Agent System) workflow with deterministic routing, tiled float32 linear grading, and Photo Quality Quartet verification.
---

# PEAS — Full 6-Tier Photo Editing System

Use `peas run <input_path>` or `PeasCoordinator` to execute Tiers 0–6:
1. Tier 0 (`peas-coordinator`, `peas-director`, `peas-culler`, `peas-batch-planner`): Creative direction, culling, and deterministic predicate routing.
2. Tier 1 (`peas-ingest`, `peas-raw-developer`, `peas-reference-analyzer`): Probe RAW/HDR/raster/design metadata, ICC, and 256-bin linear histogram.
3. Tier 2 (`peas-masker`, `peas-depth-estimator`, `peas-hdr-merger`, `peas-focus-stacker`, `peas-pano-stitcher`): Generate proxy (`<=1024px`) feathered masks and multi-frame scene composites.
4. Tier 3 (`peas-geometry`, `peas-restorer`, `peas-inpaint`, `peas-upscaler`, `peas-colorist`, `peas-local-grader`, `peas-retoucher`, `peas-film-emulator`, `peas-bw-master`, `peas-effects`): Build non-destructive `PhotoEditRecipe`.
5. Tier 4 (`peas-social-cropper`, `peas-print-master`, `peas-watermark`, `peas-render-executor`): Execute tiled `float32` linear render and export 8/16/32-bit artifacts.
6. Tier 5 (`peas-qc-auditor`, `peas-color-auditor`, `peas-artifact-auditor`, `peas-privacy-auditor`, `peas-master-reviewer`): Run Photo Quality Quartet + up to `max_qc_retries=2` remediation.
7. Tier 6 (`peas-documenter`, `peas-publisher`, `peas-recipe`): Emit `RenderManifest` with SHA-256 checksums.
