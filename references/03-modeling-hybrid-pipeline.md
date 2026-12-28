# Reference 03 — Hybrid 3D Modeling Pipeline (Procedural vs AI 3D)

> Korean mirror: [03-modeling-hybrid-pipeline.ko.md](./03-modeling-hybrid-pipeline.ko.md)
>
> **Evidence labels.** **[Opened]** means the source page, paper or post was read. **[Abstract]** means only the abstract or index record was read. **[Internal]** means a project measurement that has not been independently reproduced. **[Default]** means a MAGA starting value or house rule.

MAGA (Make Any Game Advanced, formerly OpenGame) follows a **reuse-first, hybrid** asset rule: pull proven free/open libraries for generic props, materials, HDRIs and rigs instead of building everything 0-to-100 from scratch, start from procedural geometry for gameplay-critical architecture and colliders, upgrade selected signature assets with AI 3D or custom art, and block raw generator output from release. Run `maga choices --topic modeling` to compare the options in a terminal. The legacy command `opengame` still works.

---

## 1. Why hybrid

An internal review of 13 released web games whose authors disclosed their tools found Tripo in 9, Meshy in 6 and Rodin in 2, with overlap. Very few shipped a raw AI GLB, and **9 of the 13 went through Blender cleanup**. [Internal]

- **Same crate, four generators.** Tripo H3.1 produced **1.46M triangles**, Rodin **500K triangles in 16,939 unwelded pieces**, Hunyuan3D 40K and Meshy 26K. [Internal]
- **Breakage seen in practice.** Holes and gaps up to 4 cm, weapons that bend with a leg after auto-rigging, a Tripo attention pose that Mixamo rejected because it needs a wide A-pose, and white specks at distance caused by mipmap bleeding across tiny UV patches. [Internal]

MAGA therefore uses **a playable procedural base, asynchronous AI 3D upgrades and a strict cleanup gate**. Five modeling backends are supported.

| Backend (`--modeling`) | Default generator | Local GPU | API cost | Packing and cleanup | Adapter |
|---|---|---|---|---|---|
| `procedural` | `procedural` | None | Free | Built directly from code and dimension JSON | None |
| `hybrid-openmodeling` (`hybrid` maps here) | `openmodeling` (TRELLIS.2, MIT) | **NVIDIA, at least 24 GB VRAM, tested on Linux** for the official Microsoft repo | Free | Batch pipeline with SkinTokens, LOD, KTX2 and Meshopt | `adapters/openmodeling.md` |
| `hybrid-tripo` | `tripo` (Tripo API) | None | Paid (`TRIPO_API_KEY`) | Cleanup required (weld, decimate, LOD, xatlas, KTX2, Meshopt) | `adapters/tripo-meshy.md` |
| `hybrid-meshy` | `meshy` (Meshy API) | None | Paid (`MESHY_API_KEY`) | Cleanup required (weld, decimate, LOD, xatlas, KTX2, Meshopt) | `adapters/tripo-meshy.md` |
| `manual-store` | `manual` | None | Free (CC0 / CC-BY / Fab Standard) to purchase price | Imported (USD/FBX→GLB), decimated and packed with Blender or `gltf-transform` | None |

### TRELLIS.2 hardware

