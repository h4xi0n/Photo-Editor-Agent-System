---
name: photo-editor-agent-system
description: Overview and entrypoint for the Photo Editor Agent System (PEAS) — universal-format 6-tier photo editing orchestration and tiled float32 linear engine.
---

# Photo Editor Agent System (PEAS)

PEAS is a deterministic 6-tier photo editing orchestration and tiled `float32` linear rendering system supporting 40+ input formats (26 camera RAW, HEIF/AVIF/JXL, EXR/HDR, TIFF, PNG, JPEG, WEBP, JP2, BMP, TGA, GIF, PNM, PSD, SVG).

- Full pipeline: `/peas` or `peas run <input_path>`
- Fast pipeline: `/peas-lite` or `peas-lite edit <input_path>`
- Probe only: `peas probe <input_path>`
- QC audit: `peas qc <image_path>`
