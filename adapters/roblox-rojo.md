# Adapter: Roblox Modern Toolchain (Rojo + Pesde + Lune + Studio MCP)

> **Purpose.** Compile, sync and automatically test MAGA's engine-neutral IR (`world-spec.json`, `asset-manifest.json`, `quest-graph.json`) with the **2026 open-source Roblox toolchain**, **Server Authority and the built-in Studio MCP server (34 tools)**.

---

## 1. Standard open-source toolchain (Git and headless CI)

| Layer | Tool | Role |
|---|---|---|
| Toolchain pinning | **Rokit** (`rokit.toml`) | Pins versions of `rojo`, `lune`, `selene`, `stylua`, `asphalt` and `blink` |
| Project sync | **Rojo v7.8.1+** | Syncs the local file system with Studio and builds headlessly with `rojo build -o build.rbxl` |
| Package manager | **Pesde v0.7.6+** (Wally compatible) | Manages dependencies for Luau, Lune and Roblox targets |
| Headless runtime | **Lune v0.11.2+** (`@lune/roblox`, `rbx-dom`) | Parses and assembles `.rbxl` and `.rbxm` files and runs Jest-Luau tests without Studio |
| Assets as code | **Asphalt v2.0.2+** | Uploads local assets, converts SVG to PNG with alpha bleeding and generates `rbxassetid://` code |
| Static analysis | **Selene**, **StyLua** and **luau-lsp** | Lint, format and type checks (`--!strict`) |
| Shared TS logic | **roblox-ts v3+** (optional) | Targets WebGPU and Roblox Luau from one TypeScript core |
| Core runtime | **Jecs v1.0.15+** (ECS), **ProfileStore** (session locking), **Blink** (buffer networking), **Vide / React Luau + Charm** | High-performance multiplayer standard. `Matter` has been dormant since 2024-11, so do not adopt it for new projects |

## 2. Rules for compiling IR to Roblox

1. **Units.** MAGA's `1m` equals `3.5714 studs` in Roblox (`1 stud = 0.28m`). Force `Scale Unit = Meter` in the 3D Importer for glTF files.
2. **Hard asset gates.** A single `MeshPart` has `<= 20,000 tris` and `<= 4` bones per vertex. Background `MeshPart` objects use `CanCollide = false` with a separate `CollisionFidelity = Box` proxy and `RenderFidelity = Performance`.
3. **Streaming and memory.** Set `Workspace.StreamingEnabled = true` and `StreamOutBehavior = Opportunistic`. Split large areas by zone and avoid wrapping them in a single `Atomic` model. On a 2 GB mobile client, aim for **600 MB of RAM with an 800 MB ceiling**.
4. **Networking and security**
   - Use `Workspace.AuthorityMode = Enum.AuthorityMode.Server` (generally available since 2026-07-09) with the `Input Action System (IAS)`.
   - Statically check `UnreliableRemoteEvent` payloads of `<= 1,000 bytes` in `Blink` IDL, and rate limit each action to `5–20 req/s`.
   - Use `ProfileStore` session locking and commit `PurchaseId` idempotently with `UpdateAsync` in `MarketplaceService.ProcessReceipt`. Never use ProfileStore for global leaderboards. Shard them with `OrderedDataStore` or `MemoryStoreService`.
5. **Faster computation.** Apply `--!native` and `Parallel Luau (Actor)` (`task.desynchronize()` → `task.synchronize()`) only to hot numeric loops and to `Vector3` and `buffer` operations.

## 3. Automated QA with headless CI and the built-in Studio MCP server (34 tools)

- **Caution.** The old `Roblox/studio-rust-mcp-server` was archived on 2026-04-03. Use the **built-in Studio MCP server** (`Assistant → Manage MCP Servers → Enable`, `stdio`).
- **QA sequence**
  1. In CI on a Linux runner, run `selene` → `stylua --check` → `luau-lsp analyze` → `lune run tests/` → `rojo build`.
  2. For live QA through Studio MCP, run `list_roblox_studios` → `start_stop_play` → `character_navigation` / `user_keyboard_input` / `user_mouse_input` → `get_console_output` (zero errors and client RAM `<= 800MB`) → `screen_capture` (check screenshots or video).
- **Cube 3D legal boundary.** The `Roblox/cube` weights use the research-only `RAIL-MS` license, so never bundle them in the kit. If you need the capability, consider only the Studio MCP `generate_mesh` tool or the `GenerateModelAsync` API.
