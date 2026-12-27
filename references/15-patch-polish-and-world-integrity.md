# Reference 15 — Patch Governance, Polish and World Integrity

> Korean mirror: [15-patch-polish-and-world-integrity.ko.md](./15-patch-polish-and-world-integrity.ko.md)
>
> **Purpose.** After a game first becomes playable, "make it better" patches often add decoration while core defects remain, such as mismatched heights, stuck spots, awkward running and broken faces. This guide prevents that pattern. The heavier rules apply to **repeated patches (`design/patch-spec.json`), real places (`realworld-osm`), landmarks and 3D humanoids**. One-session arcade games such as `cheese-dash`, `push-it-cat` and `dont-nod-off` do not need that paperwork. They still need active play verification and an honest human sign-off status (Section 4).

---

## 1. Fix defects before adding content (MAGA house policy)

> **Source note.** Commercial studios often ship content and fixes together, as in CDPR 1.5 and 1.6 or Rockstar title updates. MAGA's rule is a **house policy** informed by *Rainbow Six Siege* Operation Health (three months of fixes and a delayed season), *No Man's Sky* (seven stability patches in the six weeks before Foundation), the BBC beta and RC gate (0 P1 defects), Rare (only green builds submitted) and Paweł Sasko's *The Witcher 3* map-marker lesson about not filling space only because it looks empty.

### 1.1 Declare one type per patch (`design/patch-spec.json`)
- Each patch declares **exactly one of six `patchType` values** (`PATCH_TYPE_INVALID`).
  - `HOTFIX` restores crashes, damaged saves and blocked progress (P0)
  - `STABILITY` fixes height, stuck spots, collision, physics, memory and performance (P0 and P1)
  - `POLISH` improves running, controls, faces, camera, lighting and UI readability (P1 and P2)
  - `SUBTRACT` removes needless decoration, duplicate systems and orphan assets
  - `REWORK` redesigns the core loop, generator or data schema
  - `CONTENT` adds story, missions, quests, or places and objects with real evidence
- When requests are mixed, **ship the defect patch first and the content patch second**.

### 1.2 P0 and P1 lock (`PATCH_SPRAWL_BLOCKED`)
- **Severity**
  - **P0.** Crash, lost save, cannot start or finish, falling out of the map or permanent stuck state
  - **P1.** Blocked progress, a height cliff at a door or terrain edge, hidden player or landmark, missing or misplaced real landmark, visibly broken face or running
  - **P2.** Noticeable with a workaround
  - **P3.** Minor decoration or beauty
- **Lock.** While `openP0Count > 0` or `openP1Count > 0`, **`patchType == "CONTENT"` and `addedDecorativeProps > 0` are blocked**. You may still repair, replace or delete broken assets.
- **Do not create work to keep machines busy.** In `koreauni-gta`, assigning decoration to idle workers and GPUs produced hundreds of commits while P0 and P1 height and collision defects stayed open. **With P0 or P1 open, assign idle workers to fixes and reproduction tests, or stop.**
- **Do not manipulate the count.** Never defer a bug to reach zero. Report every deferred defect.

### 1.3 Useful growth and decoration spam
- **"Make it better" does not authorize more props or features.**
- New `CONTENT` needs at least one of these reasons. It must also be completable at the current quality level and must not duplicate an existing feature.
  1. **Story, choice or consequence.** Missions that deepen characters, branches or life in the world
  2. **Core fantasy.** An interaction that strengthens the central loop
  3. **Observed player need.** A gap found in real playtests, such as the metro in *Cyberpunk 2077*
- **"The map looks empty" does not justify props.** Consider **fixing, separating, simplifying or removing (`SUBTRACT`)** first. Sean Murray's lesson applies here. Players are usually right that something is wrong, and developers still need to design the solution.

