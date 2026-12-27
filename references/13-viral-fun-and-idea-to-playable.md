# Reference 13 — Viral Fun Architecture and Idea-to-Playable Kit

> Korean mirror: [13-viral-fun-and-idea-to-playable.ko.md](./13-viral-fun-and-idea-to-playable.ko.md)
>
> **Purpose.** Turn a one-line idea into a playable toy that makes people laugh and retry within 30 seconds, then add sharing. Quest-driven fun (*"What happens next?"*) and mechanic-driven fun (*"Did you see that? One more round!"*) need different structures.
>
> **Evidence.** Player counts, views and match totals below come from earlier internal research. They were not re-checked for v1.4.0. Several game names are romanized from Korean. Values without a source are MAGA defaults. Research on motivation, difficulty and near-misses is in [Reference 16](./16-science-of-fun-and-player-psychology.md).

Run `maga recipe fun-loop` for the short checklist and `maga choices --topic fun` to compare modes.

---

## 1. Quest-driven and mechanic-driven fun

| Axis | `narrative-quest` (story and Quest DAG) | `viral-mechanic` (one strong action) | Examples of the second |
|---|---|---|---|
| **Drive** | "What happens next?" | **"Did you see that? One more round!"** | *Chamgyeok Dubu* (a tofu-slicing game), *Mecha Chameleon*, PEAK |
| **Content unit** | Quest, chapter, ending | **One funny or painfully close failure** | Turned into soup with 3 cm left. A discovered "wall" runs away |
| **Learning the rules** | Needs context and story | **A silent 3–10 s clip explains it** | *Chamgyeok Dubu* (28.8M views on X), the apple number puzzle |
| **Health and loss** | Abstract HP number or bar | **The body or object is visibly cut or broken** | Tofu that gets sliced away, R.E.P.O. loot that loses value when dropped |
| **Input and depth** | Several skills and systems | **1–2 inputs**, with a new threat every 10–20 s | Tofu speeds up at 9 s and adds a second blade at 21 s |
| **Skill extremes** | Beginners leave early | **Experts impress and beginners fail comically**, and both make good clips | *Mecha Chameleon* (2 developers, 340K concurrent players) |
| **Sharing** | "The story was good", limited by spoilers | **"I kept 73%. You?" with a play link** | Tofu percentage, one-push shampoo titles |
| **Replay source** | Branches and second playthroughs | **Short rounds, daily seed, ghost, 1v1, other people** | Tofu 1v1 (100K matches in 5 hours), PEAK, MIMESIS |

> **Reality check.** Viral and co-op hits earn roughly 60% of revenue in their first three months, and the known examples carry survivorship bias. Endless generation alone, as in *Infinite Craft* or *Worldcraft*, attracts clicks and holds attention poorly. **A satisfying verb and fast updates** extend the life of a hit. *Chamgyeok Dubu* added 1v1 after 3 days and a new chef after 5.

---

## 2. Toy-first in five steps

1. **Compress the idea into one sentence.** `"You are X, you do Y, and Z visibly changes when you act or make a mistake."`
   *(Example. "You are tofu, you dodge a knife left and right, and each hit slices your body until less than 10% remains and you become soup.")*
2. **Separate a pure simulation core (`step(state, input)` at 60 Hz).** One rendering-free module then drives the 2D or 3D view, result card, ghost replay, server validation and fairness tests such as "every wave has a reachable safe path".
3. **Test a greybox toy first.** Use boxes, capsules or polygons, 1–2 inputs, a visible physical change, one number and a retry under 1 s (`state = createInitialState(seed)`, with no page reload). Leave out menus, story and finished 3D.
4. **Include basic feedback on day one.** Add one hit sound, a short hitstop (35–80 ms) and slight camera shake. Feel is part of the first test.
5. **Hand it over without instructions.** See whether people **retry on their own or laugh when they fail**. If they do not, **change the verb** before you touch the art.

### 2.1 A complete toy core

This example has no renderer. The same function can run the game, a replay and a Node test.

