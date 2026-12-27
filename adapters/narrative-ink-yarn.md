# Adapter: 2-Layer Narrative Pipeline (Quest DAG + Ink / Yarn Spinner / Rule DB)

> **Purpose.** Separate the **macro quest DAG** from the **micro dialogue layer**. An LLM can then write or edit dialogue and side quests without breaking **main-path reachability, global World Facts invariants or softlock prevention**.

---

## 1. Two-layer architecture

1. **Macro layer (`narrative/quest-graph.json`), the deterministic source of truth**
   - `facts` holds typed global key-value state (the Facts DB pattern from *The Witcher 3*).
   - `npcs` declares whether an NPC is `essential`, its replacement on death or hostility (`fallbackProxy`) and the quest used on failure (`failForwardQuestId`).
   - `quests[]` holds `preconditions`, `nextQuests`, `failForwardQuests`, `zoneId`, `stateBasedTracking: true` and `isTerminal`.
   - **Validation.** `maga lint` (`scripts/opengame_lint.py`) deterministically checks reachability from the start (BFS), unreachable quests, softlock nodes with no exit, circular dependencies (DFS cycles) and quests that depend on unprotected NPCs.
2. **Micro layer (`dialogue/*.ink`, `*.yarn` or `rule-db.json`), for presentation and dialogue**
   - Compile dialogue branches, emotion and repeated barks with the adapter below that fits the engine and target.

## 2. Choose a micro layer adapter for the target

| Adapter | License | Recommended targets | Strength |
|---|---|---|---|
| **Ink (`inkle/ink`, `inkjs`)** | MIT | Three.js web, Unity, Godot | Markdown-like text DSL (knots, stitches, weaves). Best for large branching stories, Git diffs and LLM generation |
| **Yarn Spinner** | MIT | Unity, Godot, Unreal | Screenplay-style nodes with standard localization and voice-over tags (`#line:`) |
| **Dialogic / Godot Dialogue Manager** | MIT | Native Godot 4 | Direct integration with Godot scenes, characters and variables |
| **Rule Database (Fuzzy Pattern Matching)** | Custom JSON | Action, roguelike, open world | The priority dialogue queue used by Valve (Elan Ruskin, GDC 2012) and *Hades*. It scores current health, zone and Facts conditions and picks the highest-scoring line, which turns repeated failure into story |
| **Roblox Luau Data Module** | Custom Luau | Roblox | Generates a Luau module from `quest-graph.json` at build time (Lune) and commits Facts to `ProfileStore` session data |

## 3. Binding story to map topology

- Every `zoneId` in `quests[]` must exist in `zones[].id` of `world/world-spec.json`.
- Following Joris Dormans, design the **mission graph (logic such as locks, keys and quests)** and the **space graph (physical zones, shortcuts and sightlines)** separately. Cross-check their 1:1 mapping with `maga lint`.
- **Defend against sequence breaking.** A dialogue trigger must never force-overwrite quest state. It reads `facts` first and branches to an acknowledgment line for a player who has already met the goal.
