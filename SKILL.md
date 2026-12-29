---
name: maga
description: Build, debug and polish games across 11 target profiles. Use for playable prototypes, game feel, asset and license checks, engine budgets, or browser playtests before release.
---

# MAGA — Make Any Game Advanced

Use `maga` on PATH or `bin/maga` in this skill. The legacy command is `opengame`. [Korean guide](SKILL.ko.md).

## Fast path

**Name it before you build it.** If a request describes a feeling or symptom ("the jump feels unfair"), find the game-dev term for it. If you aren't sure, search the web for what developers of this engine call it. Skip techniques this game is too small to need. Then show one line, `their words → term → how you'll check it`, and build.

1. **Existing game** — Read `opengame.json` and `design/design-direction.md`, reproduce the issue and lint. Patch in place using guide 15. Never reinitialize.
2. **Clear idea** — State assumptions briefly and build one playable loop now. Skip the interview. Default to Phaser for 2D web or Three.js WebGL for 3D web.
3. **Open brief** — Offer `maga choices` only if useful. Ask about unresolved decisions that change the build. Never require answers to all seven axes.
4. For an arcade slice, show one action, a visible consequence, rising pressure and instant retry. Test the loop before adding content.

## Example CLI flow

```bash
maga doctor
maga route --genre arcade --dimension 3d --target web-portal --fun-mode viral-mechanic
maga init ./game --profile threejs-webgl --genre arcade --dimension 3d --fun-mode viral-mechanic --with-starter
cd game
maga recipe game-feel
maga lint --project .
(cd starter && npm install && npm run build)
maga verify --project . --ship
```

Use the profile recommended by `route`. Complete the design files and implement the game before the release check. A new scaffold is a draft.

## Full production workflow

1. **Scope.** Read the selected `profiles/*.json`. Record the first 30 seconds, controls, failure, recovery and target budgets in `bible/game-bible.md`. Choose mechanics, quests or both. Load only the guides needed below.
2. **Assets and media (A, E).** Don't build generic assets 0-to-100 from scratch: reuse free, commercial-safe libraries (NVIDIA SimReady OpenUSD, Epic Fab / Quixel Megascans, Poly Haven, Kenney/KayKit/Quaternius, Mixamo, Sonniss) for props, materials, rigs and SFX, then unify scale, budgets and style (guide 03). Record sources, generators, licenses and sizes in the asset and media manifests, and check rights and engine locks for the intended use. Postprocess every AI 3D mesh, inspect topology, UVs and LODs, then record `postprocessed: true`. Keep primitive assemblies for greyboxing.
3. **World and progression (B, C, D).** Check units, axes, spawn, collision seams, recovery, save safety and server authority where applicable. Walk each quest branch to a reachable outcome. Fix crashes, blockers and major visual defects before expanding content.
4. **Feel and art (F, G).** Tune input timing, feedback and escalation in play. Make hazards readable without color. Match HUD and controls to the world, e.g. show results on a ticket. Check silhouettes, contrast and touch targets on a phone.
5. **Performance (Gate 5).** Check applicable multi-view references, terrain data, streaming and frame budgets. Measure on target hardware.
6. **Release.** Run `maga lint --project . --ship` for every target. For web, rebuild and run `maga verify --project . --ship` first. It drives an active play-loop in Chrome or Edge over CDP, checks the game canvas and runtime errors, writes hash-bound evidence in `qa/visual-report.json` and runs ship lint. Node 22+ and a local browser are required. Report exit 3 as `NOT_RUN`. Use engine-native tests on other targets.

**A PASS only clears the tested checks.** Lint and verify reject known build failures and low-quality shortcuts. A human must still judge the visuals and fun. Never self-approve. For 3D humanoids, bind human approval to the contact-sheet hash in `qa/visual-signoff.json`. Report what ran, remaining defects and pending reviews.

## Guides on demand

| # | Open when you need to |
|---|---|
| 00 | [Choose only what affects the next build](references/00-user-decision-guide.md) |
| 01 | [Pick an engine and profile](references/01-engine-and-framework-router.md) |
| 02 | [Budget for OS and GPU differences](references/02-three-os-and-webgpu-optimization.md) |
| 03 | **[Reuse-first asset libraries, hybrid modeling and the 2025–2026 survey](references/03-modeling-hybrid-pipeline.md)** |
| 04 | [Align units, geometry and collision](references/04-coordinates-geometry-and-physics.md) |
| 05 | [Tune rigs, input and game feel](references/05-rigging-interaction-and-gamefeel.md) |
| 06 | [Connect quests to reachable places](references/06-narrative-quests-and-map-topology.md) |
| 07 | [Reproduce edge cases and automate QA](references/07-edge-cases-and-automated-qa.md) |
| 08 | [Plan Roblox authority and budgets](references/08-roblox-ecosystem-profile.md) |
| 09 | [Prepare consistent multi-view art](references/09-multiview-reference-pipeline.md) |
| 10 | [Build terrain from OpenStreetMap](references/10-realworld-osm-map-pipeline.md) |
| 11 | [Stream assets and measure frame time](references/11-production-optimization-stage.md) |
| 12 | [Source audio, music and video](references/12-audio-music-and-video-pipeline.md) |
| 13 | [Turn one verb into a replayable loop](references/13-viral-fun-and-idea-to-playable.md) |
| 14 | **[Direct game art, HUD and UI](references/14-game-art-and-ui-direction.md)** |
| 15 | [Patch defects and preserve world integrity](references/15-patch-polish-and-world-integrity.md) |
| 16 | **[Science of fun and player psychology](references/16-science-of-fun-and-player-psychology.md)** |
| 17 | **[Polish a prototype to studio quality](references/17-prototype-to-studio-quality-up-playbook.md)** |
