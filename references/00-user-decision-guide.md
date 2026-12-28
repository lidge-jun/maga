# Reference 00 — User Decision Guide (Seven Choices and Their Trade-offs)

> Korean mirror: [00-user-decision-guide.ko.md](./00-user-decision-guide.ko.md)
>
> **Purpose.** Compare what each choice gives you and what it costs before you start a game. The guide serves first-time creators and experienced developers.
>
> **Global rule.** Do not pin old model names or a single access route (web, API, local or CLI) for AI 3D, `i2i` images, `i2v` video, music, SFX or TTS. Look up the **current model, open-source release and commercial terms** when you run the work.
>
> **Terminal view.** Run `maga choices` with `--topic web|engine|dimension|modeling|multiview|world|genre|fun|physics|optimization|audio|video`. The legacy command `opengame` still works.
>
> **What MAGA includes.** 7 choices, 11 target profiles (`profiles/`), 18 references (`references/00..17`), 10 templates, 9 adapters and 8 lint gates (Gates A–G plus Gate 5).

Skip any choice that the user has already made. A clear small request should go straight to a playable loop.

---

## Quick recommendations

| What you want to make | First profile to try | Why |
|---|---|---|
| A **3D** portal or viral game that opens from a link on phone and PC | **`threejs-webgl`** | 99%+ browser support, 0.5–3.3 s to first frame on iPhone, easier to stay within Poki's 5 MB guidance |
| A 3D web open world with heavy shaders or compute | **`threejs-webgpu`** | One TSL shader source, WebGL2 fallback and streaming tested in `koreauni-gta` |
| A **2D web or portal** platformer, roguelike or top-down arcade game | **`phaser4`** | Beam WebGL batching, built-in 2D physics and tilemaps, small builds |
| A **1–2 MB HTML5 portal game** with a scene editor and mobile release | **`defold`** | The only editor engine here that meets portal size limits where Unity (20–40 MB) and Godot (~31 MB) struggle |
| A **messenger mini app or instant game** for WeChat, Telegram, LINE or Kakao | **`cocos-creator`** | Main package up to 4 MB with remote Asset Bundles, in TypeScript |
| A **visual novel, mystery, dating sim or story game** | **`renpy`** | Fully text-based (`.rpy`), so AI authoring works well. Rollback, saves and localization are built in |
| UGC with free multiplayer, built-in discovery and strong AI or CI automation | **`roblox`** | Auto-scaling servers, social graph, Server Authority, Rojo, Lune and Studio MCP (34 tools) |
| A Fortnite island with **UE5-class 3D visuals** | **`uefn`** | Free global crossplay and the strongly typed Verse language, with a 100,000-unit memory cap |
| A Steam or PC indie game with no royalty and open source | **`godot4`** | MIT license, built-in Jolt physics, `--headless` CI |
| App store release with ads or IAP, plus consoles | **`unity6`** | Mature mobile stores, ad and payment SDKs, console certification and Asset Store |
| Photorealistic AA or AAA on PC and console | **`unreal5`** | Nanite, Lumen and World Partition. A poor fit for solo or web work |

---

## Choice 1. Renderer and engine

### 1-A. WebGL or WebGPU for web games

Both work with Three.js. Measured load time and reach differ a lot.

| Item | **WebGL (`threejs-webgl`, WebGL2)** | **WebGPU (`threejs-webgpu`, TSL with WebGL2 fallback)** | How to decide |
|---|---|---|---|
| **Browser support** | **99%+**, including older Android, Chromebooks and iOS | **About 85–90%** (Poki measured 80.9%, or 87.6% with compatibility mode) | Maximum reach favors WebGL |
| **First frame on iPhone** | **0.5–3.3 s** (`Blitzwreck`, iPhone 15 Pro Max) | **6.9–13.5 s**, with a worst reported `compileAsync` case of 93 s | Instant mobile links favor WebGL |
| **Portal size and drop-off** | Fits Poki's **5 MB initial load** guidance more easily. Each extra MB loses **2–3%** of players, and loads under 4 s convert at **81%** | TSL and runtime overhead, plus a separate WebGL2 fallback to maintain | Poki, CrazyGames and YouTube Playables favor WebGL |
| **CPU cost of separate meshes** | Low and stable | **1.5–2.4x slower on CPU** than WebGL with many separate meshes, so `InstancedMesh` or `BatchedMesh` is required | Quick prototypes without batching favor WebGL |
| **Advanced graphics and open worlds** | No compute shaders, hand-managed GLSL, draw-call limits in large scenes | **Compute shaders**, virtual shadow maps (0.1 ms desktop, 1 ms mobile), **one TSL codebase** for WGSL and GLSL, `koreauni-gta` streaming | Open worlds, crowds, particles and post effects favor WebGPU |
| **Main caution** | iOS Safari can kill a tab near **300 MB VRAM**. Use KTX2, FXAA and `pixelRatio ≤ 1.5` | Officially `experimental`. Objects can vanish on the WebGL2 fallback (`Capybara` case) | Test the WebGL2 fallback every time you choose WebGPU |