### 1.4 Evidence for real-world props (`WORLD_PROP_UNSOURCED`)
In `worldSource == "realworld-osm"` projects, every prop placement in `world/world-spec.json` `props[]` or a code placement table declares a `sourceGrade`.
- `verified` is confirmed by photos, maps or field measurement (`sourceEvidence` with URL or filename, date and coordinates)
- `inferred` is functional street furniture that reasonably follows from the road, sidewalk or campus standard, such as street lights, signals and signs. Record the placement rule and removal condition
- `invented` does not exist at the real place. **It is forbidden in `realworld-osm` unless explicitly approved as a required quest or story prop (`WORLD_PROP_UNSOURCED`)**
- **Leave the space empty when evidence is missing.** Never fill it with generic decoration such as an unsourced gacha machine, sundial or bell tower.
- Use procedural placement only for rule-based groups such as traffic, street trees and roadside sets above 50–100 instances. Place landmarks by hand and apply road, sidewalk, water and doorway exclusion masks.

---

## 2. One vertical datum and generated files

### 2.1 Datum and bake order
- All heights use one datum, `Y = height - siteDatum`.
- **Fixed bake order** (following the layer order in *Ghost Recon Wildlands*, GDC 2017)
  ```text
  1. bare-earth DEM
  2. road stamp (cut, fill and grading)
  3. building pad
  4. terrain holes (basements and interior openings)
  5. meshes + physics colliders (terrain, landmarks, collision)
  6. props (raycast onto the final surface)
  ```
- **One owner per ground cell.** Only one layer owns the final height. When terrain, a plaza or a road changes, **rerun entrance, floor and collision audits for every landmark in that area and its 15 m approach**. After plaza terrain dropped in commit `9b7ecb9b`, the SK Future Hall origin stayed at 6.7 m and created a 3.28 m cliff.
- **Set the floor from the entrance.** For a landmark on a slope, derive the first floor (`finishedFloorY`) from **the pedestrian surface outside the main entrance (`primary-entrance-pedestrian-surface`)**, and do not use the highest point of the site. Connect secondary entrances with stairs (tread ≥279 mm, riser 102–178 mm) or a ramp.

### 2.2 Height tolerance (`WORLD_VERTICAL_DATUM_MISMATCH`, `COLLISION_SEAM_UNVERIFIED`)
- At every `landmarks[]` entrance
  - **Visual threshold and physical floor.** `|visualDoorY - physicsFloorY| <= 0.03m` (3 cm, with 13 mm recommended from ADA thresholds)
  - **Collision mesh and terrain or sidewalk grid.** `|collisionMeshY - terrainGridY| <= 0.05m` (5 cm, with 2 cm recommended for walking)
  - **Road to sidewalk to landmark.** The shipped player controller must enter and leave through every door, starting **at least 8 m away on the road (`doorwayWalkCheckFromRoadM >= 8.0`)**, with **0 automatic rescues (`autoRescueCount`)**. A test that starts on the door pad misses cliffs and is invalid.

### 2.3 Generated files (`PATCH_GENERATED_FILE_HAND_EDIT`)
- **Do not hand-edit** files marked `"Do not edit"` or written by a generator, including landmark placement, floor specs and collision metadata.
- Fix the generator and regenerate. The result must match a fresh run at byte or tree level.

---

## 3. Full-data QA and honest evidence

### 3.1 Test the full bundle (`SOAK_MIRROR_INCOMPLETE`, `TRAVERSAL_STUCK_FOUND`)
- Spatial and movement checks that used a code-only mirror, stub shops or stub collision data are invalid.
- `qa/soak-report.json` must run the shipped controller with **`dataCompleteness == "full-bundle"`** and `missingDataModules: []`, and record `stuckEvents == 0`, `doorwayBlockedCount == 0` and `autoRescueTriggers == 0`.
- If data such as measured shop doors or landmark collision is missing, record **`NOT RUN`** and block `--ship`.

### 3.2 Three test rules
1. **Do not assert that a defect exists.** A test that passes on `defects > 0` or a known P0 hides regressions. P0 stays at 0. P1 may only decrease unless a waiver names an owner and expiry date.
2. **"It already failed on main" is no excuse.** Stop decoration work, then isolate and fix the baseline failure.
3. **Ship the exact build you tested.** Rerun core regressions and visual checks after a final rebuild or art pass. *Portal 2* and *Baldur's Gate 3* Hotfix 4 show why.

### 3.3 `maga verify` (evidence and human approval)

