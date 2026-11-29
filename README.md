# PEAS — Photo Editor Agent System

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Code style: Ruff](https://img.shields.io/badge/ruff-checked-000000.svg)](https://docs.astral.sh/ruff/)
[![Tests: Pytest](https://img.shields.io/badge/pytest-verified-brightgreen.svg)](https://docs.pytest.org/)

**PEAS (Photo Editor Agent System)** is a deterministic, zero-token-routing 6-tier photo editing orchestration system and tiled `float32` linear rendering engine. Designed for both human-in-the-loop creative workflows and autonomous agent pipelines, PEAS supports **40+ input formats** (26 camera RAW formats, HEIF/AVIF/JXL, EXR/HDR, TIFF, PNG, JPEG, WEBP, JP2, BMP, TGA, GIF, PNM, PSD, SVG) and **37 standardized skills** (3 entrypoints + 34 specialists).

---

## Core Invariants

1. **Non-Destructive `float32` Linear Pipeline**: All pixel operations execute in linear light `[0.0, 1.0+]` without intermediate 8-bit quantization; scene-referred HDR/EXR highlights (`> 1.0`) are preserved end-to-end.
2. **Tiled Execution**: Spatial restoration, global/local grading, and effects run in horizontal strips (`tile_height` 256–1024 px, `overlap_px >= 2 * MAX_KERNEL_RADIUS`) to keep memory bounded on high-megapixel files.
3. **Proxy Feathered Masking**: Semantic and color-range masks are segmented and feathered at `max_edge <= 1024px` before tiled upscaling, with deterministic `color_range` fallback when `[ai-mask]` (`onnxruntime`) or local `.onnx` weights are absent.
4. **Zero-PII Telemetry & Default GPS Stripping**: `strip_gps=True` omits GPS EXIF (`IFD 34853`) by default across exports; `.peas/telemetry/<task_id>.jsonl` never records raw EXIF, GPS coordinates, or user file paths.
5. **Deterministic 6-Tier Routing**: `evaluate_routing_predicates(brief)` maps frozen Pydantic v2 `HandoffBrief` booleans to an ordered specialist chain with **0 LLM routing tokens** and atomic `.peas/` checkpoints for resume support.

---

## 6-Tier Architecture & QC Remediation Loop

```mermaid
flowchart TD
    T0["Tier 0: Coordinator, Director, Culler, Batch Planner"] --> T1["Tier 1: Ingest, RAW Developer, Reference Analyzer"]
    T1 --> T2["Tier 2: Masker, Depth, HDR Merge, Focus Stack, Pano Stitch"]
    T2 --> T3["Tier 3: Geometry, Restorer, Inpaint, Upscaler, Colorist, Local Grader, Retoucher, Film, B&W, Effects"]
    T3 --> T4["Tier 4: Social Cropper, Print Master, Watermark, Render Executor"]
    T4 --> MODE{"Mode == full & run_qc?"}
    MODE -- "No (peas-lite)" --> T6["Tier 6: Documenter & Publisher -> RenderManifest (SHA-256)"]
    MODE -- "Yes (peas)" --> T5["Tier 5: Photo Quality Quartet + Master Reviewer"]
    T5 -- "PASS" --> T6
    T5 -- "REMEDIATE (retry <= max_qc_retries)" --> T3
    T5 -- "FAIL (retries exhausted)" --> T6
```

---

## Agent & Skill Taxonomy (37 Skills)

### Entrypoints (3)

| Skill ID | Command / Trigger | Purpose |
| --- | --- | --- |
| `peas` | `/peas` / `peas run` | Full 6-tier pipeline with Photo Quality Quartet & bounded remediation |
| `peas-lite` | `/peas-lite` / `peas-lite edit` | Fast single-pass pipeline (Tiers 1, 3, 4, 6) |
| `photo-editor-agent-system` | Plugin overview | System architecture & CLI reference |

### Specialists (34)

| Tier | Skill IDs | Role |
| --- | --- | --- |
| **Tier 0 — Orchestration** | `peas-coordinator`, `peas-director`, `peas-culler`, `peas-batch-planner` | Intent parsing, culling, batch grouping, deterministic routing |
| **Tier 1 — Ingest** | `peas-ingest`, `peas-raw-developer`, `peas-reference-analyzer` | Universal decode to linear `float32`, RAW demosaic, reference matching |
| **Tier 2 — Scene & Multi-Frame** | `peas-masker`, `peas-depth-estimator`, `peas-hdr-merger`, `peas-focus-stacker`, `peas-pano-stitcher` | Proxy segmentation, depth maps, HDR/focus/panorama compositing |
| **Tier 3 — Edit & Grade** | `peas-geometry`, `peas-restorer`, `peas-inpaint`, `peas-upscaler`, `peas-colorist`, `peas-local-grader`, `peas-retoucher`, `peas-film-emulator`, `peas-bw-master`, `peas-effects` | Non-destructive `PhotoEditRecipe` construction & linear grading |
| **Tier 4 — Render & Export** | `peas-social-cropper`, `peas-print-master`, `peas-watermark`, `peas-render-executor` | Tiled `float32` render, aspect variants, print/watermark, export |
| **Tier 5 — Quality Control** | `peas-qc-auditor`, `peas-color-auditor`, `peas-artifact-auditor`, `peas-privacy-auditor`, `peas-master-reviewer` | Photo Quality Quartet (clipping, skin, halo, privacy) & remediation |
| **Tier 6 & Meta** | `peas-documenter`, `peas-publisher`, `peas-recipe` | SHA-256 `RenderManifest`, atomic `.peas/` publish, recipe validation |

---

## Supported Formats & Optional Extras

### Input & Export Format Matrix

| Category | Input Extensions | Export Support | Bit Depths | Extra Required |
| --- | --- | --- | --- | --- |
| **Camera RAW (26)** | `.arw`, `.cr2`, `.cr3`, `.crw`, `.nef`, `.nrw`, `.dng`, `.raf`, `.orf`, `.rw2`, `.rwl`, `.srw`, `.pef`, `.sr2`, `.srf`, `.3fr`, `.fff`, `.iiq`, `.x3f`, `.gpr`, `.mrw`, `.erf`, `.kdc`, `.dcr`, `.mef`, `.mos` | — (ingest) | 16-bit linear | `peas[raw]` (`rawpy`) |
| **Pro / Standard Raster** | `.tif`, `.tiff`, `.png`, `.jpg`, `.jpeg`, `.webp`, `.jp2`, `.j2k` | `TIFF`, `PNG`, `JPEG`, `WEBP`, `JP2` | 8 / 16 / 32f (TIFF) | Core (built-in) |
| **Legacy Raster** | `.bmp`, `.tga`, `.gif`, `.ico`, `.ppm`, `.pgm`, `.pbm`, `.pnm` | — (ingest) | 8-bit | Core (built-in) |
| **Modern Containers** | `.heic`, `.heif`, `.hif`, `.avif`, `.jxl` | `HEIF`, `AVIF`, `JXL` | 8-bit | `peas[modern]` |
| **Linear HDR** | `.exr`, `.hdr` | `EXR` | 32-bit float | `peas[hdr]` / OpenCV |
| **Design** | `.psd`, `.svg` | — (ingest) | 8-bit | `peas[design]` |

### Optional Extras (`pip install peas[...]`)

| Extra | Packages | Capability |
| --- | --- | --- |
| `raw` | `rawpy>=0.21` | 16-bit linear camera RAW demosaic |
| `modern` | `pillow-heif>=0.18`, `pillow-jxl-plugin>=1.3` | HEIC/HEIF, AVIF, and JPEG XL decode & export |
| `hdr` | `OpenEXR>=3.2`, `imageio>=2.34` | Scene-referred 32-bit float EXR/HDR I/O |
| `color` | `opencolorio>=2.3` | OCIO color space transforms |
| `ai-mask` | `onnxruntime>=1.18` | Local ONNX subject/sky/skin segmentation |
| `vips` | `pyvips>=2.2` | High-speed libvips fallback decoding |
| `design` | `psd-tools>=1.9`, `cairosvg>=2.7` | Photoshop PSD & vector SVG rasterization |
| `metadata` | `piexif>=1.1.3`, `exifread>=3.0` | RAW EXIF extraction & sanitized EXIF serialization |
| `all` | All of the above | Full universal format & AI masking support |

---

## Installation & CLI Usage

```bash
# Core install (TIFF, PNG, JPEG, WEBP, JP2, BMP, TGA, GIF, PNM)
pip install -e .

# With all optional format & RAW decoders
pip install -e ".[all]"

# Or with uv
uv pip install -e ".[dev,all]"
```

### CLI Commands

```bash
peas probe photo.arw                    # Inspect metadata, bit depth, ICC, linear histogram
peas run photo.png --output out/        # Full 6-tier pipeline + Photo Quality Quartet
peas resume <task_id>                   # Resume interrupted run from .peas/handoffs/<task_id>.json
peas qc out/photo.jpg                   # Run Photo Quality Quartet audit standalone
peas models                             # Check installed optional extras
peas-lite edit photo.jpg --output out/  # Fast single-pass edit (Tiers 1, 3, 4, 6)
```

### IDE & Plugin Setup

PEAS ships MAS/VEAS-compatible manifests for Antigravity, Claude Code (`plugin.json`, `.claude-plugin/plugin.json`, `CLAUDE.md`), and Cursor (`.cursor/commands/`, `.cursor/rules/peas.mdc`), plus `.agents/skills/`:

- **Windows (PowerShell)**: `./install.ps1`
- **macOS / Linux**: `./install.sh`

---

## Development & Testing

```bash
pip install -e ".[dev]"
pytest
ruff check .
```
