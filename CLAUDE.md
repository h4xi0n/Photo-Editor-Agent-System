# CLAUDE.md — PEAS (Photo Editor Agent System)

## Overview

PEAS is a deterministic 6-tier photo editing orchestration system and tiled `float32` linear rendering engine supporting 40+ input formats (26 camera RAW, HEIF/AVIF/JXL, EXR/HDR, TIFF, PNG, JPEG, WEBP, JP2, BMP, TGA, GIF, PNM, PSD, SVG).

## Core Invariants

1. **Non-destructive `float32` linear pipeline**: All pixel math runs in linear light `[0.0, 1.0+]` without premature 8-bit quantization.
2. **Tiled execution**: Horizontal strips (`tile_height` 256–1024px, `overlap_px >= 2 * MAX_KERNEL_RADIUS`) keep memory bounded.
3. **Proxy masking**: Masks are segmented and feathered at `max_edge <= 1024px` with deterministic `color_range` fallback.
4. **Zero-PII & default GPS stripping**: `strip_gps=True` omits GPS IFD `34853` by default; telemetry never logs raw EXIF or user paths.
5. **Deterministic 6-tier routing**: `evaluate_routing_predicates(brief)` routes Tiers 0–6 with 0 LLM routing tokens.

## CLI Commands

- `peas run <input_path>` — Full 6-tier pipeline with Photo Quality Quartet + bounded remediation (`max_qc_retries=2`)
- `peas-lite edit <input_path>` — Fast single-pass edit (Tiers 1, 3, 4, 6)
- `peas probe <input_path>` — Emit `PhotoProbeManifest` JSON
- `peas qc <image_path>` — Run Photo Quality Quartet audit
- `peas models` — Detect available optional extras (`raw`, `modern`, `hdr`, `color`, `ai-mask`, `vips`, `design`, `metadata`)

## Development & Verification

- Install dev environment: `pip install -e ".[dev]"`
- Run test suite: `pytest`
- Run linter: `ruff check .`