The official [microsoft/TRELLIS.2](https://github.com/microsoft/TRELLIS.2) README says the code is currently tested only on Linux and needs an NVIDIA GPU with at least 24 GB of memory. It was verified on A100 and H100 cards. [Opened]

Earlier versions of this guide said "RTX 16GB+". Treat that figure as unverified. Community ports may run with less VRAM or on other systems, and each port needs its own measurement before you rely on it. The requirement applies to running the official generator. A GLB that already exists can be cleaned and shipped from any machine.

The model and code are MIT licensed. Check the licenses of dependencies and the rights to your input images separately.

---

## 2. Don't build 0-to-100 from scratch: reuse free official and open libraries first

Do not spend hours modeling or AI-generating everyday crates, chairs, trees, pavement textures, HDRIs, walk cycles or Foley SFX from zero when vetted, commercial-safe libraries already exist. **Reuse and kitbash the 80% generic world**, and spend custom authoring or curated AI effort on the **20% signature identity** (hero silhouette, iconic props, world-grounded HUD and core mechanics).

### 2.1 Curated free and open asset libraries (verified 2025–2026)

Always confirm the live license page of each individual asset before shipping and record the URL, license, attribution text and tier in `assets/asset-manifest.json` (or `media/media-manifest.json`).

| Library | Best for | Format | License & engine freedom | Practical caveats |
|---|---|---|---|---|
| **[NVIDIA SimReady Central](https://huggingface.co/spaces/nvidia/simready-central) & [`nvidia/simready-assets`](https://huggingface.co/datasets/nvidia/simready-assets)** ([library index](https://huggingface.co/datasets/nvidia/simready-central-library)) | 2,000+ everyday, kitchen, tool, warehouse, robotics, OEM and data-center 3D objects with pre-built `USDPhysics` (mass, collision, friction, joints, PBR/MDL) | OpenUSD (`.usd`, `.usda`) | **CC-BY-4.0** (free, ungated, commercial OK with attribution; any engine) | Full dataset is hundreds of GB — search via USD Search and download only needed folders. Import USD in Blender → export GLB/FBX. Decimate and build LODs on heavy industrial meshes for web/mobile. |
| **NVIDIA Omniverse USD Packs & ORCA** | 250GB+ Omniverse sample USD packs; ORCA reference scenes (e.g., *Amazon Lumberyard Bistro* interior/street) | OpenUSD / FBX / OBJ | *Bistro* is **CC-BY-4.0**; check each pack/scene individually | **Not all ORCA scenes share one license** — verify each scene's terms before commercial use (some research scenes are NC/non-commercial). |
| **[Epic Games Fab](https://www.fab.com/) — Quixel Megascans & Bi-Weekly Freebies** | Entire **Quixel Megascans** library (~23,000 photoscanned 3D assets, surfaces, decals, Megaplants, free indefinitely on Fab) + **Bi-Weekly Limited-Time Freebies** (claim within 2 weeks, keep forever) + permanent free catalog | FBX, glTF/GLB, USD, Unreal/Unity | **Fab Standard License** — **multi-engine commercial use** (Unreal, Unity, Godot, Blender, Three.js; Personal tier <$100k gross commercial revenue/12mo, Professional tier >$100k; no standalone resale of raw files) | **Check for legacy engine locks:** older first-party Epic packs (*Paragon*, *Infinity Blade*, *Lyra*, *MetaHumans*) under the **Epic Content License** often carry **"Unreal Engine only"** restrictions. Check the listing's License sidebar before exporting to non-UE engines. |
| **[Poly Haven](https://polyhaven.com/) & [ambientCG](https://ambientcg.com/)** | Photoreal HDRIs (for `PMREMGenerator` / IBL lighting), PBR texture sets and curated 3D props | EXR/HDR, PNG/JPG PBR, glTF/Blend | **CC0 (Public Domain)** — commercial OK, no attribution required, any engine | Downscale 4K–8K textures to 512–2048 px and transcode to KTX2/WebP for web/mobile VRAM budgets. |
| **[Kenney](https://kenney.nl/), [KayKit](https://kaykit.itch.io/), [Quaternius](https://quaternius.com/) & [Poly Pizza](https://poly.pizza/)** | Stylized low-poly modular kits, characters, monsters, nature packs, 2D sprites, UI kits and audio | GLB/glTF, FBX, OBJ, PNG, OGG | **CC0** (Poly Pizza mixes **CC0** and **CC-BY** — check per model) | Best first stop for ≤5 MB web portals and rapid greybox-to-stylized upgrades. Keep one kit family per scene or unify shaders/palette. |
| **[Smithsonian Open Access 3D](https://3d.si.edu/)** | Real museum artifacts, sculptures and historical scans | GLB/glTF, OBJ | **CC0** — commercial OK, any engine | Raw museum scans are dense; decimate, re-pack UVs and generate LODs before real-time use. |
| **[Adobe Mixamo](https://www.mixamo.com/)** | Free humanoid auto-rigging and mocap animation library (free Adobe ID, no Creative Cloud required) | FBX | **Free royalty-free commercial** (attribution optional; any engine) | **Bipedal humanoids only.** Must be compiled/cooked inside the shipped game — no standalone `.fbx`/rig redistribution, no marketplace resale, no AI training. |
| **Engine-ecosystem libraries** (**Godot Asset Library**, **Unity Asset Store Free**, **Unreal Learning Samples**) | Engine-native controllers, shaders, environment kits and starter scenes | Engine native / GLB / FBX | **Godot Asset Library:** mostly MIT/CC0/Apache (portable). **Unity/Unreal first-party:** check engine lock! | **Never port engine-locked packs across engines:** Unity's **Unity Companion License (UCL)** (e.g., *Starter Assets*, official Unity samples) forbids non-Unity use; Epic's **Epic Content License** restricts flagged packs to Unreal Engine only. |
| **Free commercial audio packs** ([Reference 12](./12-audio-music-and-video-pipeline.md)) | **Sonniss GDC Game Audio Bundles** (yearly royalty-free SFX libraries), **Kenney Audio**, **OpenGameArt**, **Freesound** | WAV / OGG | Sonniss: **royalty-free commercial** (no attribution). Kenney: **CC0**. Freesound/OGA: filter strictly **CC0** or **CC-BY** | **Reject CC-BY-NC and Sampling+** on Freesound/OGA for commercial projects. Transcode WAV to OGG/M4A and normalize LUFS (Gate E). |

### 2.2 Four-step import and unification checklist (avoid the "asset flip" look)

Dropping raw downloads from different libraries straight into a scene causes mismatched scale, blown frame budgets and clashing art styles. Pass every external asset through four steps:

1. **Verify license, tier and engine lock.** Record source URL, license, attribution requirement (`CC-BY-4.0` → add to `NOTICE.md` and credits) and revenue tier (e.g., Fab Standard Personal vs Professional) in `assets/asset-manifest.json`. Reject `CC-BY-NC` and engine-locked assets used outside their allowed engine.
2. **Convert format and normalize transforms.** Open `.usd`/`.usda` (NVIDIA SimReady) or `.fbx` in Blender, align to **1 unit = 1 meter**, match the target engine up-axis (`+Y` for glTF/Three.js/Godot/Unity, `+Z` for Unreal), set the pivot at the object's base/feet, and export `.glb` (or engine-native).
3. **Fit profile budgets.** High-detail scans (Megascans, SimReady industrial gear, Smithsonian) often ship at 50k–1M+ triangles and 4K–8K maps. Decimate to your profile cap (web prop 500–3,000 tris), build LODs, pack textures to KTX2/WebP, compress with `gltf-transform` + Meshopt, and instance repeated props (`InstancedMesh` / `MultiMesh`).
4. **Unify lighting, texel density and palette.** Inspect every imported prop side by side under your game's single style anchor, environment light (`PMREMGenerator`) and tone mapper (`NeutralToneMapping`). Grade albedo/roughness or repaint mismatched PBR maps so assets from different libraries read as one cohesive world.

---

## 3. Route each asset by its role

| Asset role | Start with | Main stack | Main risk | Human check |
|---|---|---|---|---|
| **Static background props, foliage, sculptures** | **Free curated library first** (NVIDIA SimReady, Fab/Megascans, Kenney/KayKit/Quaternius, Poly Haven), or AI 3D candidates when bespoke | Library import + Blender/`gltf-transform` cleanup, or TRELLIS.2 / Tripo / Meshy, with instancing | Excess triangles, mismatched styles/materials, baked lighting, missed CC-BY credit | Side by side with approved assets under game lighting |
| **PBR materials, decals and sky/IBL lighting** | **Free CC0 / Fab library first** (Poly Haven, ambientCG, Quixel Megascans) | `PMREMGenerator` IBL, KTX2/WebP compressed PBR sets | Oversized 4K–8K textures blowing mobile/web VRAM | Check texel density and value contrast in grayscale |
| **Architecture, modular kits, roads, machine parts, colliders** | **Procedural code** or modular CC0/Fab kits | `elalish/manifold` (Apache-2.0, watertight CSG), `gkjohnson/three-bvh-csg` (MIT), Blender `bpy` built from dimension JSON, Kenney/KayKit modular packs | Wrong dimensions, seams or pivots | Snap grid, collision walk, socket alignment |
| **Hero characters, bosses, animated creatures** | A proven rigged base (**Mixamo** / Quaternius / KayKit / custom rig), with AI drafts only as concept or cleaned input | Manual or scripted rig, shared skeleton, deformation tests | Hands, faces, weapons and joints break when they move | Every shipped action from the play camera |
| **Weapons, vehicles and furniture with moving parts** | **NVIDIA SimReady** (pre-built joints/colliders) or procedural frame with part-separated AI | OpenUSD→Blender→GLB, **PartCrafter** (`arXiv:2506.05573`), **PartPacker** (`NVlabs/PartPacker`, NeurIPS 2025), **KaiNinja** (2026) | Hinges and sockets do not line up; heavy industrial poly counts | Full range of motion and profile poly budget |
| **Fixed-view 2D illustration** | Hand-drawn art, CC0 sprite/UI base (Kenney) or reference-based `i2i` | Single style anchor, see [Reference 17](./17-prototype-to-studio-quality-up-playbook.md) | Style and proportion drift | Contact sheet of every state |
| **Multi-direction 2D or 2.5D animation** | Compare drawn sprites with a sheet baked from a rigged 3D model (e.g., Mixamo/Quaternius + Blender) | Blender Python and a locked camera | Frame count, weapon placement, shadows | Every direction and action at play size |
| **Realistic environments** | **Quixel Megascans / Fab / NVIDIA SimReady** first; custom photogrammetry only for unique real locations | Fab Standard License, OpenUSD packs, RealityScan | Engine-lock terms (Epic Content License), occlusion, VRAM blowup | License check + coverage and budget report before import |

**Compare the full cost of reaching a usable in-game asset.** Generation is the short part. Selection, retopology, UVs, rigging and review often take longer.

*Shape-as-code papers.* **Procedura** (arXiv Aug 2026, parametric assemblies built from mates), **MeshCoder** (arXiv Aug 2025, point cloud to editable `bpy`), and **Visual-to-Executable Procedural Reconstruction of Buildings** (arXiv Nov 2026, image to CGA building programs).
*Native artistic mesh papers.* **FastMesh** (3DV 2026), **TaoFlowForge** (arXiv Sep 2026), **LATO.2** (2026).

---

## 4. What developers and players say (2025–2026)

### 4.1 Surveys

Each row has its own date, sample and question. **Never merge these rows into one trend or one average.**

| Source and date | Who answered | Result |
|---|---|---|
| [GDC, 2025-01-21](https://gdconf.com/article/gdc-2025-state-of-the-game-industry-devs-weigh-in-on-layoffs-ai-and-more/) [Opened] | More than 3,000 game developers | 30% said generative AI has a negative impact on the industry. 36% used it personally and 52% worked at companies that had implemented it. |
| [GDC, 2026-01-29](https://gdconf.com/article/gdc-2026-state-of-the-game-industry-reveals-impact-of-layoffs-generative-ai-and-more/) [Opened] | More than 2,300 game industry professionals | 52% negative and 7% positive. 36% used it at work. Visual and technical artists were 64% negative. |
| [GDC, November 2026](https://gdconf.com/state-of-the-game-industry-november-2026/) [Opened] | Game industry professionals | 55% negative, 35% mixed and 8% positive. 40% use it as part of their job. Respondents saw value in repetitive tasks and early work, with large opposition to creative or player-facing use. |
| [Quantic Foundry, 2025-12-18](https://quanticfoundry.com/2025/12/18/gen-ai/) [Opened] | 1,799 gamers, opt-in, weighted toward core PC and console players | 85% negative, with 63% choosing the most negative option. Art, music and narrative drew the strongest reaction. |
| [SurveyMonkey, 2026-11-19](https://www.surveymonkey.com/curiosity/ask-the-market-gamers-and-ai/) [Opened] | 885 adult gamers, 573 in the US and 312 in the UK | About 4 in 10 said AI would make them less likely to play. 51% had noticed AI in games in the past year. |
| [Bazzaz and Cooper, CHI PLAY 2026](https://hcirxiv.org/2026.pacm-chiplay.71/) [Abstract] | 508,192 English Steam reviews | Games that disclosed generative AI had lower recommendation rates than procedural-generation games. A thematic analysis of 600 reviews found that players read AI use as low developer investment. |

**How to read them**
- The GDC surveys cover people who make games. The others cover players.
- The November 2026 GDC page compares its 55% with an earlier 54%, while the January 2026 article reports 52%. The published baselines differ, so do not draw a line through them.
- The Steam study is observational. It does not show that disclosure itself lowers recommendations.
- None of these sources measures lost sales.

### 4.2 Developer reports

These are individual accounts, several from an AI game jam. They show what can go wrong. They do not give failure rates.

| Report | What happened | Practical lesson |
|---|---|---|
| [Moonlit Rocket, 2026-11-13](https://moonlitrocket.itch.io/mai-falls-up/devlog/1776329/how-i-built-mai-falls-up-with-ai-glass-box-dev-log) [Opened] | Reducing a **1.5M-triangle** Meshy character left too few triangles in the hands, and the fingers became flat spikes. The author repaired the hands, then kept the full-resolution model and copied skin weights from a lighter rig. | Protect hands and faces during decimation. Budget the final mesh, since this workaround would exceed MAGA web limits. |
| [@terrylinooo, 2026-12-27 UTC](https://x.com/terrylinooo/status/2137209931111788833) [Opened] | A Tripo head arrived at 25 MB with 4K PBR maps, too heavy for a mobile RPG. Decimation damaged the material, jaw and ears. The author dropped the PBR maps, kept the clay geometry and hand-painted a matte palette. | Budget time to repaint. Generated PBR may not survive reduction. |
| [SHANKHARAJ DATTA, 2026-11-16](https://shankharaj-datta.itch.io/scavenger/devlog/1781026/glass-box-devlog-the-exact-ai-toolkit-behind-scavenger) [Opened] | Combined 2D sprites with Tripo environment pieces. Meshy and Rodin tests were cut because they broke the gothic look. | Reject a good mesh that belongs to another game. |
| [RealmsBuilder, 2026-12-13](https://realmsbuilder.itch.io/hunter-guild-master/devlog/1858953/how-i-spent-over-a-month-fighting-2d-sprites-before-figuring-out-i-could-fully-do-the-game-in-3d) [Opened] | Spent more than a month on 2D combat sprites with drifting proportions, weapon placement and shadows, then moved to real-time 3D characters on painted ground. | 2D is not automatically easier once directions, actions and equipment multiply. |
| [podule-games, 2026-10-23](https://podule-games.itch.io/for-the-common-wealth/devlog/1741435/animating-in-25d) [Opened] | A Blender Python script applies Mixamo animation, sets the game's isometric camera and renders every frame from **8 directions** into one sheet. | A practical route to consistent 2.5D animation. |
| [RealityScan and CD PROJEKT RED, 2025-07-16](https://www.realityscan.com/spotlights/how-cd-projekt-red-used-realityscan-to-create-the-witcher-4-unreal-engine-5-tech-demo) [Opened] | Real forest scans had uneven lighting, occlusion and clutter. Quality analysis found missing coverage before Unreal import. | Photogrammetry still needs scan QA. This was an AAA tech demo. |
| [r/godot, undated](https://www.reddit.com/r/godot/comments/1t0ql5d/) [Opened] | Hundreds of separate trees and bushes raised draw calls, so the developer wrote a tool that converts them to `MultiMesh`. | Instance repeated props from any source. |

### 4.3 Split sentiment

Some players accept AI assistance when the game is fun and coherent. Others object to it in any visible art, interface, voice or store image. Both views appear in the same Steam discussions, such as [this thread](https://steamcommunity.com/app/3393280/discussions/0/562541634873735218/). [Opened]

- **Never promise that a fun game avoids backlash.** No source supports that claim.
- Give the store capsule, key art and visible UI human art direction and a final human review. Several players said a cheap-looking capsule stopped them from looking further.
- Describe AI use accurately and specifically. Suspected concealment creates a separate trust problem.
- Do not accuse a game of using AI from its appearance. Human-made art has been mistaken for AI output.

---

## 5. Store disclosure

**Hiding AI use is not an option in MAGA projects.** Never recommend a technique because it avoids disclosure. Check the live policy before each submission.

| Store | What the official page asks for |
|---|---|
| **Steam** ([Content Survey](https://partner.steamgames.com/doc/gettingstarted/contentsurvey)) [Opened] | Covers AI content that ships with the game and is consumed by players, including artwork, sound, narrative and localization. **Pre-generated** content is made with AI tools during development. **Live-generated** content is created while the game runs, and you must also describe the guardrails that prevent illegal output. Efficiency gains from AI-powered development tools are not the focus of this section. |
| **itch.io** ([Quality Guidelines](https://itch.io/docs/creators/quality-guidelines)) [Opened] | Asks creators to tag projects that contain generative AI material in the AI Disclosure section. Mass-produced AI pages may be treated as spam and removed from browse and search. Enforcement is strict for game asset, soundtrack, physical game, comic and book pages, where a missing tag may lead to delisting. Self-contained algorithms such as procedural level generation do not need AI disclosure. |

Pre-rendering an AI voice, image or mesh lowers latency and cost. It still counts as pre-generated content on Steam. An edited AI asset also remains subject to disclosure on itch.io.

Record these items for every AI-assisted asset.
- [ ] Generator, version, date, license and input image rights
- [ ] Whether the asset is visible or audible to players
- [ ] What a person changed and who approved it
- [ ] Store disclosure text that matches the shipped build

---

## 6. Model licenses and the license firewall

| Model | Repository or paper | Characteristics | License and **MAGA policy** |
|---|---|---|---|
| **Microsoft TRELLIS.2 (4B)** | `microsoft/TRELLIS.2` | O-Voxel with a 4B DiT, open surfaces such as cloth and leaves, internal structure, full PBR from $512^3$ to $1536^3$ | **MIT with no regional exclusion**. **Default commercial choice (ALLOW)**. Official hardware requirement in Section 1. |
| **Tencent Hunyuan3D 2.0 and 2.1** | [2.0 license](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/main/LICENSE), [2.1 license](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1/blob/main/LICENSE) (`2501.12202`, `2506.15442`) | DiT with Paint, strong on hard surfaces | Both licenses exclude **South Korea, the EU and the UK**, and §5(c) extends the territory limit to outputs. [Opened] **CRITICAL automatic block (BLOCK)** |
| **Tencent Hunyuan3D 2.5 and 3.0** | `2506.16504` | LATTICE 10B | Terms for these versions were not re-read in the v1.4.0 review. **Kept on the block list** until someone verifies them. |
| **VAST-AI TripoSG** | `VAST-AI-Research/TripoSG` | Rectified Flow with an SDF, normal and Eikonal VAE | MIT at the root, with **Tencent terms mixed into FlashVDM-derived code in `triposg/`**. Blocked until audited. |
| **Roblox Cube 3D (`v0.5`, `cubepart`)** | `Roblox/cube` (`2503.15475`) | Bounding-box conditioning and submesh splitting | **`CUBE3D Research-Only RAIL-MS`**, for academic and research use. **Commercial bundling and release blocked (BLOCK)** |
| **Step1X-3D and Direct3D-S2** | `stepfun-ai/Step1X-3D` (`2505.07747`), `DreamTechAI/Direct3D-S2` (`2505.17412`) | SD-XL texture LoRA transfer, $1024^3$ SSA sparse SDF | Check the weight license before use. |

---

## 7. Required cleanup and automatic rejection

Every AI 3D GLB passes these seven steps before it enters the engine. The pipeline uses `pack_npcs.mjs` and the MAGA linter.

1. **Weld and check topology.** Merge unwelded vertices. Reject non-manifold edges, degenerate triangles and negative determinants (`det < 0`) on closed objects and colliders. Leaves and cloth may be intentionally open.
2. **Decimate and build LODs.** Stay inside the profile budget. Web props use 500–3,000 triangles, web heroes 8,000–25,000, and a Roblox MeshPart has a hard cap of 20,000. The `koreauni-gta` reference uses three LODs (`20k / 12k / 4.5k`). The two visible LODs preserve UV borders, and only the shadow LOD ignores them. Protect face and hand vertex groups.
3. **Pack UVs.** Use `xatlas` (`jpcy/xatlas`, MIT) for zero overlap, the `[0,1]` range and padding. For tiny Tripo patches, blend toward a flat vertex color or rebake the atlas to stop mipmap bleeding.
4. **Cap materials and draw calls.** Use **1–2** materials or draw calls per asset, ideally one material with compressed textures. Instance repeated props.
5. **Normalize the rig.** Use a wide A-pose, align height, origin and forward axis, validate the shared 52-bone skeleton and limit skinning to **4 bones per vertex** (`Limit Total = 4`, then `Normalize All`). Play every shipped action and inspect hands, face, weapons and joints.
6. **Compress.** Use `donmccurdy/glTF-Transform`, `zeux/meshoptimizer` (`EXT_meshopt_compression`) and KTX2.
7. **Load the fallback first.** Make the game playable with a procedural mesh and collider, then swap in the AI GLB after height and ground alignment (`fitAndGroundClone`).

### Release rule in v1.4.0

`maga lint --ship` requires `"postprocessed": true` for **every shipped AI 3D mesh**, including Tripo, Meshy, TRELLIS, Rodin, Hyper3D and OpenModeling output. A missing or false value raises **`RAW_AI_MESH_UNPROCESSED` (CRITICAL)**. Hunyuan3D stays blocked by its license rule.

Set the flag only after the cleanup has run and someone has inspected the result. A new project records `"pending"` for a planned mesh (`AI_MESH_POSTPROCESS_PENDING`), and that value never passes `--ship`. The flag is a declaration, so keep the triangle count, LOD levels and test images beside it. `ASSET_AI_FALLBACK_MISSING` reports an AI asset with no `fallbackProcedural`.

See `adapters/tripo-meshy.md` for the command sequence.

---

## 8. Limits of this evidence

- Game jam devlogs and voluntary posts are not a representative sample.
- The review found no reliable figure for how many commercial AA or AAA games ship generated meshes.
- **NOT RUN:** side-by-side generator tests, GLB analysis and GPU benchmarks for this update.
- The 13-game review and the crate comparison are internal measurements that this survey did not reproduce.