- For portals, mobile links and fast entry, start with **`threejs-webgl`**.
- For desktop open worlds, compute and large-scale instancing, start with **`threejs-webgpu`**.

### 1-B. All 11 targets

| Profile | Strengths | Limits | Cost and license | Use it for |
|---|---|---|---|---|
| **`threejs-webgl`** | Runs from a URL, 99%+ support, 0.5–3.3 s on iPhone, 1–5 MB bundles, strong AI coding and Playwright CI | ~300 MB iOS VRAM limit, no compute shaders, no editor | **MIT, free** | Portals, mobile viral games, light 3D or 2.5D |
| **`threejs-webgpu`** | Runs from a URL, TSL and compute shaders, large instancing and open worlds | 85–90% support, 6.9–13.5 s first frame on iPhone, `experimental`, fallback QA required | **MIT, free** | Desktop 3D web worlds, advanced VFX, Electron |
| **`phaser4`** | **2D web** with Beam WebGL batching (`Sprite/TilemapGPULayer`), built-in physics, tilemaps and audio, Poki ≤5 MB | No 3D lighting or WebGPU. Unpacked sprites raise iOS VRAM, so pack atlases up to 2048 px | **MIT, free** | 2D platformers, roguelikes, top-down arcade |
| **`defold`** | **1–2 MB HTML5 core**, scene editor, `bob.jar` CLI, Poki and CrazyGames SDKs | Limited advanced PBR and open worlds, weak Lua typing (Teal helps), source-available and not OSI MIT | **Free, 0% royalty** | Tiny portal games with iOS, Android or Switch builds |
| **`cocos-creator`** | One-click **WeChat, TikTok, LINE, Kakao and Telegram** builds, ≤4 MB main package with subpackages, TypeScript | WebView RAM ≤300 MB, remote bundles required, weaker Western console and AAA ecosystem | **Free, open-source engine** | Messenger mini apps, instant games, Asian mobile web |
| **`renpy`** | **Text `.rpy` with Python 3**, rollback, saves, localization, Steam, mobile and web | Unsuited to real-time action, physics or 3D. Declare mutable state with `default` | **MIT, free** | Visual novels, mysteries, dating sims, interactive stories |
| **`roblox`** | **Built-in discovery and free auto-scaling multiplayer**, Server Authority, Studio MCP (34 tools), Git, Rojo and Lune CI | No custom shaders, **20,000-triangle** MeshPart cap, 4 bones, 600–800 MB mobile RAM ceiling, platform lock-in | 30% platform fee plus DevEx | Battlegrounds, tycoons, obbies, live social games |
| **`uefn`** | **Fortnite traffic, free crossplay and UE5-class visuals**, Verse | **Hard 100,000-unit island memory cap**, no custom C++ or external HTTP, limited open CLI and AI automation | Engagement payouts | High-end 3D shooter, action or party islands |
| **`godot4`** | **MIT with 0% royalty**, Jolt physics (4.4+), text `.tscn` for Git and AI, `--headless` Docker CI | No C# web export, median web build ~31.4 MB, third-party console ports | **MIT, permanently 0%** | Steam, PC and mobile indie games, automated CI |
| **`unity6`** | **Mobile stores, ad and IAP SDKs, console certification and Asset Store**, mature URP and HDRP, Unity-MCP and CLI 1.0 | **Weak web fit** (20–40 MB+, serious iOS Safari OOM, disabled by default on CrazyGames iOS), headless license and seat tiers, left-handed axes | Revenue and seat tiers, runtime fee withdrawn | **Mobile monetization, consoles, teams** |
| **`unreal5`** | **Nanite, Lumen and World Partition**, MetaSounds, Gauntlet QA | Heavy C++ and binary `.uasset` slow solo AI iteration, experimental 50–568 MB web builds, left-handed 1 cm `+Z` up | 0% to $1M revenue, then **5% royalty** | Photorealistic AA or AAA on PC and console |