**Reports cannot be handwritten or stale** (`QA_REPORT_INCOMPLETE`, `QA_REPORT_UNBOUND`, `QA_REPORT_STALE`, `QA_EVIDENCE_MISMATCH`).
- A missing number or object in `qa/soak-report.json` or `qa/character-metrics.json` raises **`QA_REPORT_INCOMPLETE` (`ERROR`)**. It is never read as `0`.
- `maga verify --project <dir> [--url <url>] [--browser <path>] [--ship] [--json]` drives the real build with a dependency-free Node CDP probe (`scripts/cdp_probe.mjs`). It binds a deterministic **`buildContentSha256`** of the source and design files (excluding `node_modules/`, `.git/` and `qa/`) and **`evidenceHashes`** of the captures.
- Without a browser, it exits with **`exit 3` (`NOT_RUN`)**, installs nothing and writes no false visual report. A software renderer such as `SwiftShader` records `rendererType: "software"` and skips the p95 frame-time gate, since 50 ms there says little about a 16.7 ms GPU frame.
- **Security limit (SLSA 1.2).** A local signing key that an agent can read cannot prevent forgery, so MAGA does not pretend otherwise. Hashes catch stale files and simple edits. CI provides stronger assurance by rerunning `maga verify --ship` from the start.
- **Code placements.** The inventory includes placements in `src/places/*/sites.ts` and `world-spec.json`. A module that cannot be parsed is reported as `opaque`.

**Human approval stays separate** (`HUMAN_VISUAL_SIGN_OFF_PENDING`, `QA_EVIDENCE_MISMATCH`).
- Numeric tests can **reject an obvious failure**. They cannot **approve what looks natural to a person**.
- `maga verify` always records `humanVisualSignOff: "pending"`. A person records approval in **`qa/visual-signoff.json`, bound to the contact sheet's PNG SHA-256**. A changed screenshot invalidates it (`QA_EVIDENCE_MISMATCH`).
- **An agent cannot mark its own references or results `approved`.** Leave them `pending` and write **`NOT RUN: human visual sign-off`** in the final report.

---

## 4. v1.4.0 release rules

### 4.1 Active play loop

A title screen is not proof that a game runs. `maga verify` (alias `maga playtest`) now performs these steps.

1. Capture the waiting state and read `window.__MAGA_QA__` or the legacy `window.__OPENGAME_QA__`.
2. Start through `qa.start()`, a visible start button such as `[data-testid="start"]`, or Space and Enter.
3. Send real key input and measure `ticksDelta`, the change in `fixedTicks`. Pages without the hook use animation frames.
4. Call `qa.retry()` when it exists and confirm that the game returns to a running or waiting state.
5. Check the `<canvas>` area by itself. HTML text cannot hide a blank game.

| Code | Meaning |
|---|---|
| `PLAY_LOOP_STALLED` | The game did not leave its waiting screen, or simulation did not advance after start and input |
| `RETRY_RESET_FAILED` | The retry hook did not return to a running or waiting state |
| `BLANK_OR_UNIFORM_FRAME` | The whole screenshot is almost one flat color |
| `BLANK_OR_UNIFORM_CANVAS` | The canvas is one flat color while HTML around it is visible |
| `ZERO_DRAW_CALLS`, `RENDER_LOOP_STALLED`, `SIMULATION_STALLED` | The renderer drew nothing, or a loop is not running |
| `EXTERNAL_URL_NOT_SHIPPABLE` | A `--url` check cannot be tied to the local source, so it never satisfies `--ship`. Lint reports such a saved report as `VISUAL_REPORT_EXTERNAL_URL` |

A web game should expose a small hook with real state.

```ts
interface MagaQa {
  readonly status: string;
  readonly fixedTicks: number;
  start(): void;
  retry(): void;
}

declare global { interface Window { __MAGA_QA__?: MagaQa } }

export function installQa(game: { status: string; tick: number; start(): void; retry(): void }): void {
  window.__MAGA_QA__ = {
    get status() { return game.status; },
    get fixedTicks() { return game.tick; },     // advance only inside the fixed step
    start: () => game.start(),
    retry: () => game.retry(),
  };
}
```

