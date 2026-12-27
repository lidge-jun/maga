# MAGA — Make Any Game Advanced

MAGA (formerly OpenGame) is an engine-agnostic game development skill for coding agents, with a zero-dependency CLI, a license firewall, an active play-loop verifier and playbooks for studio polish.

**[Play Live · MAGA Arcade](https://lidge-jun.github.io/maga/)** · [Quickstart](#30-second-quickstart) · [Agent skill](SKILL.md) · [Korean](README.ko.md) · [MIT](LICENSE)

| [**▶ Don’t Nod Off**](https://lidge-jun.github.io/maga/demos/dont-nod-off/) | [**▶ Push It, Cat!**](https://lidge-jun.github.io/maga/demos/push-it-cat/) | [**▶ Cheese Dash**](https://lidge-jun.github.io/maga/demos/cheese-dash/) |
|:---|:---|:---|
| [![Line 2 Subway Pendulum Comedy](docs/assets/dont-nod-off-loop.gif)](https://lidge-jun.github.io/maga/demos/dont-nod-off/) | [![2.5D Gouache Desk Diorama](docs/assets/push-it-cat-loop.gif)](https://lidge-jun.github.io/maga/demos/push-it-cat/) | [![3D Kitchen Slicing Arcade](docs/assets/cheese-dash-loop.gif)](https://lidge-jun.github.io/maga/demos/cheese-dash/) |
| **Line 2 Subway Pendulum Comedy** <br>Balance a sleepy head between two shoulders. Save that iced coffee. | **2.5D Gouache Desk Diorama** <br>Push the mug. Look innocent before your human turns around. | **3D Kitchen Slicing Arcade** <br>Dodge the knife. Every hit cuts a real slice off your cheese. |
| [Preview](docs/assets/dont-nod-off-preview.jpg) · [Source](examples/dont-nod-off) | [Preview](docs/assets/push-it-cat-preview.jpg) · [Source](examples/push-it-cat) | [Preview](docs/assets/cheese-dash-preview.jpg) · [Source](examples/cheese-dash) |
| [Ship gate · PASS required](https://github.com/lidge-jun/maga/actions/workflows/pages.yml) | [Ship gate · PASS required](https://github.com/lidge-jun/maga/actions/workflows/pages.yml) | [Ship gate · PASS required](https://github.com/lidge-jun/maga/actions/workflows/pages.yml) |

All three demos have an EN/KO language toggle. Each published arcade build must pass `maga verify --ship` for all three games. Follow **Verification log** in the arcade footer for that build’s results. [Check the latest CI run](https://github.com/lidge-jun/maga/actions/workflows/ci.yml) for changes since deployment.

## 30-second quickstart

**Add the skill** to your coding agent.

```bash
npx skills add lidge-jun/maga
```

**Install the CLI and skills** for all supported clients on macOS or Linux. Use this option for the shell commands below.

```bash
curl -fsSL https://raw.githubusercontent.com/lidge-jun/maga/main/install.sh | bash -s -- --client all --yes
```

**Give your agent a game to build.**

> Use MAGA to build a one-button browser game about a courier balancing a tower of parcels on a bicycle. Hold to lean into turns, release to straighten up. Make every dropped box change the balance. Give me a playable first turn, instant retry and a phone-sized playtest.

From the generated web project root, get a recipe, build the game and check it.

```bash
maga recipe game-feel
(cd starter && npm install && npm run build)
maga verify --project . --ship
```

Python 3.8+ runs the CLI with no third-party Python packages. The remote installer uses Git. Web projects have their own npm dependencies. Browser verification uses Node.js 22+ and a local Chrome or Edge. Add `~/.local/bin` to PATH if needed.

**v1.4.0** renamed OpenGame to MAGA (Make Any Game Advanced) to avoid naming collisions and sharpen the focus on building and polishing games. The legacy `opengame` alias and existing `opengame.json` projects remain supported. [Changelog](CHANGELOG.md)

## Where MAGA fits

A skill pack teaches techniques. An engine MCP bridge lets an agent operate an editor. MAGA supplies project files and checks that can run again on every change. Individual packs and bridges vary.

| Capability | MAGA | Generic game-dev skill packs | Engine MCP bridges |
|---|---|---|---|
| License firewall | Checks declared sources, generators and usage terms in manifests | Can document licensing steps | Can expose editor asset metadata |
| 11 engine budget profiles | Checks declared asset sizes, texture limits and mesh counts per target | Can suggest budgets | Can query engine-specific metrics |
| Active play-loop + hash-bound CDP verification | Sends input, checks progress and inspects the canvas on web builds | Can describe a playtest | Play-mode controls depend on the editor |
| Science of fun and quality-up playbooks | Guides 16 and 17 connect player behavior to changes you can test | Topics depend on the pack | Exposes tools the agent can use to implement changes |
| Zero-dependency CLI + playable proof | Python standard library, three games and a repeatable ship check | Often distributed as Markdown | Requires the relevant bridge and engine |

## From idea to release check

A clear request goes straight to a playable loop. For open briefs, `maga choices` lets you compare options. For an existing project, reproduce the problem and run lint before changing it.

```bash
maga doctor
maga route --genre arcade --dimension 3d --target web-portal --fun-mode viral-mechanic
maga init ./game --profile threejs-webgl --genre arcade --dimension 3d --fun-mode viral-mechanic --with-starter
cd game
maga lint --project .
```

The starter is a draft. Replace sample data in the design, world, quest and asset files, then implement the game. The [templates](templates/) show the expected formats. Use the [adapters](adapters/) for engine and tool integrations.

| Gate | What to inspect |
|---|---|
| A · Assets | Sources, licenses, mesh budgets and postprocessing for every AI-generated 3D mesh |
| B · World | Units, axes, spawn bounds and slopes |
| C · Quests | Dead ends, unreachable outcomes and unused flags |
| D · Safety | Recovery, save protection and starter integrity |
| E · Media | Audio and video rights, formats and packaging |
| F · Play loop | First action, escalating pressure and retry time |
| G · Art and UI | Hazard cues, legibility and controls that belong in the game world |
| 5 · Production | Multi-view references, map evidence and streaming budgets |

Run `maga lint --project . --ship` on every target. On web, `maga verify --project . --ship` first drives the built game through the Chrome DevTools Protocol, checks the canvas separately from the surrounding page, captures desktop and mobile views and writes `qa/visual-report.json`. It then runs ship lint. Rebuild and verify after changes so the report and evidence hashes stay current. Exit code 3 means `NOT_RUN`.

**A pass clears only the automated checks.** Have a person play the build, judge the visuals and decide whether it is fun. For 3D humanoids, record human approval against the contact-sheet hash in `qa/visual-signoff.json`. Review the actual license terms for your use case. The firewall only sees declared metadata. AI 3D postprocessing checks recognize known generators and declared `ai-3d` or `image-to-3d` pipelines, so an asset from a custom generator should declare an AI 3D pipeline.

## 11 target profiles

These are project defaults from [profiles](profiles/). The Unity, Unreal and UEFN starters provide bootstrap files for an editor project. Use engine-native tests for non-web targets.

| Profile | Typical use | Max per asset | Initial download budget |
|---|---|---:|---:|
| [threejs-webgl](profiles/threejs-webgl.json) | WebGL2 portals | 2.5 MB | 5 MB |
| [threejs-webgpu](profiles/threejs-webgpu.json) | WebGPU + WebGL2 fallback | 4 MB | 15 MB |
| [phaser4](profiles/phaser4.json) | 2D web arcade | 2 MB | 5 MB |
| [defold](profiles/defold.json) | Compact HTML5 games | 2 MB | 5 MB |
| [cocos-creator](profiles/cocos-creator.json) | Mini-apps | 2 MB | 4 MB |
| [renpy](profiles/renpy.json) | Visual novels | 4 MB | 50 MB |
| [roblox](profiles/roblox.json) | Multiplayer experiences | 20 MB | 20 MB |
| [uefn](profiles/uefn.json) | Fortnite islands | 25 MB | 200 MB |
| [godot4](profiles/godot4.json) | 2D and 3D indie games | 15 MB | 30 MB |
| [unity6](profiles/unity6.json) | Mobile and console games | 20 MB | 40 MB |
| [unreal5](profiles/unreal5.json) | High-detail 3D worlds | 50 MB | 250 MB |

## Run a flagship locally

From a [repository checkout](https://github.com/lidge-jun/maga), choose any game from the showcase above.

```bash
cd examples/dont-nod-off/starter
npm ci
npm run dev
```

## Manage an installation

The installer supports Claude Code, Codex, Cursor, Antigravity, Gemini CLI and OpenCode. To preview changes and install just one client, run these from a checkout. The last command previews removal. Replace `--dry-run` with `--yes` to proceed.

```bash
./bin/maga setup --client codex --dry-run
./bin/maga setup --client codex --yes
maga doctor --client codex
maga update --client codex --yes
maga uninstall --client codex --dry-run
```

## Reference index

Of 18 guides, eight have an English original and a Korean `.ko.md` mirror. The other ten are available in Korean.

| # | Guide | Translation |
|---|---|---|
| 00 | [Choose only what affects the next build](references/00-user-decision-guide.md) | [Korean](references/00-user-decision-guide.ko.md) |
| 01 | [Pick an engine and profile](references/01-engine-and-framework-router.md) | Korean only |
| 02 | [Budget for OS and GPU differences](references/02-three-os-and-webgpu-optimization.md) | Korean only |
| 03 | **[Hybrid modeling and the 2025–2026 sentiment survey](references/03-modeling-hybrid-pipeline.md)** | [Korean](references/03-modeling-hybrid-pipeline.ko.md) |
| 04 | [Align units, geometry and collision](references/04-coordinates-geometry-and-physics.md) | Korean only |
| 05 | [Tune rigs, input and game feel](references/05-rigging-interaction-and-gamefeel.md) | [Korean](references/05-rigging-interaction-and-gamefeel.ko.md) |
| 06 | [Connect quests to reachable places](references/06-narrative-quests-and-map-topology.md) | Korean only |
| 07 | [Reproduce edge cases and automate QA](references/07-edge-cases-and-automated-qa.md) | Korean only |
| 08 | [Plan Roblox authority and budgets](references/08-roblox-ecosystem-profile.md) | Korean only |
| 09 | [Prepare consistent multi-view art](references/09-multiview-reference-pipeline.md) | Korean only |
| 10 | [Build terrain from OpenStreetMap](references/10-realworld-osm-map-pipeline.md) | Korean only |
| 11 | [Stream assets and measure frame time](references/11-production-optimization-stage.md) | Korean only |
| 12 | [Source audio, music and video](references/12-audio-music-and-video-pipeline.md) | Korean only |
| 13 | [Turn one verb into a replayable loop](references/13-viral-fun-and-idea-to-playable.md) | [Korean](references/13-viral-fun-and-idea-to-playable.ko.md) |
| 14 | **[Direct game art, HUD and UI](references/14-game-art-and-ui-direction.md)** | [Korean](references/14-game-art-and-ui-direction.ko.md) |
| 15 | [Patch defects and preserve world integrity](references/15-patch-polish-and-world-integrity.md) | [Korean](references/15-patch-polish-and-world-integrity.ko.md) |
| 16 | **[Science of fun and player psychology](references/16-science-of-fun-and-player-psychology.md)** | [Korean](references/16-science-of-fun-and-player-psychology.ko.md) |
| 17 | **[Polish a prototype to studio quality](references/17-prototype-to-studio-quality-up-playbook.md)** | [Korean](references/17-prototype-to-studio-quality-up-playbook.ko.md) |

[Master blueprint](docs/OPENGAME_MASTER_BLUEPRINT.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Asset credits](NOTICE.md) · [MIT license](LICENSE)

Run `./bin/maga test` before submitting a change.