**Where Unity 6 fits**
- It leads for ① native iOS and Android stores, ② ad mediation, IAP and Firebase, ③ Switch, PS5 and Xbox certification, and ④ teams that rely on the Asset Store.
- It struggles with ① small web portal or mobile browser builds (20–40 MB+, iOS Safari OOM near 300 MB VRAM) and ② free open-source headless Docker CI for agents.

---

## Choice 2. Dimension and art style

Art style is the cost most people underestimate. Stylized and photorealistic 3D can differ by more than 10x in work.

| Option | Look | Stack | Strength | Risk | Solo and AI fit |
|---|---|---|---|---|---|
| **2D** | Pixel, vector, hand-drawn, top-down or side view | Phaser 4, PixiJS v8, Godot 4 (2D) | Fast production, small files, runs on weak devices | Limited spatial exploration. Many directions and actions multiply sprite work | ★★★★★ (fastest for few animation states) |
| **2.5D** | Isometric, HD-2D, 3D scenes with a fixed or narrow FOV | Three.js (narrow FOV or ortho), PixiJS v8, Godot 4 | 3D depth with clear 2D controls | Z-sorting and occlusion need design. Sprite sheets can drift between frames | ★★★★★ (strong value) |
| **Stylized 3D** *(recommended first)* | Low-poly, cel-shaded, Zelda, Roblox or indie look | Three.js WebGPU or WebGL, Godot 4, Roblox, Unity 6 | Mixes AI 3D and procedural work well, small files, 60 fps | Looks crude when palette or proportions fall apart | ★★★★★ (default for 3D) |
| **Realistic 3D** | Scanned PBR, detailed skin, hair and light | Unreal 5 (Nanite and Lumen), Unity 6 HDRP | Strong visual impact | Texture and mesh size, uncanny valley, very hard on web and mobile | ★★☆☆☆ (teams on PC or console) |

For animated 2D or 2.5D combat, compare a drawn sheet with one baked from a rigged 3D model. [Reference 03](./03-modeling-hybrid-pipeline.md) covers a developer who spent more than a month on drifting combat sprites, and another who automated 8-direction sheets in Blender.

---

## Choice 3. Modeling strategy

An internal review of 13 released web games found very few raw AI GLBs, and **9 of 13 used Blender cleanup**. The same crate came back at 1.46M triangles from Tripo and at 500K triangles in 16,939 unwelded pieces from Rodin. This was not independently reproduced.

MAGA treats all five strategies as supported options (`maga choices --topic modeling`).

| Strategy (`--modeling`) | Local GPU | API cost | Packing | Cleanup | Strength and caution | Choose it when |
|---|---|---|---|---|---|---|
| **`procedural`** | **None** | **Free** | Built from code and dimension JSON | Minimal (optional Meshopt and KTX2) | KB to a few MB, exact dimensions and colliders. Limited for organic characters | Terrain, buildings, interiors, low-poly, portals ≤5 MB |
| **`hybrid-openmodeling`** | **NVIDIA, at least 24 GB VRAM, tested on Linux** for the official Microsoft TRELLIS.2 repo. Lower-VRAM and other-OS ports are community work and need their own test | **Free** (local open weights) | **Built in** (TRELLIS.2 MIT, SkinTokens, automatic LOD, KTX2, Meshopt) | Automated batch pipeline, then human inspection | No API fee and an MIT model. Needs hardware and setup | You own a suitable GPU and need many assets (`--modeling hybrid` maps here) |
| **`hybrid-tripo`** | **None** (cloud API) | **Paid** (`TRIPO_API_KEY`) | Adapter (`adapters/tripo-meshy.md`) | **Required** (weld, decimate, LOD, xatlas, KTX2, Meshopt) | Fast and the most used in the internal review. Raw output can reach 1.46M triangles | You have no GPU and need organic props or drafts |
| **`hybrid-meshy`** | **None** (cloud API) | **Paid** (`MESHY_API_KEY`) | Adapter (`adapters/tripo-meshy.md`) | **Required** (weld, decimate, LOD, xatlas, KTX2, Meshopt) | Fast generation, texturing and auto-rigging. Check UVs, 4-bone skinning and LODs | You have no GPU and want quick rigging iterations |
| **`manual-store`** | **None** | **Free (CC0 / CC-BY / Fab Standard) to purchase price** | Manual or `gltf-transform` | Format conversion (USD/FBX→GLB), decimation, 4-bone and LOD checks per asset | Consistent art, topology and rigs without building 0-to-100 from scratch. Check attribution & engine locks | **NVIDIA SimReady** (OpenUSD CC-BY-4.0), **Epic Fab / Quixel Megascans** (Fab Standard multi-engine), **Poly Haven / ambientCG / Kenney / KayKit / Quaternius** (CC0), **Mixamo**, Blender |

