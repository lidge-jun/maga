# Adapter: KoreaUni-GTA WebGPU/TSL Production Runtime Guardrails

> **Purpose.** Bring the **Three.js WebGPU + TSL + Rapier3D + Rust/WASM** operating patterns from the public project [`koreauni-gta`](https://github.com/lidge-jun/koreauni-gta) to MAGA web targets. The patterns were established while fixing real failures, including 300–500 ms stutters, a 3.4 GB heap, a 1,027 ms long task on Windows, signs floating in the air and an exceeded WebGPU varying limit.

---

## 1. Six-stage tick and five-stage frame contract

- **Fixed timestep (`FIXED_DT = 1/60`, `MAX_SUBSTEPS = 5`)**
  - Six tick stages run as `input → script → control → sim → physics → resolve`.
  - Five frame stages run as `camera → stream → animate → ui → render`.
- **Separate audio and game RNG.** Keep the random pitch generator for audio apart from the simulation RNG, so the simulation stays deterministic with or without sound.

## 2. Time and byte budgets, and atomic chunk swaps (`Arrival`)

- **Split shader compilation (`compile.ts` pattern)**
  - Budget `FIRST_DRAWS_MS = 3.5ms` per frame for first draws (`16–50ms` behind a loading curtain). Submit at most `2` new pipelines per frame, cap concurrent driver compiles at `12`, and give ground and walls priority.
  - Keep the shader pipeline cache of unloaded chunks for the lifetime of the material, which prevents recompilation on re-entry.
- **Upload buffers and reclaim heap (`send.ts` pattern)**
  - A pool of 3 web workers generates `128m` chunks ahead of the player, using velocity to look `1.6 s` and at most `36m` ahead.
  - Cap GPU uploads at `4MB` per frame. Release CPU-side `BufferAttribute` arrays right after upload (`spare()`), which halves the JS heap.
  - Decode off the main thread with `createImageBitmap` and call `ImageBitmap.close()` right after upload.
- **Swap atomically (`Arrival`).** Keep the old chunk until ground and wall buffers, textures, physics colliders and the shader rehearsal are all complete. Then swap everything in one frame, with zero floating signs or windows.

## 3. Geometry, physics and compression rules

- **Safe Meshopt compression.** When applying `EXT_meshopt_compression` with 16-bit normal quantization, **never change `POSITION` bits or triangle order**. Changing them causes z-fighting and shading differences.
- **Matching terrain diagonals and `castSure`.** Split each cell of the 4 m `TerrainGrid` along the `(x0,z1)-(x1,z0)` diagonal so that it matches the Rapier `heightfield` (`FIX_INTERNAL_EDGES`) exactly. If a raycast misses, retry with a small `(+1.1cm, +0.7cm)` offset.
- **Rapier 0.21 soft-body hook workaround.** Disable the unused hook that visits every collider for soft bodies, which lowers step cost.
- **Crowds and the WebGPU varying budget.** Draw distant crowds with a pose texture (`DataTexture` or VAT) and instancing in one draw call. Promote only NPCs within `28m` of the camera to rigged 3D, and demote them at `31m` for hysteresis. Pack damage and state bits into unused channels of existing varyings to stay under the WebGPU vertex output limit.

## 4. Playwright CDP automated QA harness

- Audit driving, combat and coordinates headlessly with the deterministic URL parameters `?test=1&seed=<seed>` and the `window.__GAME_DIAGNOSTICS__` hook.
- On macOS and Linux, use **direct CDP capture** at normal process priority. This avoids the DPR reset caused by `page.screenshot()` and timing distorted by shell `nice`.
- Always measure iOS Safari performance on a real device over **`https://`**. Over `http://` the JIT is disabled and Rapier runs 75–87 times slower.

## 5. `koreauni-gta` postmortem of 27 deployments — required recurrence checklist

Building a real 3D open world of Anam and Korea University exposed the nine structural defects below. Each entry includes the rule that MAGA adopted in response, starting in v1.1.

1. **The 3.28 m vertical cliff at SK Future Hall (`9b7ecb9b`).** Central plaza terrain was lowered from 5.85 m to 2.20 m without re-auditing the neighboring landmark (`sk_future.ts:8`, origin Y=6.7m). Four of five plaza approaches ended below the lobby (y=2.8m). The follow-up patch hand-edited a generated file marked `"Do not edit"` and left the generator (`sk_future.mjs`) unfixed. The test missed the cliff because it started on an invisible platform instead of the road.
   - **Rule.** After a terrain change, re-audit every landmark within 15 m. Verify every door as a round trip with the real controller, **starting on the outside road at least 8 m away**. Never hand-edit generated files (`PATCH_GENERATED_FILE_HAND_EDIT`, `WORLD_VERTICAL_DATUM_MISMATCH`, `COLLISION_SEAM_UNVERIFIED`).
2. **Missing shop measurements in the public mirror and hidden stuck spots.** The public mirror lacked `assets-src/city/shops` (6 measurement files), so 12 remote prop batches passed with one dummy entry. `full_traversal_audit.test.ts` found 151 P0 and 10,278 P1 issues and still passed because it asserted `> 0`. `ground()` (0.5 m) disagreed with `stepUp` (0.35 m), and 61 of 80 places had no collider.
   - **Rule.** Unless `dataCompleteness == "full-bundle"`, report `NOT RUN` and block the merge (`SOAK_MIRROR_INCOMPLETE`). Require P0=0 and count every automatic rescue as a defect (`TRAVERSAL_STUCK_FOUND`). "It already failed on main" is not an exemption.
3. **Autonomous improvement turned into prop spam.** Of 347 non-merge commits after the SK regression, 73 added decoration or props and only 7 touched `src/physics`. Of 96 GLB files, 32 were unused, and all 96 had `sourceUrl: null`. Prop lanes had been started to keep idle workers and GPUs busy.
   - **Rule.** Declare a single patch type in `design/patch-spec.json`. Lock `CONTENT` and new decoration while any P0 or P1 is open (`PATCH_SPRAWL_BLOCKED`). Require `sourceGrade` for real places (`WORLD_PROP_UNSOURCED`). Story and mission growth is allowed once the defects are cleared.
4. **Awkward running that survived 16/16 passing `hero_locomotion` tests.** A constant from the old 2.4 m clip remained on a 3.42 m clip. Stride was fixed at 3.98 m, airtime was 68%, the pelvis bobbed 15.9 cm, and the run limped with a 29–35° knee difference between sides. Legs, footsteps and camera ran on three unsynchronized clocks (2.59 vs 2.31 Hz).
   - **Rule.** Use one distance-based phase clock and a stride that follows speed. Record `qa/character-metrics.json` (`GAIT_METRIC_OUT_OF_RANGE`) and get human approval of an 8-frame contact sheet.
5. **Broken character faces.** The NPC manifest shipped only a decimated `.lod1.glb` without face protection, even at close range (`npc_cast.ts:262-274`). Blink UVs were hardcoded for an older model (`hero_look.ts:25`), the skin shading in `surface.ts` was never wired (`m.skin`), and the face used 0.61% of the UV area (~9 texels/cm).
   - **Rule.** Force LOD0 at close range, protect the face during decimation, and separate the eyes from the eyelids. Require `faceUvTexelsPerCm >= 12`, `skinShaderWired: true` and `computeVertexNormalsOnFace: false`. Get human approval of an 8×2×5 portrait sheet (`FACE_QUALITY_DEFECT`, `HUMAN_VISUAL_SIGN_OFF_PENDING`).
6. **City facade bypass, props without shadows, split materials and an ineffective GTAO parameter.** `shop_facades.ts` bypassed `planBuilding`. As a result, 338 of 401 awnings were misattached, window railings were off by a median of 0.95 m, and 205 of 560 rooftop objects floated by up to 5.01 m. All 237 locations across 12 prop batches had `castShadow=false`. `src/places` had 253 separate materials, distant colors popped (`dE 6–36`), and 97–120 objects crowded the 60 m around landmarks. `pipeline.ts:99` set `GTAO.distanceExponent=1.4`, a parameter that was retired and has no effect in Three.js 0.188.
   - **Rule.** Attach everything to `planBuilding` anchors only (`<= 0.05m`). Fixed props (`>= 0.5m`) need shadows or contact AO. Use one shared material port, and cap clutter along landmark sightlines (`CITY_FACADE_OR_SHADOW_DEFECT`). Follow the Three.js 0.188 `CityGenerator.js` and `StreetTreeGenerator` patterns.
7. **Choices without consequences and silent rhythm missions.** Of 404 choices, 67.1% left no lasting change. Of 196 flags, 78 were never read and 80 were read only by their own receipt, with 3 links to other missions. There were 9 regulars and only 4 in the schedule pool. 51 `way-*` missions started automatically on approach with no cap on simultaneous markers. 34 rhythm missions had no audible beat, and 146 Korean subtitle lines exceeded the width limit.
   - **Rule.** Block unread flags (`QUEST_FLAG_UNREAD`). Give 8–12 regulars a three-slot daily schedule and individual affinity. Show `<= 3` markers at once and require an audible beat in every rhythm mission. Limit Korean subtitles to 16 characters per line, 2 lines and 12 characters per second.
8. **Camera, boarding and HUD mismatches.** The `min()` on the line after `camera.ts:195-196` canceled zoom-in smoothing. Boarding blended the hero over 0.55 s while the camera snapped at once. Reversing forced the camera to align forward. Free play had no speed check on boarding and no feedback for a blocked exit. The HUD showed a goal of 130 credits while graduation needed 100.
   - **Rule.** Preserve zoom-in damping, synchronize camera and character blends when boarding or exiting, and disable auto-alignment in reverse. Read the HUD goal from a single constant.
9. **Preventing forged reports and a broken starter smoke test.** Missing numbers used to pass as 0, and the smoke test could not run without `playwright`.
   - **Rule.** Use `maga verify`, a Node CDP verifier with zero npm dependencies. It binds each report to `buildContentSha256` and PNG hashes, backed by `QA_REPORT_INCOMPLETE`, `QA_REPORT_UNBOUND`, `QA_REPORT_STALE` and `QA_EVIDENCE_MISMATCH`.