```ts
export type Status = 'playing' | 'failed' | 'cleared';
export interface Input { dir: -1 | 0 | 1 }
export interface State {
  tick: number; x: number; bladeX: number; bladeIn: number;
  remaining: number; status: Status; missBy: number; rng: number;
}

export const TICKS = 60;
const CLEAR_TICKS = 30 * TICKS;
const HALF_BODY = 0.5;

export function createInitialState(seed: number): State {
  return { tick: 0, x: 0, bladeX: 0, bladeIn: 1.2, remaining: 1, status: 'playing', missBy: 0, rng: seed >>> 0 };
}

// Deterministic. Keep one stream for gameplay and another for decoration.
function nextRandom(s: State): number {
  s.rng = (s.rng + 0x6d2b79f5) >>> 0;
  let t = Math.imul(s.rng ^ (s.rng >>> 15), 1 | s.rng);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}

export function step(s: State, input: Input): void {
  if (s.status !== 'playing') return;
  const dt = 1 / TICKS;
  s.tick += 1;
  s.x = Math.max(-3, Math.min(3, s.x + input.dir * 4 * dt));
  s.bladeIn -= dt;
  if (s.bladeIn <= 0) {
    const gap = Math.abs(s.x - s.bladeX) - HALF_BODY;
    if (gap < 0) s.remaining = Math.max(0, s.remaining + gap);   // cut depth, measured
    else s.missBy = gap;                                          // real distance for the result line
    // Escalation is real gameplay code. Tempo rises at 10 s and 20 s.
    const tier = s.tick < 10 * TICKS ? 0 : s.tick < 20 * TICKS ? 1 : 2;
    s.bladeIn = [1.2, 0.9, 0.7][tier];
    // Aim reaches the walls. A narrower range would let a player hide in a corner.
    s.bladeX = Math.max(-3, Math.min(3, s.x + (nextRandom(s) - 0.5)));
  }
  if (s.remaining < 0.1) s.status = 'failed';
  else if (s.tick >= CLEAR_TICKS) s.status = 'cleared';
}

// Retry rebuilds state in memory. Textures, shaders and audio stay loaded.
export const retry = (seed: number): State => createInitialState(seed);
```

Test the core before you add art. Confirm that standing still fails, that holding one direction fails, that a dodging bot clears, and that the same seed and inputs give the same final state.

---

## 3. Tactile primitives

### 3-A. Real-time cutting (the body is the health bar)

| Case | Cheapest suitable method | Trap and fix |
|---|---|---|
| **Flat blocks and top-down cutting** *(best for tofu-style games)* | **2D convex polygon half-plane clipping with Three.js `ExtrudeGeometry`** | Keep the larger piece and let the smaller one fall. Extend short swipes to a full line, drop pieces below an area threshold, and call `geometry.dispose()` on replaced geometry |
| **Arbitrary 3D meshes** | `three-pinata` (section material and automatic UVs) or `ConvexObjectBreaker.cutByPlane` | Limit pieces to 10–50. `ConvexObjectBreaker` needs flat normals |
| **Holes and booleans** | `three-bvh-csg` | Input must be watertight |
| **2D (Phaser or Canvas)** | `PolyK.Slice` with Planck.js, or Matter.js with `poly-decomp` | Matter.js recenters vertices on the center of mass and makes pieces jump, so **correct the offset** |

### 3-B. Surface painting and camouflage

- **Fast version.** Draw at the raycast UV on a **512–1024 px `CanvasTexture`**. Uploading a larger canvas every frame causes stutter.
- **Advanced version.** Paint into a GPU RenderTarget and add a dilation pass to hide UV seams.
- **Multiplayer.** Send only **brush strokes `(UV, color, radius)`**. Sending the whole texture stalls simultaneous painting.
- **Camouflage score.** Render hidden and visible states with a mask at low resolution, read them with `readRenderTargetPixelsAsync`, compare **CIELAB distance at 6 px and 16 px scales**, and penalize movement and silhouette edges. An average color alone gives a crude flat fill 20–80%.

### 3-C. Weight, inertia and ragdoll comedy

- **Heavy grab.** `F = clamp(k * (target - grabPoint) - c * velocity, maxF)`. The **force cap** makes heavy objects sag and drag, and two players can lift them together.
- **Damage as lost value.** Reduce an item's price each time collision impulse passes a threshold, as in *R.E.P.O.*
- **Active ragdoll.** Use Rapier `configureMotorPosition(target, stiffness, damping)` with strong legs and arms at `0.04x` or less. In Godot with Jolt, `PinJoint3D` damping is unsupported, so apply a spring force yourself.

---

## 4. Retry, sharing and multiplayer

### 4-A. Instant retry and result card (`starter/src/runtime/viralLoop.ts`)