- **Reuse before building 0-to-100 from scratch.** Pull vetted free libraries for generic props, PBR materials, HDRIs, locomotion rigs and SFX, and reserve custom or AI work for your game's signature 20% (hero silhouette, iconic props, world-grounded HUD). Check engine locks carefully: **Fab Standard License** (including Quixel Megascans and bi-weekly freebies) is multi-engine, whereas legacy first-party **Epic Content License** packs (*Paragon*, *Lyra*) are often Unreal-only and **Unity Companion License** (*Starter Assets*) is Unity-only. See the full catalog and 4-step cohesion checklist in [Reference 03, Section 2](./03-modeling-hybrid-pipeline.md#2-dont-build-0-to-100-from-scratch-reuse-free-official-and-open-libraries-first).

- **Match the asset role.** Static props suit AI candidates. Modular pieces and colliders suit procedural code. Hero characters need a proven rig and deformation tests. The full role matrix is in [Reference 03](./03-modeling-hybrid-pipeline.md).
- **Compatibility.** `--modeling hybrid` maps to `hybrid-openmodeling`, so older scripts keep working.
- **Raw output is blocked.** `maga lint --ship` requires `"postprocessed": true` for every shipped AI 3D mesh and raises **`RAW_AI_MESH_UNPROCESSED` (CRITICAL)** otherwise.
- **Multi-view input (`--multiview`).** For characters, landmarks and hero assets, collect `source_photos/`, generate four 90° views with `transparentBackground: true` (`front.png`, `left.png`, `right.png`, `back.png`) at one scale with even light and a neutral A-pose, then feed them to `openmodeling`, `tripo` or `meshy`. See `references/09-multiview-reference-pipeline.md` and `adapters/multiview-i2i.md`.

### What players and developers think of AI assets

Keep each survey separate. They use different people, dates and questions.

