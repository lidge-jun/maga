# Adapter: Tripo API & Meshy API Hybrid 3D Pipeline

> **Purpose.** Ingest raw 3D GLB files generated with the **Tripo API (`hybrid-tripo`)** or the **Meshy API (`hybrid-meshy`)**, then run **automated cleanup with Blender and `gltf-transform`** and pass the **`maga lint` gates** before commercial use. This route needs no local GPU. Running the official Microsoft TRELLIS.2 locally needs an NVIDIA GPU with at least 24 GB of VRAM and is verified on Linux.

Commands below use `maga`. The legacy name `opengame` runs the same CLI.

---

## 1. API key rules (mandatory)

- Read API keys **only from environment variables**.
  - Tripo uses `TRIPO_API_KEY`
  - Meshy uses `MESHY_API_KEY`
- **Never do the following**
  - **Never write or print** a key in `maga.json` (or an older `opengame.json`), `assets/asset-manifest.json`, source code, shell scripts, commit history, terminal logs or chat messages.
  - If you use `.env` locally, keep it in `.gitignore` and never push it to a remote.
- Check local readiness with `maga doctor`. It never prints or stores key values and shows only `TRIPO_API_KEY=SET/UNSET` and `MESHY_API_KEY=SET/UNSET`.

---

## 2. Why raw GLB files are blocked (measured evidence)

In an internal review of 13 released web games, Tripo (9) and Meshy (6) were the most used generators. **Very few games shipped a raw AI GLB**, and **9 of the 13 went through Blender cleanup**.

- **Excess triangles.** For the same crate prompt, the raw Tripo output reached **1.46M tris**. The web prop budget is 3,000 tris and the Roblox MeshPart hard cap is 20,000 tris.
- **Broken topology and UVs.** Raw files had unwelded vertices and fragments, holes of up to 4 cm, and white specks at distance caused by mipmap bleeding across tiny UV patches.
- **Rig and pose errors.** Mixamo rejected an attention pose because it needs a wide A-pose, and joints broke when a vertex had more than 4 bone weights.

The MAGA linter (`scripts/opengame_lint.py`) therefore **allows the `tripo` and `meshy` generators in commercial projects (they pass the license firewall)** and blocks meshes that have not been cleaned with **`RAW_AI_MESH_UNPROCESSED` (CRITICAL)**. The value of `postprocessed` decides the result.

| `postprocessed` | Result for a Tripo or Meshy mesh |
|---|---|
| `true` | Passes this check |
| `false` or missing | **`RAW_AI_MESH_UNPROCESSED` (CRITICAL)**, in drafts as well |
| `"pending"`, before the file exists | `AI_MESH_POSTPROCESS_PENDING` (WARNING) in drafts, CRITICAL with `--ship` |

---

## 3. End-to-end ingestion, cleanup and lint

### Step 1. Initialize the project and place fallbacks first (`fallbackProcedural`)

```bash
# Project that uses the Tripo API
maga init ./my-game \
  --profile threejs-webgpu \
  --name "My Game" \
  --genre action-rpg \
  --modeling hybrid-tripo \
  --with-starter

# Or a project that uses the Meshy API
maga init ./my-game \
  --profile threejs-webgpu \
  --name "My Game" \
  --genre action-rpg \
  --modeling hybrid-meshy \
  --with-starter
```

- Keep terrain, buildings, interiors and colliders procedural (`procedural-manifold` or `procedural-bpy`). Route only characters, creatures and organic hero props through Tripo or Meshy.
- Every API asset keeps its `fallbackProcedural` proxy, so the game stays fully playable before the external API responds.

### Step 2. Ingest the raw GLB into a staging folder

- Download raw GLB files from the Tripo API (`TRIPO_API_KEY`) or Meshy API (`MESHY_API_KEY`) into a **staging folder (`assets/_raw/tripo/` or `assets/_raw/meshy/`)**. Never put them straight into a runtime asset path (`assets/characters/`, `assets/props/`).
- Recommended prompt and generation options for humanoid characters
  - Use a **wide A-pose** and left-right symmetry, and generate weapons and capes separately.
  - Even with Meshy's automatic rigging, the next step must limit weights to 4 bones and normalize bone scale.

### Step 3. Six required cleanup steps (Blender and `gltf-transform`)

Clean the staged source (`_raw/*.glb`) in this order and write it to the final runtime path.

1. **Weld and clean up (Blender `bpy`)**
   - Merge unwelded vertices and pieces with `Merge by Distance`, and remove non-manifold edges and degenerate triangles.
   - Normalize coordinates and pivot to RH `+Y` up, `1 unit = 1m` and bottom center `(0, minY=0, 0)`. Negative scale (`det < 0`) is forbidden.
