# Adapter: Multi-View Reference & 4-View Transparent i2i Turnaround

> **Purpose.** Standardize the **folder layout, metadata schema, validation and CLI integration** for the path from reference photos, to a 90° four-view i2i turnaround (`front`, `left`, `right`, `back`) on a transparent background, to input for the `openmodeling`, `tripo` and `meshy` 3D backends.

Commands below use `maga`. The legacy name `opengame` runs the same CLI.

---

## 1. Standard reference folder layout

Store every multi-view 3D asset under `assets/refs/<asset_id>/` in the project, with this structure.

```text
assets/
├── asset-manifest.json
├── refs/
│   └── <asset_id>/                    # e.g. hero_player_01, landmark_tiger_statue
│       ├── source_photos/             # Step 2A: original reference photos and measurements
│       │   ├── ref_front_01.jpg
│       │   ├── ref_side_01.jpg
│       │   └── ref_back_01.jpg
│       ├── front.png                  # Step 2B: 0° transparent PNG (RGBA, square)
│       ├── left.png                   # Step 2B: 90° transparent PNG (RGBA, same scale)
│       ├── right.png                  # Step 2B: 270° transparent PNG (RGBA, same scale)
│       ├── back.png                   # Step 2B: 180° transparent PNG (RGBA, same scale)
│       └── sheet_meta.json            # Size, lighting, alpha and normalization metadata
├── _raw/                              # Quarantined raw GLB from 3D backends (never committed or shipped)
└── characters/ | props/ | landmarks/  # Final runtime GLB after cleanup, KTX2 and Meshopt
```

### Standard `sheet_meta.json` schema

```json
{
  "schemaVersion": "1.0.0",
  "assetId": "hero_player_01",
  "category": "character",
  "targetHeightMeters": 1.72,
  "scaleSource": "measured",
  "pose": "wide_a_pose",
  "turnaround": {
    "generationMode": "i2i",
    "referenceGrounded": true,
    "orthographic": true,
    "imageModel": "chatgpt-image | google-flow | grok-imagegen | higgsfield | china-image-models | open-discovery",
    "views": ["front", "left", "right", "back"],
    "angleStepDeg": 90,
    "transparentBackground": true,
    "evenLighting": true,
    "resolutionPx": 1024,
    "bottomBaselineYRatio": 0.92,
    "topHeadYRatio": 0.08
  },
  "i2iTool": "any-latest-i2i-surface",
  "sourcePhotos": [
    "source_photos/ref_front_01.jpg",
    "source_photos/ref_side_01.jpg",
    "source_photos/ref_back_01.jpg"
  ],
  "notes": "Neutral studio lighting, no cast shadow, sleeve emblem verified across left/right/back."
}
```

---

## 2. Check transparency and scale before the 3D backend

Confirm that all four PNG files meet these conditions before sending them to a 3D backend.

1. **RGBA alpha channel and transparent background**
   - All four files must be `PNG RGBA`, and the average alpha of each corner (for example a 16×16 px area) must be `0`.
   - A JPG with a white or gray background, or a translucent ground shadow, violates `transparentBackground`. Run background removal again (rembg, or i2i with `transparentBackground: true`).
2. **Resolution and bounding box alignment**
   - All four files share one square resolution (`1024×1024` or `2048×2048` recommended).
   - The vertical bounding box (`minY`, `maxY`) of pixels with alpha > 16 must match across the four views **within ±2%**. This prevents side and back views from collapsing to a different scale.
3. **Even lighting and aligned levels**
   - Allow no directional highlights or heavy self-shadowing. Sleeve, waist, knee and floor heights must line up horizontally across the four views.

---

## 3. `turnaround` fields in `assets/asset-manifest.json`

`maga init ... --multiview` records the `turnaround` object below on AI 3D assets in `assets/asset-manifest.json`. Choosing a hybrid modeling backend for a 2.5D or 3D game does the same. Gate 5 of `maga lint` (`scripts/opengame_lint.py`) then validates it.

```json
{
  "id": "hero_player_01",
  "category": "character",
  "pipeline": "ai_3d_postprocessed",
  "generator": "openmodeling",
  "postprocessed": true,
  "turnaround": {
    "refsDir": "assets/refs/hero_player_01",
    "generationMode": "i2i",
    "referenceGrounded": true,
    "orthographic": true,
    "imageModel": "auto",
    "views": ["front", "left", "right", "back"],
    "transparentBackground": true,
    "evenLighting": true,
    "angleStepDeg": 90
  }
}
```

