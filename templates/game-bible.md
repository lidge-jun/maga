# Game Bible — {{GAME_TITLE}}

> **Target Profile:** `{{TARGET_PROFILE}}`  
> **Genre:** `{{GENRE}}` | **Dimension:** `{{DIMENSION}}` | **Distribution:** `{{DISTRIBUTION}}`  
> **Commercial / Target Regions:** `commercial=true`, `regions=["KR", "GLOBAL"]`

Paths that start with `references/` refer to the MAGA skill folder. All other paths are inside this project.

---

## 1. High concept and toy-first hook

- **One-sentence verb formula.** `"You are X. You do Y with one or two inputs, and each mistake or action visibly changes Z."`
- **Silent 10-second clip.** Does a 10-second video with no captions or explanation show the goal, the danger and why failure is funny? Record the answer in `design/fun-spec.json`.
- **Core fun mode (`funMode`).** Choose `viral-mechanic` (mechanics first, no quest DAG needed), `narrative-quest` (story and quest DAG) or `hybrid`.
- **First 30 seconds (FTUE).** Define the first interaction the player touches right after spawning, with no explanation. Add a retry in under 1 second (`state = createInitialState(seed)`, never a page reload) and a result card or challenge link to share. See `references/13-viral-fun-and-idea-to-playable.md`.

---

## 2. Core loops

| Loop | Length | Player actions | Feedback and reward |
|---|---|---|---|
| **Micro loop** | 10–30 s | Observe → move, aim or interact → immediate feedback | Impact (hit stop, SFX, VFX), resources, progress |
| **Macro loop** | 10–30 min | Explore an area or finish a quest → unlock and grow → enter a new area or story beat | Abilities, equipment, permanent changes to world state (Facts) |
| **Meta / retention loop** | Daily / weekly | Try new builds, side stories, social play, leaderboards, remaining endings | Reasons to return on D1 and D7 |

---

## 3. Story, world and quest structure

- **Macro structure.** Choose `Three-act`, `Hub & Spoke` or `Branch & Bottleneck`.
- **Global World Facts (core invariants)**
  - `fact.prologue_cleared: boolean = false`
  - `fact.faction_rep_alpha: number = 0`
- **Essential NPC protection.** `essential` | `surrogate_proxy` | `fail_forward` (source of truth in `narrative/quest-graph.json`)
- **Binding story to map topology**
  - Topology type is `linear` | `hub_and_spoke` | `metroidvania` | `open_world_landmark` | `pcg_mission_space`.
  - Pace each area with Nintendo's four-step structure (introduce, develop, twist, conclude) and a sawtooth curve of tension and release.

---

## 4. Art direction and hybrid asset strategy

- **Visual direction.** The sources of truth are `design/design-direction.md` and `design/visual-spec.json`. Follow `references/14-game-art-and-ui-direction.md` in the order verb → material → lighting → three-tier value separation → four-layer UI.
- **Coordinate system.** Follow `world/world-spec.json` (glTF 2.0 RH `+Y` up with `1 unit = 1m` by default, or `1 stud = 0.28m` on Roblox).
- **Procedural track (code, Manifold, Blender Python).** Terrain, building modules, colliders, roads and tile sets.
- **AI 3D track (`openmodeling` with TRELLIS.2 MIT, or Tripo and Meshy, followed by cleanup).** Hero characters, organic creatures and major landmark props. Every shipped AI 3D mesh needs `"postprocessed": true` after cleanup and inspection.
- **License firewall.** Do not use `hunyuan3d` (KR, EU and UK excluded), `cube3d` (research-only RAIL-MS) or the unaudited `triposg-flashvdm`.

---

## 5. Game feel and interaction spec

| Action | Startup (ms) | Active (ms) | Hit stop (ms) | Camera shake (trauma) | Coyote time / buffer |
|---|---:|---:|---:|---:|---|
| Light attack / basic interaction | 60 | 80 | 35–50 | 0.20 | Input buffer 100ms |
| Heavy attack / impact | 150 | 100 | 80–120 | 0.45 | Cancel window at 60% of recovery |
| Jump / dodge | 0 | - | 0 | 0.05 | Coyote 100ms / buffer 100ms |

---

## 6. Technical budget and definition of done

- Stay within every triangle, texture, draw call, RAM and shader budget of the target profile (see `maga.json`).
- `maga lint --project .` exits with code `0 (PASS)`. Run `maga lint --project . --ship` before release.
- On web targets, `maga verify --project . --ship` passes against the current build.
- Headless fuzzing of the deterministic core and an E2E playtest for the target (Playwright CDP, Lune with Studio MCP, or GdUnit4) both pass.
- A person has played the build and approved how it looks and feels.
