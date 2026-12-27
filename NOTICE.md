# Notice

MAGA (formerly OpenGame) is Copyright (c) 2026 Byungjun Kim (lidge-jun) and OpenGame contributors, and is released under the [MIT License](LICENSE).

## Example game assets

### `examples/dont-nod-off`

The [asset manifest](examples/dont-nod-off/assets/asset-manifest.json) records all 13 illustrations in [starter/public/art/](examples/dont-nod-off/starter/public/art/) as local image-to-image work (`generator: local-i2i`, `pipeline: i2i-sprite`). The project distributes these files under the [MIT License](LICENSE) to the extent it holds rights in them. The manifest identifies the process and output files but does not specify the model version, prompts or individual source images.

| Use | Files |
|---|---|
| Subway interior | `bg-subway-car.jpg` |
| Commuter and expressions | `commuter-body.png`, `commuter-head-awake.png`, `commuter-head-sleepy.png`, `commuter-head-thunk.png` |
| Other passengers | `neighbor-left.png`, `neighbor-right.png` |
| Buttons | `ui-btn-emerald.png`, `ui-btn-ticket.png`, `ui-btn-amber.png` |
| Signs and controls | `ui-hud-sign.png`, `ui-token-pause.png`, `ui-coffee-cup.png` |

The game synthesizes sound effects at runtime with the Web Audio API. It includes no recorded audio.

### `examples/push-it-cat`

The 19 PNG and JPG files in `examples/push-it-cat/starter/public/art/` are **AI-generated** illustrations made for this project. They cover the room background, the cat, the owner, the fragile props and the interface pieces. They are distributed under the MIT License as MAGA project assets.

The images were made with local image-to-image (`i2i`) tooling. The prompts, source images and model name were not archived, so this repository cannot show how each file was generated.

Copyright protection for AI-generated images differs between countries. The MIT License applies to whatever rights the project holds in them.

Sound effects are synthesized at runtime with the Web Audio API. No audio files are included.

### `examples/cheese-dash`

The 3D scene is procedural Three.js geometry and materials created in code. The 7 WebP interface images in `examples/cheese-dash/starter/public/ui/` were rendered from this project's own Three.js and Canvas code, which is in `examples/cheese-dash/starter/tools/render-ui.html`. They are not AI-generated images.

All sound effects are synthesized at runtime with the Web Audio API. No model or audio files are included. The code and images are released under the MIT License.

## Code adapted from koreauni-gta

The Stage 5 WebGPU and streaming optimization patterns are ported and generalized from [koreauni-gta](https://github.com/lidge-jun/koreauni-gta), an open-source project released under the MIT License, Copyright (c) 2026 Byungjun Kim.

| MAGA module | koreauni-gta source |
|---|---|
| `shaderBudget.ts` (shader warmup budget) | `src/render/compile.ts` |
| `chunkStreamer.ts` (chunk streaming and upload budget) | `src/render/send.ts`, `src/city/module.ts` |
| `crowdTier.ts` (crowd detail levels) | `src/actors/crowd.ts`, `src/actors/npc_cast.ts` |
| `qa/playwright-smoke.mjs` (runtime smoke test) | `tools/qa/play.mjs` |

The generated Three.js starters include these modules through `scripts/starter_templates.py`. All three example games carry copies in `starter/src/runtime/` and `starter/qa/`. The approach is described in `references/11-production-optimization-stage.md` and `adapters/koreauni-webgpu.md`.

## Third-party software

The examples install these packages from npm. They are not copied into this repository.

| Package | License | Used for |
|---|---|---|
| three | MIT | 3D rendering, included in the built games |
| @types/three | MIT | Development only |
| vite | MIT | Development only |
| typescript | Apache-2.0 | Development only |

The MAGA command line tool uses only the Python standard library and built-in Node.js modules.

## Names

Engine, service and product names mentioned in MAGA belong to their respective owners. MAGA is not affiliated with or endorsed by them.