The example shows a finished asset. A new project starts with `"postprocessed": "pending"`. Change it to `true` only after cleanup has run and someone has inspected the result.

> **Lint failures (Gate 5-A, which stops poor input before it reaches the 3D backend)**
> - `transparentBackground !== true`, or any missing view (`front`, `left`, `right`, `back`), raises **`MULTIVIEW_TURNAROUND_INVALID` (ERROR)**
> - `generationMode === "t2i"` (generated from text with no real photo) raises **`MULTIVIEW_T2I_SLOP_RISK` (ERROR)**
> - `referenceGrounded === false` raises **`MULTIVIEW_UNGROUNDED_REF` (ERROR)**
> - `orthographic === false` (three-quarter perspective distortion) raises **`MULTIVIEW_PERSPECTIVE_SLOP` (ERROR)**

---

## 4. Connect each backend

### A. Generate with several i2i image models (always from real photos, never bare t2i)
1. **Collect real photos (`source_photos/`).** Save at least 1–4 real reference photos first, such as street view, site photos or product shots.
2. **Compare several image models.** Do not pin a version name or a way of running it. Always search for the latest model, and switch as soon as one produces poor output.
   - **ChatGPT images (latest OpenAI model).** Native RGBA PNG with a transparent background and multi-reference `i2i`.
   - **Google Flow / Nano Banana (latest Google image and video models).** Preserves real textures and local Korean detail, and connects to video (`i2v`). Separate the alpha afterward if the output is opaque.
   - **Grok ImageGen (latest xAI model).** A fast `i2i` alternative for comparing stylized and realistic results.
   - **Higgsfield.** Style-consistent `i2i` from existing photos or concept art, with camera moves through `i2v`.
   - **Chinese image models.** The latest models from ByteDance **Seedream**, Kuaishou **Kling**, Alibaba **Qwen-Image** and others.
   - **Open-source models.** Examples include the **FLUX** and **Qwen-Image** families. Search GitHub and Hugging Face for the latest open-source `i2i` model at run time.
3. **Run i2i in two stages**
   - `front.png` sets the front anchor. Pass `source_photos/` as `referenceImages` with `orthographic: true`, `transparentBackground: true` and `evenLighting: true`. Leave small text that tends to break as a blank panel, and composite it later as a decal.
   - `left.png`, `right.png` and `back.png` use the approved `front.png` together with `source_photos/` as `referenceImages`, producing orthographic views at 90°, 270° and 180°.

### B. `openmodeling`, single or batch (`hybrid-openmodeling`)
```bash
# Single multi-view asset
openmodeling generate \
  --input assets/refs/hero_player_01/front.png \
  --views assets/refs/hero_player_01/left.png \
          assets/refs/hero_player_01/right.png \
          assets/refs/hero_player_01/back.png \
  --output assets/_raw/openmodeling/hero_player_01.glb

# Batch production from asset-manifest.json (reads turnaround.refsDir)
openmodeling batch --manifest assets/asset-manifest.json
```

Local TRELLIS.2 generation needs an NVIDIA GPU with at least 24 GB of VRAM and is verified on Linux. See [`adapters/openmodeling.md`](openmodeling.md).

### C. Tripo API (`hybrid-tripo`) and Meshy API (`hybrid-meshy`)
- **Tripo multi-view (`TRIPO_API_KEY`).** Submit the four PNG files (`front`, `left`, `right`, `back`) to the multi-view endpoint with PBR and Remove Lighting enabled. Save the result to `assets/_raw/tripo/<asset_id>.glb`. Then run the six-step cleanup in [`adapters/tripo-meshy.md`](tripo-meshy.md) (`weld → decimate/LOD → xatlas UV [overlap ≤ 0.05%] → bake → KTX2 → Meshopt`).
- **Meshy multi-view (`MESHY_API_KEY`).** Submit the four PNG files as a Multi-Image-to-3D task. Save the result to `assets/_raw/meshy/<asset_id>.glb`. Then run the same six-step cleanup and normalize weights to 4 bones (`Limit Total = 4`).
- Finish with `maga lint --project <project_dir>` and confirm that Gate A and Gate 5 both pass.
