# PEAS Agent Rules

- **Non-destructive float32 linear pipeline**: Never quantize intermediate edits to 8-bit; preserve scene-referred `> 1.0` linear values for HDR/EXR.
- **Tiled execution**: Evaluate spatial and color operations in horizontal strips (`tile_height` 256..1024px, `overlap_px >= 2 * max_kernel_radius`).
- **Proxy masking**: Segment and feather masks at `max_edge <= 1024px` before tiling; fall back deterministically to `color_range` if `[ai-mask]` or local `.onnx` weights are absent.
- **Universal format support & lazy extras**: Guard optional decoders (`raw`, `modern`, `hdr`, `color`, `ai-mask`, `vips`, `design`, `metadata`) with `peas.utils.extras` and raise `PeasMissingExtraError` with install hints when absent.
- **Zero-PII telemetry & default GPS strip**: Strip GPS EXIF (`IFD 34853`) by default (`strip_gps=True`) and never log GPS, raw EXIF, or user paths in telemetry.
- **Deterministic routing**: `peas-coordinator` routes Tiers 0–6 across all 34 specialists via `evaluate_routing_predicates(brief)` with 0 LLM routing tokens.
- **CLI & Verification**: Use `peas` / `peas-lite` entry points, and verify changes with `pytest` and `ruff check .`.
