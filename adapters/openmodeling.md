# Adapter: OpenModeling & Hybrid 3D Asset Factory

> **Purpose.** Route **procedural geometry (Manifold, Blender Python)** and **AI 3D generators (TRELLIS.2 MIT, Tripo API, Meshy API)** from one source of truth, `assets/asset-manifest.json`. Only GLB files that pass automated cleanup, rigging and license checks enter the game project.

---

## 1. Hybrid routing rules

| Asset category | Default pipeline | Reason |
|---|---|---|
| Building modules, terrain, roads, interiors, colliders, machine parts | `procedural-manifold` / `procedural-bpy` | Exact metric dimensions, watertight geometry, snap grid, zero non-manifold edges |
| Hero characters, creatures, organic props, landmark sculptures | `trellis2` (MIT, first choice) / `tripo-api` / `meshy-api`, then Blender cleanup | Fast organic silhouettes and PBR textures |
| Weapons, vehicles and furniture with moving parts | Hybrid (procedural frame and hinges with an AI 3D shell, or PartCrafter/PartPacker) | Accurate rotation axes and socket coordinates |

### TRELLIS.2 hardware

The official [microsoft/TRELLIS.2](https://github.com/microsoft/TRELLIS.2) repository needs an **NVIDIA GPU with at least 24 GB of VRAM and is verified on Linux**. Community ports for less VRAM or other systems are unverified, so measure each one before relying on it. Without that hardware, use the [Tripo or Meshy API adapter](tripo-meshy.md). The requirement applies to generation. An existing GLB can be cleaned on any machine that runs Blender and `gltf-transform`.

## 2. License firewall (hard blocks)

- **CRITICAL block.** `hunyuan3d` (2.0, 2.1, 2.5 and 3.0). The Tencent Hunyuan Community License for 2.0 and 2.1 explicitly excludes **South Korea (KR), the EU and the UK**. Versions 2.5 and 3.0 stay blocked until their terms are verified.
- **CRITICAL block.** `triposg-flashvdm`. Code in TripoSG derived from FlashVDM may carry Tencent's regional restrictions.
- **CRITICAL block for commercial projects.** `cube3d` (`Roblox/cube`). The `CUBE3D Research-Only RAIL-MS License` covers academic and research use and forbids commercial bundling.

## 3. `openmodeling batch` and the cleanup pipeline

Entries in `assets[]` of `assets/asset-manifest.json` are designed to be compatible with the `openmodeling batch` input spec.

1. **Fallback first (`koreauni-gta` pattern).** Place the `fallbackProcedural` mesh and collider first so the game is fully playable before any AI asset arrives. Swap in the AI asset asynchronously once ingestion is complete.
2. **Required cleanup order**
   - `Weld` merges unwelded pieces and removes the tens of thousands of fragments found in raw Rodin and Tripo GLB files.
   - `Decimate / Retopo` stays within `maxCharacterTris` and `maxPropTris` of the target profile and builds 2–3 LODs. **Humanoid characters require protection.** Lock the vertex groups around the head, face, eyes and mouth, or protect them with separate weights, so that decimation does not tear face triangles. **Never map a decimated `.lod1.glb` to close range (`LOD0`).**
   - `UV Unwrap & Pack` uses `xatlas` with the `[0,1]` range, zero overlap and padding to prevent mipmap bleeding at distance. **Give a humanoid face its own island or material with at least `12 texels/cm`**, and never let it shrink below 1% of the total UV area.
   - `Normal / Roughness Bake & Texture Atlas` limits each asset to 1–2 materials. **For a stylized humanoid face, transfer normals from an ellipsoid or smooth proxy before export, and never call `computeVertexNormals()` at run time.**
   - `Coordinate & Rig Normalization` uses RH `+Y` up, `1 unit = 1m` and a bottom-center pivot `(0, minY=0, 0)`. It rejects negative scale and limits skinning to 4 bones per vertex (`Limit Total = 4`, then `Normalize All`). Humanoids use a wide A-pose and the shared 52-bone/VRM mapping.
   - `Compression` uses `gltf-transform` with `EXT_meshopt_compression` (`POSITION` and triangle order unchanged) and `KTX2` (UASTC for normals, ETC1S for albedo).
3. **Automatic rigging**
   - Humanoids retarget to the shared 52-bone skeleton (Mixamo/VRM) and reuse the existing animation library.
   - Other bodies, such as creatures and mechs, use `UniRig` (SIGGRAPH 2025) with `SkinTokens` (2026), or `MagicArticulate` (CVPR 2025).
4. **Gate check.** Run `maga lint --project <dir>` right after ingestion, and add `--ship` for release. The legacy name `opengame` and a direct call to `python3 scripts/opengame_lint.py --project <dir>` run the same checks. Confirm that budgets, LODs, licenses, humanoid face and gait metrics (`FACE_QUALITY_DEFECT`, `GAIT_METRIC_OUT_OF_RANGE`) and sources for real places (`WORLD_PROP_UNSOURCED`) all pass. `--ship` also requires `"postprocessed": true` on every AI 3D mesh (`RAW_AI_MESH_UNPROCESSED`). When you replace a character model, check that no hardcoded blink or expression UVs still belong to the old model. Use blend shapes or rigged eyelids.