Never increase `fixedTicks` from a timer or render callback to satisfy the check. The probe confirms that the game runs. Stage balance, comfort and fun still need people.

### 4.2 Every AI 3D mesh needs cleanup evidence

`maga lint --ship` requires `"postprocessed": true` for **all shipped AI 3D meshes**, including Tripo, Meshy, TRELLIS, Rodin, Hyper3D and OpenModeling output, and raises `RAW_AI_MESH_UNPROCESSED` otherwise. A new project records `"pending"` for a planned mesh, which gives `AI_MESH_POSTPROCESS_PENDING` (`WARNING`) in draft and fails at release. Record it only after cleanup and inspection. Procedural meshes and `i2i` sprites are outside this rule. See [Reference 03](./03-modeling-hybrid-pipeline.md).

### 4.3 Sign-off for games without humanoids

A toy, animal, vehicle or 2D game skips the gait and face metrics. It does not skip human judgment.
- With `--ship`, a missing or pending `qa/visual-signoff.json` appears as **`HUMAN_VISUAL_SIGN_OFF_PENDING` at `INFO` level**. The command can still exit 0.
- For 3D humanoids, the same code remains an `ERROR` at release.
- Exit 0 with this message means **"automated checks passed and a person has not approved the visuals."** Repeat that status in release notes and reports.

### 4.4 Escalation must run

Gate F checks that core or runtime code calls the declared escalation. Values that exist only in `design/fun-spec.json`, a comment or an unused file do not count. The linter reports `FUN_ESCALATION_NOT_WIRED`, a `WARNING` in draft and an `ERROR` with `--ship`. `FUN_ESCALATION_MISSING` still means that the design itself lists too few beats.

---

## 5. Reference games

| Game | Loop | What to study | Conditional rules |
|---|---|---|---|
| [`examples/dont-nod-off`](../examples/dont-nod-off/) | Balance a sleepy commuter's head on Seoul Line 2 with left, right and a coffee sip | A 2.5D pendulum toy, single-anchor `i2i` art and a ticket as the result screen | Exempt from humanoid, OSM, landmark and patch-spec gates |
| [`examples/push-it-cat`](../examples/push-it-cat/) | Push objects off a desk and freeze when the owner looks | Hold-and-release tension in a gouache diorama | Same |
| [`examples/cheese-dash`](../examples/cheese-dash/) | Dodge kitchen blades while the body is sliced | Visible loss as health in 3D | Same |

### `dont-nod-off` in detail
- **Stages.** Five stages last 22, 30, 36, 42 and 48 seconds. The failure angle narrows from 47° to 45°, 43°, 41° and 38°. Each stage adds a twist, from gentle sway to curves and braking, chained curves, false stops and cough jolts.
- **Failure.** Contact triggers 85 ms of hitstop and a 380 ms aftermath, then an incident ticket shows the real distance left. Hitstop drains before the aftermath branch, so it cannot stay stuck.
- **Readability.** `design/visual-spec.json` targets `ΔL* 28` for the player and `ΔL* 32` for hazards. Hazards combine color with shape, motion, position or value, and sound.
- **Art.** Thirteen local `i2i` files cover the subway car, commuter body, three head expressions, two neighbors and six UI pieces.
- **Expression and pose carry the state.** The head changes from awake to sleepy to knocked out, and the angle shows danger without relying on a bar.

Treat these games as working examples of the process. They do not certify that a new game is fun. Check their current reports before quoting a pass.

---

## 6. `maga lint --ship` summary