| Survey | Result |
|---|---|
| [GDC, 2025-01-21](https://gdconf.com/article/gdc-2025-state-of-the-game-industry-devs-weigh-in-on-layoffs-ai-and-more/), developers | 30% negative |
| [GDC, 2026-01-29](https://gdconf.com/article/gdc-2026-state-of-the-game-industry-reveals-impact-of-layoffs-generative-ai-and-more/), industry professionals | 52% negative |
| [GDC, November 2026](https://gdconf.com/state-of-the-game-industry-november-2026/), industry professionals | 55% negative, 40% use it at work |
| [Quantic Foundry, 2025-12-18](https://quanticfoundry.com/2025/12/18/gen-ai/), 1,799 opt-in gamers | 85% negative |
| [SurveyMonkey, 2026-11-19](https://www.surveymonkey.com/curiosity/ask-the-market-gamers-and-ai/), 885 US and UK gamers | About 4 in 10 less likely to play |
| [Bazzaz and Cooper, CHI PLAY 2026](https://hcirxiv.org/2026.pacm-chiplay.71/), 508,192 Steam reviews | Lower recommendation rates for disclosed AI games than for procedural-generation games. This is an association |

Opinion is split. Some players accept AI help in a fun, coherent game, and others reject any visible AI art. **Never promise that fun will prevent backlash.** Use human art direction for the capsule, key art and UI, and describe AI use honestly.

### License firewall

`maga lint` raises **CRITICAL** for these models in commercial projects.

| Blocked model | Reason | Alternative |
|---|---|---|
| **Tencent Hunyuan3D** (`2.0/2.1/2.5/3.0`) | The 2.0 and 2.1 licenses **exclude South Korea, the EU and the UK**, including outputs. Versions 2.5 and 3.0 stay blocked until their terms are verified | **Microsoft TRELLIS.2 (4B, MIT)** |
| **Roblox Cube 3D** (`v0.5`, `cubepart`) | **`CUBE3D Research-Only RAIL-MS`** covers academic and research use, so commercial bundling is not allowed | Procedural (`Manifold`, `bpy`), **TRELLIS.2 (MIT)**, or a commercial API |
| **FlashVDM-derived code inside TripoSG** | MIT at the root with possible Tencent terms inside `triposg/` | Blocked until audited. Use **TRELLIS.2 (MIT)** |

---

## Choice 4. World source (`--world-source`)

Run `maga choices --topic world` to compare these.

| Option | How it is built | Strength | Limit and required guard | Good for |
|---|---|---|---|---|
| **`fictional-handcrafted`** *(default)* | Hand-placed or template-based | Full control of pacing and sightlines, small bundle | Manual placement becomes expensive at city scale | Metroidvania, hub RPG, stage arcade, visual novel |
| **`fictional-pcg`** | WFC, BSP or Mission-Space Graph | Seeded replay, low map cost | Needs varied modules and a Mission-Space softlock check | Roguelike, dungeon crawler, endless survival |
| **`realworld-osm`** *(for real places)* | **OpenStreetMap with DEM or TerrainGrid** | Real roads, sidewalks, building footprints and POIs at 1:1 meters | Requires **matching 4 m heightfield diagonals**, `slopes.json` grading (`<=12%`), 13 cm sidewalk offset raycasts, 0 buildings in roadways, road bumps `<1cm` and Stage 5 streaming | Real neighborhoods, campuses, driving and delivery games (`koreauni-gta`) |

Details are in `references/10-realworld-osm-map-pipeline.md` and `adapters/realworld-osm.md`.

---

## Choice 5. Genre, core fun and map structure

### 5-A. Genre and topology

Choose the **space graph** and **mission graph** together. This prevents softlocks.

| Genre | Map topology | Narrative or progression | Scope | Profiles |
|---|---|---|---|---|
| **Open-world action (`open-world-action`)** | `open_world_landmark` (128 m chunks and sightline landmarks) | Two layers with Quest DAG, Facts DB and Rule DB | Large (chunks, streaming and fallbacks) | `threejs-webgpu`, `unreal5`, `unity6` |
| **Action RPG (`action-rpg`)** | `hub_and_spoke` (safe hub to dungeons and fields) | Quest DAG with Ink or Yarn Spinner dialogue | Medium to large | `godot4`, `unity6`, `threejs-webgpu` |
| **Metroidvania (`metroidvania`)** | `metroidvania` (ability-gated loops and shortcuts) | Ability-Gate DAG and environmental storytelling | Medium | `phaser4`, `defold`, `godot4` |
| **Roguelike (`roguelike`)** | `pcg_mission_space` (seeded rooms) | Seeded Run DAG and prioritized dialogue queue | Small to medium | `phaser4`, `defold`, `threejs-webgl`, `godot4`, `unity6` |
| **Survival (`survival`)** | `open_world_landmark` (resources, base and danger zones) | World State Facts and an AI storyteller | Medium to large | `threejs-webgpu`, `godot4`, `unity6` |
| **Simulation or tycoon (`simulation` / `tycoon`)** | `hub_and_spoke` (expanding economy zones) | Event Queue, unlock graph and systemic facts | Small to medium | `phaser4`, `cocos-creator`, `roblox`, `godot4` |
| **Visual novel (`visual-novel`)** | `hub_and_spoke` (scene graph and persistent facts) | Quest DAG, Ren'Py 8 (`.rpy`) and rollback-safe facts | Small to medium | **`renpy`** |
| **Social UGC (`battlegrounds` / `obby`)** | `open_world_landmark` (arena) or `linear` (obby) | Combat frame data IR, or checkpoint DAG with seasonal retention | Small to medium with built-in multiplayer | **`roblox`**, **`uefn`** |

### 5-B. Core fun (`--fun-mode`)

See `references/13-viral-fun-and-idea-to-playable.md` for the build recipe, [Reference 16](./16-science-of-fun-and-player-psychology.md) for the research, and `maga choices --topic fun` in the terminal.

- **`viral-mechanic`** suits short games built on one action, such as slicing, hiding or physics comedy.
  - **Formula.** `"You are X, you do Y with 1–2 inputs, and Z visibly changes when you make a mistake."`
  - **Build the toy first.** Write a pure 60 Hz `step(state, input)`, a greybox, one tactile primitive (2D or 3D cutting, surface painting, or weight and ragdoll springs), hitstop, one sound and a restart under 1 s. Add the result card, daily seed and URL ghost from `starter/src/runtime/viralLoop.ts`. Menus, story and finished 3D come later.
  - **Quest DAG not required.** Set `narrative/quest-graph.json` to `mode: "mechanics-only"`. Gate F checks `design/fun-spec.json` for a silent 10-second hook, escalation every 10–20 s, a retry within 2 s and a share line.
- **`narrative-quest`** suits visual novels (`renpy`), dialogue puzzles such as *D1AL-ogue* and story RPGs.
- **`hybrid`** combines a 30-second tactile loop with a longer Quest DAG or map. Use it for open worlds, action RPGs, metroidvanias and survival games.

---

## Choice 6. Physics, optimization, feel and guardrails

### 6-A. Physics

| Strategy | Implementation | Strength | Limit | Genres |
|---|---|---|---|---|
| **Light BVH (`light`)** | `three-mesh-bvh` with a custom capsule or AABB | Small, easy to debug, stable 60 fps on mobile | No complex vehicles, ragdolls or stacked bodies | Arcade, platformer, metroidvania, roguelike, portals |
| **Rigid body (`medium` / `heavy`)** | **Rapier3D WASM** in a Web Worker, **Jolt** (Godot 4.4+), **PhysX 5** (Unity), **Chaos** (UE5) | Realistic collision, vehicles, projectiles, destruction and character controllers | WASM size and memory. iOS disables JIT on `http://`, so use `https://` | Open world, FPS, survival, action RPG |
| **Server authority (`roblox`)** | Roblox Physics, `Workspace.AuthorityMode = Server` and spatial queries, never `.Touched` | Blocks speed, teleport and damage cheats, with prediction and rollback | Needs a clear line between client prediction and server checks | All Roblox multiplayer |

### 6-B. Guardrails included by default

`maga init --with-starter` includes the following.

1. **Fixed 60 Hz step (`FIXED_DT = 1/60`) with `dt <= 0.1s` clamp.** This prevents tunneling and speed spikes after a tab switch or frame drop.
2. **Coyote time (80–150 ms), input buffer (65–130 ms) and synchronized feedback.** Hitstop (35–150 ms), Trauma² shake and Web Audio with `latencyHint: 'interactive'`, resumed on the first user gesture.
3. **Three spatial guards (`kill_plane`, `boundary_wall`, `unstuck_rescue`).** The player returns to the last safe ground automatically or with `R`.
4. **State and economy safety.** `save_atomicity`, `input_debounce`, and lint checks for quest softlocks, cycles and essential NPCs.
5. **Five Roblox requirements.** `server_authority`, `datastore_session_lock` (ProfileStore), `process_receipt_idempotency`, `remote_rate_limit` and `streaming_enabled`.
6. **Optimization stage (`Stage 5`, `maga choices --topic optimization`).**
   - `128m` chunk streaming with velocity prediction (`1.6s` or `36m`) and atomic `Arrival` swaps, with 0 floating signs or windows
   - Shader compilation split to `3.5ms` per frame (`NEW_AT_ONCE=2`, queue `12`, persistent material cache)
   - GPU upload capped at `4MB` per frame, with `spare()` releasing CPU buffers (JS heap 3.3 GB → 1.5 GB in the reference project)
   - Two-tier crowds (pose-texture `InstancedMesh` in one draw call, rigged NPCs promoted at `28m` and demoted at `31m`), two prop LODs (`14–20m` and `85–135m`) and merged vehicle materials
   - A 200-frame zero-allocation gate and Playwright WebGPU and WebGL QA (`references/11-production-optimization-stage.md`)

---

## Choice 7. Audio, images and video

> Models and terms change quickly. Look up the **current model, open-source release and commercial terms** at run time. MAGA checks **license, revenue cap and technical quality** through Gates E and 5-A. See `references/09-multiview-reference-pipeline.md` and `references/12-audio-music-and-video-pipeline.md`.

### 7-A. Music, SFX and voice

- **`procedural-audio` (free).** The agent composes and synthesizes in code, then checks `LUFS`, `seam` and spectrogram PNGs. It suits small portal builds, adaptive music and fallbacks. Watch the AGPL-3.0 license if you embed the Strudel runtime.
- **`hybrid-varco` (NC AI VARCO Sound, paid).** Turns text, images or video into **separate tracks** for music, SFX and ambience, with engine plugins. Paid plans grant permanent commercial rights. The free tier is non-commercial.
- **`local-acestep` (free, local).** Current open music models such as **ACE-Step** (MIT), with procedural or VARCO SFX.
- **`cloud-audio-api` (no GPU).** Current models from **Suno** (paid plan music), **ElevenLabs** (SFX and voice), **Fish Audio** or **Grok TTS**. Do not ship output from free or non-commercial tiers.
- **`open-discovery`.** Search for current open music, SFX and TTS models, such as the Qwen-TTS, CosyVoice, Fish Audio open-weight and Kokoro families, and verify their licenses. **Pre-rendered dialogue (`.ogg`) lowers latency and cost.** If AI audio ships with the game, complete the store's pre-generated content disclosure.
- **`manual-daw-cc0`.** **Sonniss GDC** royalty-free bundles, Kenney, OpenGameArt and Freesound (filter strictly CC0/CC-BY, never CC-BY-NC), a DAW, FMOD or Wwise.

### 7-B. Images, video, cutscenes and trailers

- **Start from an image.** Real photos, approved concept art or game screenshots used as `i2i` or `i2v` input usually hold silhouette and color better than plain `t2i` or `t2v`. Check proportions, pivots, equipment and style on every frame.
- **Model families to look up at run time**
  - **Higgsfield** for style-consistent `i2i` and cinematic `i2v` camera moves
  - **ChatGPT images (current OpenAI model)** for native transparent PNG and multi-reference `i2i`
  - **Grok ImageGen (current xAI model)** for fast realistic or stylized `i2i` and `i2v`
  - **Google Flow and Nano Banana (current Google model)** for real textures, Korean text detail and `i2i` to `i2v`
  - **Chinese model families** such as **Seedream and Seedance**, **Kling**, **Qwen-Image**, **Hailuo and Vidu**
  - **Open models** such as the **FLUX**, **Qwen-Image** and **Wan** families, plus a current GitHub and Hugging Face search
- **Cutscenes and trailers.** Prefer **`in-engine-cinematic`** in the game, since it adds 0 MB. For a Steam trailer, use **`procedural-video`** (Remotion, 60 fps engine capture and FFmpeg H.264) with short **`ai-video-hybrid`** inserts. Never inline an MP4 in a 4–5 MB portal bundle.
- **Disclosure.** AI images, voices, meshes and video that players see or hear must match the store's current rules. See [Reference 03, Section 5](./03-modeling-hybrid-pipeline.md#5-store-disclosure).

---

## Next steps

Create and check the project after the choices are settled.

```bash
# 1. Check local tools
maga doctor

# 2. Compare only the topics that are still open
maga choices --topic web
maga choices --topic modeling
maga choices --topic world
maga choices --topic multiview
maga choices --topic optimization

# 3. See the recommended stack and its trade-offs
maga route --genre open-world-action --dimension 3d --target web --modeling hybrid-openmodeling --world-source realworld-osm --multiview

# 4. Create the design files, playable starter and runtime modules
maga init ./my-game --profile threejs-webgpu --name "Neon Courier" --genre open-world-action --modeling hybrid-openmodeling --world-source realworld-osm --multiview --with-starter

# 5. Lint the draft, then verify and lint the release build
maga lint --project ./my-game
maga verify --project ./my-game --ship
maga lint --project ./my-game --ship
```

A pass rejects known defects. A person still decides whether the game looks good and feels fun.
