# OpenGame

[한국어 (Korean)](./README.ko.md)

**A production kit that helps AI coding agents take a game from idea to release candidate, on any of 11 targets.**

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](./LICENSE)
![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-3776AB.svg)
![Runtime dependencies: 0](https://img.shields.io/badge/runtime%20dependencies-0-brightgreen.svg)

AI agents can write game code quickly. They also ship meshes with a million triangles, quests that cannot be finished, assets whose license forbids commercial use, and menus that look like a SaaS dashboard. OpenGame gives the agent a design format to fill in, a starter project to build on, and automated checks that stop those mistakes before release.

| What you get | What it does |
|---|---|
| **Engine-neutral Design IR** | Plain JSON and Markdown files that describe the game's world, assets, media, quests, fun loop and visuals. The same format works for every engine. |
| **11 target starters** | Starter code for web, mini-app, visual novel, UGC and native engines, each tied to a profile with explicit budgets. |
| **CLI with zero runtime dependencies** | One `opengame` command built on the Python standard library. No virtualenv and no MCP server. |
| **8 deterministic gates** | The same project always gets the same findings, each with a stable error code. |
| **Agent skill** | [`SKILL.md`](./SKILL.md) teaches the workflow to Claude Code, Codex, Cursor, Antigravity, Gemini CLI and OpenCode. |

> **What a pass means.** `opengame lint` and `opengame verify` reject defects they know how to detect. A pass does not certify that a game is fun, looks good or is ready to sell. Those calls need a person who has played the build and looked at the screens.

## Quickstart

You need Python 3.8+. Node.js 22+ is needed for the web starters and for `opengame verify`, which also uses a local Chrome or Edge. The remote installer needs Git.

### 1. Install

Use the one-line installer on macOS or Linux.

```bash
curl -fsSL https://raw.githubusercontent.com/lidge-jun/opengame/main/install.sh | bash
```

Or install from a clone, which lets you preview every change first.

```bash
git clone https://github.com/lidge-jun/opengame.git
cd opengame
./bin/opengame setup --client all --dry-run   # show the plan, write nothing
./bin/opengame setup --client all --yes       # or --client codex, cursor, claude_code ...
```

Setup copies a self-contained runtime to `~/.local/share/opengame`, adds the skill to each agent you chose, and links `~/.local/bin/opengame`. You can move or delete the clone afterwards. If the command is not found, add `~/.local/bin` to your `PATH`.

```bash
opengame --version
opengame doctor --client all   # checks installed skills and local game tools
```

### 2. Make a game

```bash
# Get a stack recommendation with its tradeoffs
opengame route --genre arcade --dimension 3d --target web-portal --fun-mode viral-mechanic

# Generate the Design IR and a starter project
opengame init ./my-game --profile threejs-webgl --name "My Game" \
  --genre arcade --dimension 3d --fun-mode viral-mechanic --with-starter

# Check the draft while you work
opengame lint --project ./my-game

# Build the web starter, then run it in a headless browser
(cd my-game/starter && npm install && npm run build)
opengame verify --project ./my-game
```

With an agent, you can simply ask for the game. For example, "Use OpenGame to build a one-button browser game about slicing cheese."

### 3. Check before release

```bash
opengame verify --project ./my-game --ship   # web games, after npm run build
opengame lint --project ./my-game --ship     # every target
```

`--ship` turns unfinished work into errors. A freshly generated project is expected to fail it until you replace the placeholders and complete the design files.

- **`verify --ship`** runs the built game in headless Chrome or Edge over the Chrome DevTools Protocol. It checks for blank frames, console and WebGPU errors, and clipped HUD controls. It then writes `qa/visual-report.json`, bound to the build by hash, and runs `lint --ship`.
- **`lint --ship`** on a project with a web starter requires a `PASS` in `qa/visual-report.json` that matches the current build. Run `verify` again after every rebuild.
- **3D humanoid characters** also need a person to approve the captured screens in `qa/visual-signoff.json`. Other projects do not need this file.

### Update or uninstall

```bash
opengame update --client all --yes      # re-sync managed installs
opengame uninstall --client all --yes   # remove what OpenGame installed
```

Both commands accept `--dry-run`. Setup marks its folders with `.opengame-managed.json`, and it refuses to replace a folder or link it does not manage unless you pass `--force`. To get a new release, run the one-line installer again, or pull the clone and run `./bin/opengame setup --client all --yes`.

### Command reference

| Command | Purpose |
|---|---|
| `opengame setup` | Install the runtime and agent skills |
| `opengame update` | Re-sync managed installs |
| `opengame uninstall` | Remove managed installs |
| `opengame doctor` | Check local tools, API key presence (never the values) and installed skills |
| `opengame choices` | Compare the options on each decision axis |
| `opengame route` | Recommend a profile and print the matching `init` command |
| `opengame init` | Generate the Design IR and starter |
| `opengame lint` | Run the 8 gates |
| `opengame verify` | Capture 1440px and 390px screens in headless Chrome or Edge, collect console and WebGPU errors, and write a hash-bound report |
| `opengame test` | Run OpenGame's own regression suite |

`opengame verify` exits with code `3` (`NOT_RUN`) when no supported browser is available. It never writes a report for a check that did not run.

## Seven decisions before code

For an open-ended request, the agent walks through these choices with you. A concrete one-line idea skips straight to a playable prototype with stated assumptions.

| # | Decision | Options |
|---|---|---|
| 1 | **Renderer or engine** | The 11 profiles below, including a measured WebGL and WebGPU comparison |
| 2 | **Dimension and art style** | 2D, 2.5D, stylized 3D, realistic 3D |
| 3 | **Modeling** | `procedural`, `hybrid-openmodeling`, `hybrid-tripo`, `hybrid-meshy`, `manual-store` |
| 4 | **World source** | `fictional-handcrafted`, `fictional-pcg`, `realworld-osm` |
| 5 | **Genre and fun mode** | `viral-mechanic`, `narrative-quest`, `hybrid` |
| 6 | **Physics and optimization** | Lightweight BVH, rigid body or server authority, plus streaming and frame budgets |
| 7 | **Audio, image and video** | Procedural, local open-source, commercial API or hand-made sources, with license checks |

Run `opengame choices --topic all` for the full comparison, or read the [decision guide](./references/00-user-decision-guide.md) (Korean).

## Target profiles

Budgets come from [`profiles/`](./profiles) and are enforced by the linter.

| Profile | Best for | Coordinates | Key budgets | Starter |
|---|---|---|---|---|
| `threejs-webgl` | Web portals and mobile links | RH, +Y up, 1 m | 5 MB initial, 15k character tris, 300 MB RAM | Vite + TypeScript + Three.js WebGL2 |
| `threejs-webgpu` | Large 3D web worlds and compute shaders | RH, +Y up, 1 m | 15 MB initial, 25k character tris, 3.5 ms shader work per frame | Vite + TypeScript + TSL with WebGL2 fallback |
| `phaser4` | 2D web games | 2D screen, 64 px/m | 5 MB initial, 2048 px atlas, 256 MB RAM | Vite + TypeScript + Phaser 4 |
| `defold` | Very small HTML5 builds with a scene editor | RH, +Y up, 1 m | 5 MB initial, 12k character tris, 256 MB RAM | Defold project + Lua |
| `cocos-creator` | Messenger mini-apps | RH, +Y up, 1 m | 4 MB main package, 12k character tris, 300 MB RAM | Cocos project + TypeScript |
| `renpy` | Visual novels and story games | 2D screen, 1920×1080 | 4 MB per asset, 2048 px textures, 512 MB RAM | Ren'Py 8 scripts |
| `roblox` | Multiplayer UGC on Roblox | RH, +Y up, 1 stud = 0.28 m | 20k tris per MeshPart, 600 MB target and 800 MB maximum RAM | Rojo project + Luau |
| `uefn` | Fortnite islands | LH, +Z up, 1 cm | 100,000 memory units, 45k character tris | UEFN profile + Verse |
| `godot4` | Indie PC and mobile games | RH, +Y up, 1 m | 15 MB per asset, 40k character tris, 2 GB RAM | Godot scene + GDScript (2D or 3D) |
| `unity6` | App stores, ads, purchases and consoles | LH, +Y up, 1 m | 20 MB per asset, 50k character tris, 2 GB RAM | C# bootstrap + profile |
| `unreal5` | Photorealistic PC and console games | LH, +Z up, 1 cm | 50 MB per asset, 120k character tris, 6 GB RAM | C++ constants + profile |

RH and LH mean right-handed and left-handed. The web starters run in a browser after `npm install`. The Unity, Unreal and UEFN starters are bootstrap files that you add to an editor project.

## The 8 gates

| Gate | Area | Examples of what it rejects |
|---|---|---|
| **A** | Assets and licenses | Over-budget meshes, unprocessed AI meshes, generators whose license blocks commercial use |
| **B** | World and coordinates | Wrong units or axes, spawns out of bounds, slopes that are too steep |
| **C** | Quests and softlocks | Unreachable quests, cycles, dead ends, flags that nothing reads |
| **D** | Safety and starter integrity | Missing fall recovery, save protection or server authority, broken starter files |
| **E** | Audio and video | Non-commercial or free-tier media, uncompressed web audio, inline video in portal bundles |
| **F** | Fun loop | No clear hook, no escalation, retry slower than 2 seconds |
| **G** | Art direction and UI | Hazards shown by color alone, emoji icons, web-app UI, greybox primitives shipped as final art |
| **5** | Production pipeline | Invalid four-view references, unverified map data, streaming budgets that are exceeded |

The license checks are engineering guardrails and are not legal advice.

## Game UI should look like a game

Agents tend to dress HTML games in web-app components. OpenGame treats that as a defect when `visual-spec.json` or the starter shows it.

| Web-app habit | Game-native replacement |
|---|---|
| Centered white modal for results | An object from the game world, such as a receipt or a butcher's ticket |
| Pill-shaped status badges | A stamp, sign or change in the scene itself |
| Segmented toolbar across the top | One pause control that holds the system options |
| Flat rounded buttons with thin line icons | Sprites or framed materials that match the art, with a physical press response |

The full guidance is in [Game Art and UI Direction](./references/14-game-art-and-ui-direction.md) (Korean).

## Flagship examples

| [**Push It, Cat!**](./examples/push-it-cat) | [**Cheese Dash**](./examples/cheese-dash) |
|---|---|
| ![Push It, Cat! 2.5D gouache diorama](./docs/assets/push-it-cat-preview.jpg) | ![Cheese Dash 3D slicing arcade](./docs/assets/cheese-dash-preview.jpg) |
| A 2.5D gouache diorama. Slide tableware off the table while the owner looks away, then act innocent. | A 3D slicing arcade game. Dash across a cutting board while each knife cuts the cheese along its real blade plane. |

Both use Three.js WebGL2, have five stages, use game-native illustrated/textured UI (zero web-app modal chrome), and include their game-specific Design IR.

```bash
cd examples/push-it-cat/starter   # or examples/cheese-dash/starter
npm ci
npm run dev
```

## Repository layout

```text
opengame/
├── SKILL.md        Agent workflow
├── bin/            opengame launcher
├── scripts/        CLI, router, linter, verifier and starter templates
├── profiles/       11 target profiles
├── references/     16 production guides (00 to 15, Korean)
├── templates/      10 Design IR and checklist templates
├── adapters/       9 integration guides (Korean)
├── examples/       2 playable flagship games
├── docs/           Master blueprint (Korean)
└── install.sh      Local and remote installer
```

The [master blueprint](./docs/OPENGAME_MASTER_BLUEPRINT.md) covers the architecture, research sources and roadmap. Release notes are in the [changelog](./CHANGELOG.md).

## Contributing, security and license

- Read [CONTRIBUTING.md](./CONTRIBUTING.md) before opening a pull request, and run `./bin/opengame test` from the repository root.
- Report vulnerabilities by following [SECURITY.md](./SECURITY.md).
- OpenGame is released under the [MIT License](./LICENSE). Asset origins and attributions are listed in [NOTICE.md](./NOTICE.md).