| File or trigger | Draft (`maga lint`) | Ship (`maga lint --ship`) | Effect on one-session arcade games |
|---|---|---|---|
| `world/world-spec.json` with an unknown `assetId` in `props[]` | `WORLD_PROP_ASSET_UNKNOWN` (`ERROR`) | `ERROR` | 0 with a valid manifest |
| `worldSource == "realworld-osm"` | `OSM_ROAD_CLEARANCE_UNVERIFIED`, `WORLD_PROP_UNSOURCED` (`WARNING`) | `ERROR` | Not applied |
| `landmarks[]` | `WORLD_VERTICAL_DATUM_MISMATCH` (`ERROR`), `COLLISION_SEAM_UNVERIFIED` (`WARNING`) | Both `ERROR` | Not applied |
| `design/patch-spec.json` (opt-in) | `PATCH_TYPE_INVALID`, `PATCH_SPRAWL_BLOCKED`, `PATCH_GENERATED_FILE_HAND_EDIT` (`ERROR`) | `ERROR` | Not applied |
| `realworld-osm` or `landmarks[]` with `qa/soak-report.json` | When present, `SOAK_MIRROR_INCOMPLETE`, `TRAVERSAL_STUCK_FOUND`, `QA_REPORT_INCOMPLETE` (`ERROR`). Missing or changed hash gives `QA_REPORT_UNBOUND`, `QA_REPORT_STALE` (`WARNING`) | Missing gives `SOAK_REPORT_MISSING` (`ERROR`). Hash mismatch is `ERROR` | Not applied |
| `humanoid: true` 3D asset with `qa/character-metrics.json` | Missing field gives `QA_REPORT_INCOMPLETE` (`ERROR`). `GAIT_METRIC_OUT_OF_RANGE`, `FACE_QUALITY_DEFECT`, `HUMAN_VISUAL_SIGN_OFF_PENDING` (`WARNING`) | Missing gives `CHARACTER_METRICS_MISSING` (`ERROR`). All others `ERROR` | Not applied |
| No humanoid, and `qa/visual-signoff.json` missing or pending | None | `HUMAN_VISUAL_SIGN_OFF_PENDING` (`INFO`) | **Applied**, does not change the exit code |
| `qa/visual-signoff.json` present | PNG hash mismatch gives `QA_EVIDENCE_MISMATCH` (`ERROR`) | `ERROR` | Applied when the file exists |
| Shipped AI 3D mesh without `"postprocessed": true` | `RAW_AI_MESH_UNPROCESSED` (`CRITICAL`) for a false value, or for Tripo and Meshy without the field. A planned mesh gives `AI_MESH_POSTPROCESS_PENDING` (`WARNING`) | `RAW_AI_MESH_UNPROCESSED` (`CRITICAL`) | 0 for procedural and sprite games |
| Web starter (`threejs-webgl`, `threejs-webgpu`, `phaser4`) with `qa/visual-report.json` | Passes when missing | Missing, failed or stale gives `VISUAL_REPORT_MISSING`, `VISUAL_REPORT_FAILED`, `QA_REPORT_STALE` (`ERROR`). A stalled play loop gives `PLAY_LOOP_STALLED` | Run `maga verify --ship` |
| `optimizationStage` in the project config vs `world-spec.json` | Contradiction gives `CONFIG_WORLD_CONTRADICTION` (`WARNING`) | `ERROR` | 0 when settings match |
| `visualTier: "greybox-primitive"` or `pipeline: "primitive-assembly"` | `PRIMITIVE_ASSEMBLY_SHIP_BLOCKED` (`WARNING`) | `ERROR` | 0 with finished assets |
| `quest-graph.json` with `setsFlags` | `QUEST_FLAG_UNREAD` (`WARNING`) | `ERROR` | Not applied |
| `qa/city-visual-report.json` or `cityVisualAudit` | `CITY_FACADE_OR_SHADOW_DEFECT` (`WARNING`) | `ERROR` | Not applied |

The project config is `maga.json` or the legacy `opengame.json`.

---

## Related documents
- OSM and DEM terrain with entrance heights: [`references/10-realworld-osm-map-pipeline.md`](./10-realworld-osm-map-pipeline.md)
- Humanoid running and faces: [`references/05-rigging-interaction-and-gamefeel.md`](./05-rigging-interaction-and-gamefeel.md)
- Soak bots and automated QA: [`references/07-edge-cases-and-automated-qa.md`](./07-edge-cases-and-automated-qa.md)
- `koreauni-gta` failures and postmortems: [`adapters/koreauni-webgpu.md`](../adapters/koreauni-webgpu.md)
- Face-safe decimation and LOD0: [`adapters/openmodeling.md`](../adapters/openmodeling.md)
