# Adapter: Native Engines (Godot 4 / Unity 6 / Unreal Engine 5)

> **Purpose.** Standardize what changes when MAGA design IR (`world-spec.json`, `asset-manifest.json`, `quest-graph.json`) is exported to the three native engines. This covers **coordinate conversion, PSO and texture optimization on three desktop operating systems, and automated QA through headless CI and MCP**.

---

## 1. Coordinate conversion boundary (canonical IR is glTF 2.0 RH, `+Y` up, `1m`)

| Target engine | Handedness, axes and unit | Import checkpoints |
|---|---|---|
| **Godot 4 (4.4–4.6+)** | RH, `+Y` up, `-Z` forward, `1m`, CCW | Same as Three.js. glTF 2.0 imports directly with the best compatibility. |
| **Unity 6 (6.6+)** | **LH**, `+Y` up, `+Z` forward, `1m`, **CW** | Let the `glTFast` importer own X mirroring and winding conversion. No negative scale (`det < 0`) may remain. |
| **Unreal 5 (5.5–5.9+)** | **LH**, **`+Z` up**, **`+X` forward**, **`1cm`**, **CW** | Apply the `×100` scale and axis mapping exactly once in the Interchange/glTF import. Keep gravity and velocity in centimeters. |

## 2. Optimization rules for Windows, macOS and Linux

- **Prevent PSO stutter**
  - Windows DX12 uses a PSO Library with `D3DSCache` prewarming.
  - macOS Metal bundles pretraced `MTLBinaryArchive` files, which avoids MoltenVK translation overhead.
  - Linux Vulkan uses `VK_EXT_graphics_pipeline_library` (GPL), stays compatible with Steam Fossilize and keeps the number of shader variants low.
- **Texture formats.** Never decode source PNG or JPEG files at run time. Use **KTX2 or the engine's native VRAM compression** (`Windows/Linux: BC7`, `macOS/iOS Apple Silicon: ASTC 4x4/6x6`, `low-end/Android: ETC2`).

## 3. Headless CLI, MCP and automated QA

| Engine | Headless CLI and build | MCP bridge for AI agents | Automated QA runner |
|---|---|---|---|
| **Godot 4** | `godot --headless --path .` (very small Docker image, text `.tscn` and `.tres`) | `IvanMurzak/Godot-MCP` | **GdUnit4** (MIT, GitHub Action) or **GUT** |
| **Unity 6** | **Unity CLI 1.0 GA** with the headless Editor (`-runTests`, check floating license terms for containers) | `CoplayDev/unity-mcp` (50+ tools) or `IvanMurzak/Unity-MCP` | **Unity Test Framework (UTF)** EditMode and PlayMode, plus `AltTester` |
| **Unreal 5** | `UnrealEditor-Cmd` commandlets with PSO precaching | `Unreal MCP` or `IvanMurzak/Unreal-MCP` | **Unreal Automation System** and **Gauntlet** |

## 4. Shared telemetry and test contract (MAGA Testing Protocol)

Each engine adapter implements at least these four functions. They combine `GameFactory-3A` (`GetStateSnapshot`, `ApplyTestState`) and `threejs-game-skills` (`__GAME_DIAGNOSTICS__`, `seed()`).
1. `setSeed(seed: number)` fixes the deterministic random seed.
2. `getStateSnapshot()` returns player position, active quests, the Facts DB, inventory, the `rescued` count, FPS and RAM.
3. `applyTestState(patch)` jumps directly to a given quest, zone or item state.
4. `stepInputs(plan)` injects a deterministic input sequence and checks invariants (out of bounds, softlock, duplication).