- **Instant retry (`instantRetrySec <= 1.5`).** Keep assets, shaders and audio, and reset with `state = createInitialState(seed)`. Never call `location.reload()`. Accept retry input during the failure animation. Gate F rejects anything above 2.0 s.
- **Prepare three result formats before the player taps.**
  1. **PNG card** with the percentage left, the measured miss ("soup with 3 cm to go") and a title
  2. **Text or emoji summary** that can be pasted without revealing the answer
  3. **Challenge URL** (`?seed=...&stage=...#ghost=...`)
- **Two mobile traps**
  - **Safari `ClipboardItem`.** An early `await` loses the user gesture. Pass the **Promise itself**, as in `new ClipboardItem({ 'image/png': blobPromise })`.
  - **Back swipe in X, LINE and KakaoTalk browsers.** Set `touch-action: none` on the canvas and call `preventDefault()` on edge swipes (`guardInAppSwipe()`).

Keep `seed` and `stage` as separate parameters. Packing `&stage=4` inside the seed encodes it as `%26stage%3D4`, and the link opens Stage 1.

```ts
export interface Challenge { seed: string; stage: number; ghost?: string }

export function buildShareUrl(base: string, c: Challenge): string {
  const url = new URL(base);
  url.search = '';
  url.searchParams.set('seed', c.seed);
  url.searchParams.set('stage', String(c.stage));
  url.hash = c.ghost ? `ghost=${encodeURIComponent(c.ghost)}` : '';
  return url.toString();
}

export function parseShareUrl(href: string, stageCount: number): Challenge {
  const url = new URL(href);
  const stage = Number(url.searchParams.get('stage') ?? 1);
  const ghost = new URLSearchParams(url.hash.replace(/^#/, '')).get('ghost') ?? undefined;
  return {
    seed: url.searchParams.get('seed') ?? 'daily',
    stage: Number.isInteger(stage) && stage >= 1 && stage <= stageCount ? stage : 1,
    ghost,
  };
}

// One bit per button. Values such as power=2 and hold=2 would make replays ambiguous.
export const BTN = { left: 1, right: 2, action: 4 } as const;
export const encodeInput = (i: { left: boolean; right: boolean; action: boolean }): number =>
  (i.left ? BTN.left : 0) | (i.right ? BTN.right : 0) | (i.action ? BTN.action : 0);
export const decodeInput = (bits: number) => ({
  left: (bits & BTN.left) !== 0, right: (bits & BTN.right) !== 0, action: (bits & BTN.action) !== 0,
});
```

### 4-B. Keyed random numbers, daily seed and URL ghosts

- **Keyed RNG (`createKeyedRng`).** Use `mulberry32(hash32(version:dateUTC:streamKey))` to separate waves, rewards and decoration. A change in one system then leaves the others alone.
- **URL ghosts with no server.** Quantized 60 Hz inputs compressed with RLE store **a one-minute run in a few hundred bytes**, which fits in the `#ghost=...` fragment.
- **Test the round trip.** Encode a run, decode it, replay it, and compare the final state on every stage and every button combination.

### 4-C. Release in three steps

1. **Day 1.** Static hosting, solo play, daily seed, result card and challenge URL. Traffic can grow 100x with no game server.
2. **Next.** Add asynchronous competition through URL ghosts.
3. **Real-time 1v1 or party play.**
   - **Cloudflare Durable Objects or PartyServer.** Use one object per match. A single worldwide room fails quickly. *Worldcraft* dropped to 0.6 TPS when tens of thousands of players reached a server built for 100.
   - **Free-tier limit.** At 100K requests per day and a 20:1 WebSocket ratio, one-minute 1v1 matches at 30 Hz reach the limit after **about 555 matches per day**. Plan for a paid tier (about $12 per 100K matches) and clear `setInterval` in empty rooms so they can hibernate. Check current pricing.
   - **Empty lobbies.** Offer an AI match after **5 s** and start one automatically after **12 s**. This reduces the 60%+ early queue drop-off. Tell players when the opponent is an AI.

---

## 5. Fun checklist (`design/fun-spec.json`, Gate F)

1. **Silent 10-second read (`silent10sHook`).** Are the goal and danger clear without sound?
2. **1–4 inputs (`coreInputs`).** Does depth come from changing situations?
3. **Visible loss (`diegeticLossVisual`).** Does the object or character change before a number does?
4. **Honest close failure (`nearMissMetric`).** Does the game show the real simulated distance? **Never create or move a result to look close.** The evidence for near-miss effects is mixed, see [Reference 16](./16-science-of-fun-and-player-psychology.md).
5. **Escalation every 10–20 s (`escalationBeats`).** Does one round add at least two new threats or tempo changes? Core or runtime code must run them. Listing them in JSON is not enough.
6. **Funny failure (`failureComedyHook`).** Is the losing moment worth sharing?
7. **Fast retry and one-line result (`shareArtifact`).** Is `instantRetrySec <= 2.0`, with a result line and challenge link?
8. **People or sharing (`socialLoop`).** Is there at least one of daily seed, ghost, or 1v1 with AI backfill?

