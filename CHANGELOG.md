# Changelog

## 1.4.0 — 2026-12-28

- Renamed **OpenGame to MAGA (Make Any Game Advanced)** to avoid naming collisions and sharpen the focus on building and polishing playable games. The repository is now [lidge-jun/maga](https://github.com/lidge-jun/maga). Use `maga` for new commands. The legacy `bin/opengame` shim keeps existing invocations working.
- Made the skill and eight production guides English-first with Korean mirrors. Clear requests go straight to a playable loop. The seven decisions in `maga choices` are optional.
- Made the CLI output English-first, and translated all nine adapters and the project templates to English.
- Added [Science of Fun and Player Psychology](references/16-science-of-fun-and-player-psychology.md), the [Prototype to Studio Quality-Up Playbook](references/17-prototype-to-studio-quality-up-playbook.md) and the [2025–2026 Modeling Sentiment Survey](references/03-modeling-hybrid-pipeline.md). Use `maga recipe game-feel` to retrieve implementation guidance from the CLI.
- Added active play-loop checks to the Chrome DevTools Protocol verifier. It sends input and checks for progress. Cropping to the game canvas prevents surrounding UI from masking a blank frame. The report and captured evidence remain hash-bound.
- Extended the postprocessing requirement to all recognized AI-generated 3D meshes. Detection covers Tripo, Meshy, OpenModeling, TRELLIS, Rodin, Hyper3D, Hunyuan3D, Stable Fast 3D, SPAR3D, Luma Genie, CSM, Sparc3D and Kaedim, plus any asset that declares an `ai-3d` or `image-to-3d` pipeline. An asset from any other generator needs that pipeline declaration to be checked.
- Hardened Gate F (play loop) and Gate G (art direction and UI).
- Added [Don’t Nod Off](examples/dont-nod-off), the third flagship.
- Fixed challenge share URLs across all three examples, fixed ghost input encoding masks in `push-it-cat` and `dont-nod-off` (preserving ghost playback in `cheese-dash`), added EN/KO language switching to all three demos, and fixed gameplay/SFX edge cases. Only `cheese-dash` plays a shared ghost back on screen. The other two record inputs in the link without a visible replay.
- Added all three web games to the [GitHub Pages arcade](https://lidge-jun.github.io/maga/). The CI matrix runs three Python jobs and three example builds with `verify --ship`. The Pages workflow checks the games before publishing.

## 1.3.0 — 2026-12-27
- **Self-contained installation:**
  - `opengame setup` now copies the runtime to `~/.local/share/opengame` (or `$XDG_DATA_HOME/opengame`) and links `~/.local/bin/opengame` to that copy, so the CLI keeps working after the source checkout is moved or deleted.
  - Installs are staged, checked and then swapped into place. Each managed folder carries `.opengame-managed.json`, and setup refuses to replace unmanaged files unless `--force` is passed.
  - Added `opengame uninstall` and `opengame update`, both with `--client`, `--dry-run`, `--yes` and `--json`.
  - `opengame doctor --client <id>` checks the contents of the installed bundle and exits `1` when a requested client is missing or corrupt.
  - `install.sh` works from a clone and through `curl ... | bash`.
  - Fixed the `pyproject.toml` wheel build and the Claude Code, Codex and Cursor plugin manifests.
- **License firewall and `--ship` checks:**
  - The license firewall now checks the `generator`, `model`, `source` and `license` fields, blocks non-commercial 3D assets in commercial projects, and requires `postprocessed: true` on Tripo and Meshy assets.
  - `--ship` rejects missing or draft visual specs, missing asset files, starter code replaced by comments, missing/failed `qa/visual-report.json` on web starters (`VISUAL_REPORT_MISSING` / `VISUAL_REPORT_FAILED`), recorded runtime errors, `CONFIG_WORLD_CONTRADICTION`, and sign-off evidence that is not an image.
  - Malformed manifests produce findings instead of Python tracebacks.
- **Hardened `opengame verify`:**
  - Blank or near-uniform frames (`BLANK_OR_UNIFORM_FRAME`), zero draw calls (`ZERO_DRAW_CALLS`), stalled loops, failed HTTP responses, and pages with no detectable game now fail. Linux headless CI automatically enables SwiftShader software WebGL flags.
  - Stale builds fail `--ship`. A missing browser or unsupported Node.js version reports `NOT_RUN` (exit `3`).
  - Content hashes ignore `starter/dist`, so reports stay valid in a clean clone. Temporary browser profiles are always removed.
- **Starters:** Fixed the `threejs-webgpu` type error, Defold input wiring, Roblox purchase handling, title escaping across engines, and 2D asset seeding.
- **Flagship examples:**
  - Rebuilt the `cheese-dash` interface as a deli ticket and butcher-block controls in place of web-app panels.
  - Replaced template data in both examples with manifests that describe their actual assets, world and audio.
- **Documentation:**
  - Added an English `README.md` and moved the full Korean guide to `README.ko.md`.
  - Added `NOTICE.md` and `SECURITY.md`.
  - Corrected outdated counts, unified the seven-decision numbering, and removed local paths from public docs.

## 1.2.0 — 2026-12-26
- **Zero-Dependency Runtime Verifier (`opengame verify`):**
  - Added `scripts/cdp_probe.mjs` (Node 22+ built-in `WebSocket` + `fetch`, zero npm dependencies) and `scripts/opengame_verify.py` wired as `opengame verify --project <dir> [--url ...] [--browser ...] [--ship] [--json]`.
  - Discovers local Chrome/Edge without auto-installing (exits `3 NOT_RUN` without writing fake reports when unavailable), captures deterministic 1440×900 & 390×844 PNG screenshots with SHA-256 `evidenceHashes`, binds `buildContentSha256`, wraps `GPUAdapter.requestDevice` to catch WebGPU `uncapturederror`, exempts frame-time gates under `SwiftShader`, extracts static `src/places/*/sites.ts` prop inventories (honestly marking dynamic modules as `opaque`), and always records `humanVisualSignOff: "pending"`.
- **Anti-Forgery, Greybox Primitive Block, Quest Consequence & City Cohesion Lint Gates (7 new codes):**
  - `QA_REPORT_INCOMPLETE` (`ERROR`): blocks minimal stub `soak-report.json` / `character-metrics.json` bypasses.
  - `QA_REPORT_UNBOUND` / `QA_REPORT_STALE` (`WARNING` / `--ship: ERROR`): enforces `buildContentSha256` freshness on `qa/*-report.json`.
  - `QA_EVIDENCE_MISMATCH` (`ERROR`): validates `qa/visual-signoff.json` approval hashes against actual contact-sheet PNG SHA-256 files.
  - `PRIMITIVE_ASSEMBLY_SHIP_BLOCKED` (`WARNING` / `--ship: ERROR`): restricts assembled `Sphere`/`Box`/`Cylinder`/`Cone` characters/cities to greybox prototyping only.
  - `QUEST_FLAG_UNREAD` (`WARNING` / `--ship: ERROR`): detects narrative flags set by quests/choices that are never read anywhere.
  - `CITY_FACADE_OR_SHADOW_DEFECT` (`WARNING` / `--ship: ERROR`): catches `planBuilding` facade bypasses, unshadowed fixed props, and landmark clutter over-cap in OSM/landmark worlds.
  - `UI_WEB_APP_CHROME` (`WARNING` / `--ship: ERROR`) + pre-build game-UI rules (`SKILL.md`, `references/14 §2.5`, `templates/design-direction.md`, `templates/visual-spec.json`): explicitly bans web-app modals, Tailwind pill badges, segmented web toolbars, and thin web stroke icons in JS/HTML games in favor of 9-slice sprites / world-object frames / art-matched icons, and clarifies that lint/verify reject defects rather than certifying aesthetic approval.
- **Starter, CI & Flagship Polish:**
  - `godot4 --dimension 2d --with-starter` now generates a genuine Godot 4 2D scene (`Node2D`, `CharacterBody2D`, `Camera2D`) instead of a 3D scene.
  - Generated Three.js `starter/qa/playwright-smoke.mjs` dynamically imports `playwright` and exits `3` (`NOT_RUN`) with an `opengame verify` fallback hint instead of crashing with `ERR_MODULE_NOT_FOUND`.
  - Remade `examples/push-it-cat` into a 2.5D studio-illustrated gouache WebGL2 diorama (13 cohesive transparent sprites, warm kraft-paper HUD, thermal receipt PNG share card) and added both flagship demos to CI with `--ship` linting.
  - Updated 8 core references (`05`, `06`, `07`, `10`, `12`, `14`, `15`, `adapters/koreauni-webgpu.md`) with city visual cohesion, persistent quest consequences, camera/vehicle rules, audible rhythm beats, and hash-bound verification specs.

## 1.1.0 — 2026-12-26
- **Open-World Integrity, Anti-Sprawl Patch Governance & Character QA (`--ship` release gate):**
  - Added `--ship` flag to `opengame lint` (honest draft `WARNING`s escalate to `ERROR` on `--ship` while keeping 1-shot arcade games zero-burden).
  - Fixed `init_game.py` honest OSM defaults (`buildingRoadClearanceChecked: false`, `verticalDatumVerified: false`, no fictional default plaza props seeded on `realworld-osm`).
  - Added `WORLD_PROP_ASSET_UNKNOWN`, `OSM_ROAD_CLEARANCE_UNVERIFIED` (fixes missing-key pass), `WORLD_PROP_UNSOURCED`, `WORLD_VERTICAL_DATUM_MISMATCH`, `COLLISION_SEAM_UNVERIFIED`.
  - Added opt-in `templates/patch-spec.json` (`PATCH_TYPE_INVALID`, `PATCH_SPRAWL_BLOCKED`, `PATCH_GENERATED_FILE_HAND_EDIT`), full-bundle traversal soak (`SOAK_REPORT_MISSING`, `SOAK_MIRROR_INCOMPLETE`, `TRAVERSAL_STUCK_FOUND`), and 3D humanoid gait/face/sign-off checks (`CHARACTER_METRICS_MISSING`, `GAIT_METRIC_OUT_OF_RANGE`, `FACE_QUALITY_DEFECT`, `HUMAN_VISUAL_SIGN_OFF_PENDING`).
- **Second Flagship Example (`examples/push-it-cat`):** 5-stage 3D cat tabletop red-light/green-light physics comedy with thermal damage receipt PNG share card (Gate A–G `--ship` 0 findings).

## 1.0.0 — 2026-12-26
- **11 target engine profiles & runnable starters:** `threejs-webgpu`, `threejs-webgl`, `phaser4`, `defold`, `cocos-creator`, `renpy`, `roblox`, `uefn`, `godot4`, `unity6`, `unreal5`.
- **Unified CLI & multi-client setup:** Added `--version`, `setup --client <claude_code|codex|cursor|antigravity|gemini_cli|opencode|all> [--dry-run] [--yes] [--json]`, `doctor --client`, `install.sh`, and `.claude-plugin` / `.codex-plugin` / `.cursor-plugin` skill manifests.
- **Game Art Direction & Visual Readability (Gate G):** Added `references/14-game-art-and-ui-direction.md`, `templates/design-direction.md`, `templates/visual-spec.json`, and deterministic Gate G checks (`DESIGN_SPEC_INCOMPLETE`, `HAZARD_COLOR_ONLY`, `INFO_LAYER_INVALID`, `METAL_WITHOUT_REFLECTION`, `SHADOWS_NOT_ENABLED`, `UI_EMOJI_ICON`, plus optional measured `qa/visual-report.json` checks).
- **Viral Fun & Audio/Video Pipelines (Gate E & Gate F):** Added `--fun-mode viral-mechanic|narrative-quest|hybrid`, `stageLadder`, `viralLoop.ts`, latest-model open-discovery audio/video/i2i guidelines, and `FUN_SPEC_MISSING` enforcement.
- **Flagship Example (`examples/cheese-dash`):** Full 5-stage 3D real-time polygon slicing web game with PBR `RoomEnvironment`, 3-tier value separation, colorblind-safe spatial telegraphs, 350ms aftermath beat, zero-leak shared knife geometry, accurate dash ghost replay, and 390px mobile layout.