2. **Decimate and build LODs (Blender `bpy` or `gltf-transform simplify`)**
   - Stay within `maxCharacterTris` and `maxPropTris` of the target profile (web characters ≤15k–25k, web props ≤3k, Roblox MeshPart hard cap ≤20k).
   - Build 2–3 LODs, for example `14.5k / 8.2k / 3.5k`. Visible LODs preserve UV borders. Protect face and hand vertex groups.
3. **Unwrap UVs and build an atlas (`xatlas` or Blender Smart UV with a bake)**
   - Require zero overlap, the `[0,1]` range and enough padding to prevent white specks from mipmap bleeding at distance.
   - Merge to 1–2 materials or draw calls per asset, and bake normal and roughness maps.
4. **Normalize the rig and weights (characters and creatures)**
   - Allow at most 4 bones per vertex (`Limit Total = 4`, then `Normalize All`) and confirm compatibility with the shared 52-bone skeleton (Mixamo/VRM).
5. **Compress textures and meshes (`gltf-transform` and `ktx`)**
   ```bash
   # Example: optimize -> simplify/index -> KTX2 textures -> Meshopt geometry
   gltf-transform optimize assets/_raw/tripo/hero_raw.glb assets/_raw/tripo/hero_opt.glb
   gltf-transform etc1s assets/_raw/tripo/hero_opt.glb assets/_raw/tripo/hero_ktx2.glb
   gltf-transform meshopt assets/_raw/tripo/hero_ktx2.glb assets/characters/hero_player_01.glb
   ```
   *(Compress normal maps in `uastc` mode, and albedo and roughness maps in `etc1s` mode.)*
6. **Update the manifest (`assets/asset-manifest.json`)**
   - Record the actual `fileSizeMb`, `triangles`, `lodLevels`, `drawCalls`, `texturePx` and `bonesPerVertex`.
   - Set `"postprocessed": true` and `"postprocessPipeline"` only after the cleanup has run and someone has inspected the result.

---

## 4. Standard `assets/asset-manifest.json` snippet

```json
{
  "modelingStrategy": "hybrid-tripo",
  "defaults": {
    "format": ".glb",
    "compression": "EXT_meshopt_compression + KTX2",
    "generator": "tripo",
    "postprocessed": true,
    "postprocessPipeline": ["weld", "decimate", "lod", "xatlas", "ktx2", "meshopt"],
    "apiKeyEnv": "TRIPO_API_KEY"
  },
  "assets": [
    {
      "id": "hero_player_01",
      "name": "Player Protagonist",
      "category": "character",
      "pipeline": "ai_3d_postprocessed",
      "generator": "tripo",
      "license": "Commercial-API-Tripo",
      "postprocessed": true,
      "postprocessPipeline": ["weld", "decimate", "lod", "xatlas", "ktx2", "meshopt"],
      "format": ".glb",
      "fileSizeMb": 1.8,
      "triangles": 14500,
      "drawCalls": 1,
      "texturePx": 1024,
      "bonesPerVertex": 4,
      "hasLod": true,
      "lodLevels": [14500, 8200, 3500],
      "fallbackProcedural": "capsule_hero_proxy",
      "outputPath": "assets/characters/hero_player_01.glb"
    }
  ]
}
```

*(For Meshy, use the same structure with `modelingStrategy: "hybrid-meshy"`, `generator: "meshy"`, `license: "Commercial-API-Meshy"` and `apiKeyEnv: "MESHY_API_KEY"`.)*

---

## 5. Pass the lint gates

After cleanup, run the deterministic linter and confirm **zero failures (`PASS`)**. Add `--ship` before release.

```bash
maga lint --project ./my-game
maga lint --project ./my-game --ship
```

- **Conditions for passing**
  - `generator: "tripo"` or `"meshy"` passes the license firewall.
  - `postprocessed: true` passes `RAW_AI_MESH_UNPROCESSED`. A value of `false` is blocked at once as `CRITICAL`.
  - Triangles, file size (MB), draw calls, texture resolution, 4 bones, LODs and `fallbackProcedural` all meet their budgets.
- **Models that stay blocked (never mix them in)**
  - `hunyuan3d` (KR, EU and UK excluded, CRITICAL)
  - `cube3d` (research-only RAIL-MS, CRITICAL in commercial projects)
  - `triposg-flashvdm` (unaudited code derived from Tencent, CRITICAL)