Gate F uses `FUN_HOOK_MISSING`, `FUN_TOO_MANY_INPUTS`, `FUN_NEAR_MISS_MISSING`, `FUN_ESCALATION_MISSING`, `FUN_ESCALATION_NOT_WIRED`, `FUN_SLOW_RETRY`, `FUN_SHARE_ARTIFACT_MISSING` and `FUN_STAGE_LADDER_SHALLOW`. A pass confirms that the design covers these points. It cannot tell you whether the game is fun.

---

## 6. Stage ladder (`stageLadder`)

A single 30-second mode gets a first click and runs out of challenge. Plan **at least 3–5 distinct stages**.

| Stage | Role | Design rule |
|---|---|---|
| **Stage 1 (20–30 s)** | Learn one rule and win | One pattern, long telegraph (0.65–0.75 s), light penalties. Make it easier than feels right to the developer |
| **Stages 2–3 (30–45 s)** | Break habits with new twists | Predictive aim, **double patterns**, diagonal or sweeping threats. Simple back-and-forth movement no longer works |
| **Stage 4 (40–55 s)** | Rhythm and pressure | Staggered triple hits, **narrower safe space**, patterns that require dash or dodge timing |
| **Stage 5 (mastery)** | Voluntary expert goal | **Fake telegraphs followed by a cross hit**, four-hit bursts, short telegraph (0.38–0.45 s), **stricter survival floor such as 20%**. Every wave still has a **mathematically reachable safe path** |

- **Progression.** After a clear, offer `Next stage` in one click and save the best result (`%`) per stage. Show stage selection with difficulty badges (`Lv.1`–`Lv.5`) and clear status, so experienced players can start higher.
- **Add one new rule per stage**, then combine it with a known rule. Raising only speed or health gets repetitive.
- **Test lazy strategies.** Holding one button or standing still must not clear Stage 1.

---

## 7. Onboarding, flow, difficulty and telemetry checklist

**Onboarding**
- [ ] The first input works within 3 s, and the first success arrives within 15 s. [Default]
- [ ] Rules are shown through the level. No text box blocks the first round.
- [ ] A new player can state the goal after one failure.

**Flow**
- [ ] The game shows the cause of every failure.
- [ ] Safe and risky routes appear inside the same wave, so players choose difficulty through play.
- [ ] No difficulty dialog interrupts a run.
- [ ] After a failure, the next attempt starts in under 1 s.

**Difficulty**
- [ ] Every wave has a reachable safe path, confirmed by a bot.
- [ ] Each stage adds no more than one new rule.
- [ ] Standing still and holding one input both fail on Stage 1.
- [ ] First-try clear rates are compared with the targets in [Reference 16](./16-science-of-fun-and-player-psychology.md).

**Telemetry**
- [ ] `run_start` with stage, seed type and attempt number
- [ ] `run_end` with result, duration, cause and measured miss distance
- [ ] `retry` with delay after failure
- [ ] `stage_unlock`, `stage_select` and `quit` with the last failure count
- [ ] `share_open`, `share_done` and `challenge_opened` with stage match

Watch voluntary second runs, retry delay and quits after repeated failure. Playtest notes explain the numbers.

---

## 8. Game UI and readability

SaaS conventions such as white rounded cards, neutral chrome and centered explanation dialogs look foreign on top of a game. **[Reference 14](./14-game-art-and-ui-direction.md)** is the main guide for Gate G. The essentials are below.

1. **Open on the live game world.** The player and core verb stay visible on desktop and 390 px mobile.
2. **Make threats read before UI.** Keep the floor calm, then separate the player (`ΔL* ≥ 25`) and active threats (`ΔL* ≥ 30`). The HUD stays quieter than any threat.
3. **Place information in the right layer.** Object changes are **diegetic**, floor telegraphs are **spatial**, screen-edge pressure is **meta**, and exact numbers and system controls belong in the **HUD**. Use game-style SVG or sprite icons instead of emoji.
4. **Leave 250–400 ms of aftermath.** Show the final hit before the result appears, and accept retry input during that time.
