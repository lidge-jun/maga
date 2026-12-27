# Reference 05 — Rigging, Animation, Interaction and Game Feel (Web vs Native)

> Korean mirror: [05-rigging-interaction-and-gamefeel.ko.md](./05-rigging-interaction-and-gamefeel.ko.md)
>
> **Evidence labels.** **[Opened]** means the source was read for v1.4.0. **[Internal]** means a `koreauni-gta` measurement. **[Default]** means a MAGA tuning range that needs playtesting. Unlabeled paper and talk references come from earlier versions of this guide and were not re-read for v1.4.0.

Run `maga recipe game-feel` and `maga recipe juice-camera` for short copyable versions.

---

## 1. Rigging, skinning and crowds

### 1.1 AI auto-rigging (2025–2026)
- **UniRig** (VAST AI and Tsinghua, SIGGRAPH 2025, `VAST-AI-Research/UniRig`). Skeleton Tree Tokenization with Rig-XL (14K+) for humans, quadrupeds, monsters and machines.
- **SkinTokens / TokenRig** (VAST AI, 2026, `VAST-AI-Research/SkinTokens`). FSQ-CVAE tokens with RL, reported to improve skinning accuracy by 98–133%.
- **MagicArticulate and Puppeteer** (Seed3D, CVPR 2025 and NeurIPS Spotlight). Autoregressive skeletons from Articulation-XL (33K–48K) with geodesic diffusion skinning.
- **RigAnything** (SIGGRAPH TOG 2025) and **RigNet** (SIGGRAPH 2020 baseline).

Auto-rigging gives you a draft. Play every shipped action and check hands, face, weapons and joints before approval.

### 1.2 Retargeting and crowd rendering
- **Use one shared skeleton (`koreauni-gta`).** Retarget Mixamo, Tripo and VRM models to a **shared humanoid skeleton (52 bones or the VRM standard)**. Boarding, foot contact, combat and falls then behave the same way. Mixamo needs per-bone rest-pose offsets. Every platform keeps **at most 4 bones per vertex (`JOINTS_0`/`WEIGHTS_0`)**.
- **Use two crowd tiers to avoid the CPU skinning limit.**
  - `SkinnedMesh` CPU cost grows with bones × characters. For 400 characters, 12 bones cost ~5 ms and 48 bones exceed 16.6 ms. [Internal]
  - Render distant crowds (hundreds to 20,000) with baked **VAT (Vertex Animation Texture) or a pose `DataTexture` and `InstancedMesh` in one draw call**. Examples include *Zombies Per Minute*, *Where's Walter?* and the 420 NPCs in `koreauni-gta`. Promote only characters within **28 m** to a full rig and demote them at **31 m**, with a maximum of 8, 16 or 24 by quality level. Watch the 4096 px mobile texture limit.
- **Runtime IK and blending.** Combine `AnimationMixer` crossfades, an upper and lower body HFSM, and `CCDIKSolver` or FABRIK for feet and aiming. With VRM, watch the spring-bone `center` leak in `three-vrm #1915`.

---

## 2. Game feel numbers

| Element | Source or reference | MAGA starting range |
|---|---|---|
| **Hitstop** | `Endless Curse`, `koreauni-gta` | Light **0–50 ms (2–3 f)**, heavy **60–100 ms (4–6 f)**, boss or finisher **120–200 ms (7–12 f)**, minimum cooldown 250 ms. **Slow only game time to 0–8%. Rendering, UI, sound and camera shake keep running** [Default] |
| **Camera shake** | Squirrel Eiserloh, [GDC 2016 slides](http://www.mathforgameprogrammers.com/gdc2016/GDC2016_Eiserloh_Squirrel_JuicingYourCameras.pdf) [Opened] | `shake = trauma²` or `trauma³` × Perlin or Simplex noise, applied after the follow camera. **Use rotation only in 3D**, and translation plus rotation in 2D |
| **Coyote time and input buffer** | Celeste for the technique, `koreauni-gta` for ranges | Coyote **80–150 ms (5–10 f)**, jump or attack buffer **65–130 ms (4–8 f)**, corner correction, lower gravity at the peak [Default] |
| **Synchronized feedback** | Swink (2008), Jonasson and Purho (2012), Nijman (2013) | On the contact frame, fire `[hitstop + white flash (1–3 f) + Trauma² shake + knockback impulse + directional sparks + pitch-varied SFX]` together [Default] |
| **Particles and destruction** | `koreauni-gta` | For 50 explosions per second, use custom `Points` with shader timestamps (0.18 ms, 2 calls) or `three.quarks` (0.71 ms, 3 calls). Pool destroyed props (max 24) and restore them after 60 s or beyond 140 m [Internal] |

### What Celeste actually uses

These values come from the released [Player.cs](https://raw.githubusercontent.com/NoelFB/Celeste/master/Source/Player/Player.cs). [Opened]

| Technique | Verified value |
|---|---|
| Freeze on dash | 50 ms |
| Freeze on explosive launch | 100 ms |
| Coyote time | 100 ms |
| Variable jump hold | 200 ms |
| Dash duration | 150 ms |
| Upward and dash corner correction | 4 px each, in a 320×180 game |
| Half gravity near the peak | Below 40 px/s, with jump held |

The ranges above are wider than these numbers. Earlier versions credited the hitstop range to Sakurai and the coyote range to Thorson. The v1.4.0 review could confirm only the Celeste values, so treat the ranges as MAGA defaults. **A 50 ms light hit, 100 ms heavy hit and 100 ms coyote time satisfy both the Celeste reference and every MAGA range.**

Celeste's developer says its timing and position windows are ["fudged a tiny bit in the player's favor"](https://www.maddymakesgames.com/articles/celeste_and_forgiveness/index.html). [Opened] The article describes jump buffering without giving a number.

### 2.1 Coyote time, buffer and variable jump in a fixed step

Call `stepJump` from the fixed 60 Hz simulation. A press is consumed once, so holding the button cannot repeat the jump.

```ts
export interface JumpInput { pressed: boolean; held: boolean }
export interface JumpState { coyote: number; buffer: number; hold: number; vy: number }

export const JUMP = {
  coyote: 0.1, buffer: 0.1, hold: 0.2,        // seconds
  speed: 8, gravity: 28, peakSpeed: 1.2,      // meters, tune to your jump height
} as const;

export const createJump = (): JumpState => ({ coyote: 0, buffer: 0, hold: 0, vy: 0 });

/** Returns true on the tick the jump starts. y is up. */
export function stepJump(s: JumpState, input: JumpInput, grounded: boolean, dt: number): boolean {
  s.coyote = grounded ? JUMP.coyote : Math.max(0, s.coyote - dt);
  s.buffer = input.pressed ? JUMP.buffer : Math.max(0, s.buffer - dt);
  if (grounded && s.vy < 0) s.vy = 0;

  const started = s.buffer > 0 && s.coyote > 0;
  if (started) {
    s.vy = JUMP.speed;
    s.hold = JUMP.hold;
    s.buffer = 0;
    s.coyote = 0;
    return true;
  }

  s.hold = input.held ? Math.max(0, s.hold - dt) : 0;
  if (s.hold > 0 && s.vy > 0) return false;   // keep launch speed while held
  if (!grounded) {
    const nearPeak = input.held && Math.abs(s.vy) < JUMP.peakSpeed;
    s.vy -= JUMP.gravity * (nearPeak ? 0.5 : 1) * dt;
  }
  return false;
}
```

### 2.2 Hitstop that never freezes the interface

Drain hitstop in every state, including the aftermath. A timer that only runs during play can stay stuck after a failure.

```ts
export interface HitstopState { remaining: number; cooldown: number }

export function requestHitstop(h: HitstopState, ms: number): boolean {
  if (h.cooldown > 0) return false;
  h.remaining = Math.min(ms, 200) / 1000;
  h.cooldown = 0.25;
  return true;
}

/** Pass real dt. Use the return value for simulation only. UI, audio and shake keep real dt. */
export function stepHitstop(h: HitstopState, realDt: number, slow = 0.04): number {
  h.cooldown = Math.max(0, h.cooldown - realDt);
  if (h.remaining <= 0) return realDt;
  h.remaining = Math.max(0, h.remaining - realDt);
  return realDt * slow;
}
```

---

## 3. Web and native differences

| Area | Native OS | Web (WebGPU, JS, WASM) | Required web practice |
|---|---|---|---|
| **Input to display** | 5–15 ms (RawInput and MPO) | **40–70 ms** by default | `requestPointerLock({ unadjustedMovement: true })`, `e.getCoalescedEvents()`, WebGPU `alphaMode: 'opaque'`, `onSubmittedWorkDone` pacing |
| **Time step** | Dedicated simulation thread | Variable `requestAnimationFrame`, throttled in background tabs | **Glenn Fiedler fixed step (60 or 120 Hz)**, `dt <= 0.1s` clamp (`MAX_SUBSTEPS = 5`) and render interpolation |
| **Memory and GC** | Manual or arena allocation | V8 or JSC pauses disturb coyote and hitstop timing | **0 allocations of `new Vector3`, temporary arrays or Promises** in the hot loop (200-frame regression test in `koreauni-gta`), object pools, SoA `TypedArray`, WASM or Workers |
| **Audio sync** | <10 ms (WASAPI or CoreAudio) | HTML `<audio>` caused **12–14 s** iOS frame stalls [Internal] | Never use HTML `<audio>` for gameplay. Create **`new AudioContext({ latencyHint: 'interactive' })`** during loading and suspend it, resume on `pointerdown`, decode `AudioBuffer` in advance, and keep audio RNG separate from game RNG |

**Networked feel, including Roblox.** The client predicts windup, VFX, sound and hitboxes at once. The server validates against a 0.5–1.0 s position ring buffer for lag compensation, then confirms hitstop, knockback and invincibility.

---

## 4. Humanoid running and face quality (`humanoid: true` only)

> **Sources.** David Rosen (*Overgrowth*, GDC 2014), Willer et al. (2024, running stride, contact and flight), Prazak et al. (2011, foot-slide perception), Holden (IK unlock and blending), *Guilty Gear Xrd* (ellipsoid normal transfer), MacDorman et al. (2009, uncanny valley), Lee et al. (*Eyes Alive*), Three.js and WebGPU source, and `koreauni-gta` measurements.
>
> **Scope.** These rules apply when `assets/asset-manifest.json` declares a 3D character with `humanoid: true`. Toys, animals, vehicles and 2D games are exempt from the numeric humanoid gate. They still need human visual review, see [Reference 15](./15-patch-polish-and-world-integrity.md).

### 4.1 Natural third-person running (`GAIT_METRIC_OUT_OF_RANGE`)

A run can pass straight-line foot-slide and NaN checks and still look wrong. In `koreauni-gta`, an old 2.4 m constant stayed on a 3.42 m clip. The result was a fixed 3.98 m stride, 68% airtime, 15.9 cm of pelvis bob, a limp and three unsynchronized clocks. [Internal]

1. **Drive phase from distance.** Integrate **`phase += (speed * dt) / strideLength(speed)`** (Rosen, GDC 2014). **Feet and legs, footstep sound and dust, and camera bob share this one clock** (`singleClockSynced: true`).
2. **Scale stride with speed.** Raise stride and cadence together. Human reference values (Willer 2024) are below.
   - `2.78 m/s` has stride `1.02m`, `164 spm`, contact `0.228s`, flight `0.139s`
   - `3.89 m/s` has stride `1.38m`, `170 spm`, contact `0.190s`, flight `0.164s`
   - `5.00 m/s` has stride `1.68m`, `180 spm`, contact `0.162s`, flight `0.174s`
   - `6.11 m/s` has stride `1.88m`, `196 spm`, contact `0.144s`, flight `0.165s`
   - Separate jogging from walking on keyboard, and recompute the blend stride whenever a clip changes.
3. **Do not use Three.js `action.syncWith()` (`syncWithUsed: false`).** It copies **seconds** instead of normalized phase (0–1), so walk and run clips of different length drift apart. Set `action.time = normalizedPhase * clip.duration`.
4. **Stay inside the measured limits (`qa/character-metrics.json`).**
   - Foot slide becomes visible at 11–21 mm forward and 5–6 mm sideways (Prazak 2011), so keep **`footSlideForwardMm <= 10`** and **`footSlideLateralMm <= 5`**, including starts, stops and zigzag turns
   - **`airtimePct <= 45`**, which prevents a moon-walk bounce
   - **`pelvisBobCm <= 12`** (natural range 6–10 cm, with ballistic acceleration in flight)
   - **`kneeAsymmetryDeg <= 12`** between left and right half cycles, which catches limping
   - Foot IK unlock `0.2m`, IK blend half-life `0.1s`, body-to-capsule offset clamp `0.15m` (Holden). Lean the torso `6–10°` with an acceleration spring, counter-rotate the chest against `±9°` pelvis yaw, and clamp turn banking to `10–15°`. Do not overwrite the arms with a full cosine curve.
5. **Review it by eye.** Export an **8-frame side and three-quarter contact sheet** from the play camera, and have a person inspect it.

```ts
const STRIDE: ReadonlyArray<readonly [speed: number, stride: number]> = [
  [2.78, 1.02], [3.89, 1.38], [5.0, 1.68], [6.11, 1.88],
];

/** Linear interpolation between measured steps, clamped at both ends. */
export function stepLength(speed: number): number {
  if (speed <= STRIDE[0][0]) return STRIDE[0][1];
  for (let i = 1; i < STRIDE.length; i += 1) {
    const [s1, l1] = STRIDE[i];
    const [s0, l0] = STRIDE[i - 1];
    if (speed <= s1) return l0 + ((speed - s0) / (s1 - s0)) * (l1 - l0);
  }
  return STRIDE[STRIDE.length - 1][1];
}

/** One full cycle contains a left and a right step, so divide by two step lengths. */
export function advanceGait(phase: number, speed: number, dt: number): number {
  return (phase + (speed * dt) / (2 * stepLength(speed))) % 1;
}
```

The reference table lists the distance covered per step, since speed × 60 ÷ `spm` gives the same values. If your clip stride covers a full left and right cycle, use the full cycle length in the denominator. Mixing the two doubles the animation speed.

### 4.2 Humanoid face quality (`FACE_QUALITY_DEFECT`)

1. **Do not decimate the near model (`nearLodMesh != "lod1"`).** Within the near range (for example `< 28m`), a `.lod1.glb` without face protection tears the face. Use `lod0` near the camera and protect face and head vertex groups when building `lod1` ([`adapters/openmodeling.md`](../adapters/openmodeling.md)).
2. **Build real eyes, lids and jaw, and add blinking.** Do not paint eyes over closed lids on one fused mesh or reuse blink patches with UVs from an old model. Separate eyes and lids or use blend shapes. Blink `~17` times per minute at rest and `~26` in conversation, and add small gaze shifts (90% of saccades are `< 15°`, *Eyes Alive*).
3. **Keep face texture density (`faceUvTexelsPerCm >= 12`).** A face that receives less than 1% of the atlas turns blurry up close. Give it a separate island or head material with **`>= 12 texels/cm`**.
4. **Transfer face normals (`computeVertexNormalsOnFace: false`).** Recomputed average normals create dark bands on stylized noses and cheeks (*Guilty Gear Xrd*). Transfer normals from an ellipsoid or smooth proxy, and never call `computeVertexNormals()` on the face at run time.
5. **Wire the skin shader (`skinShaderWired: true`) and set the toon ramp.** Confirm that skin, eye and hair shaders reach the player and NPC materials. Three.js WebGPU `MeshToonNodeMaterial` fixes its light boundary at `N·L = 0.4`, so supply an explicit `gradientMap` (`NearestFilter`, `NoColorSpace`).
6. **Get human approval (`HUMAN_VISUAL_SIGN_OFF_PENDING`).** Render **8 yaw angles × 2 camera heights × 5 light angles, plus silhouettes, a blurred thumbnail and blink × expression combinations** under game lighting. An agent cannot approve its own work. Until a person approves it, report `NOT RUN: human visual sign-off`.

---

## 5. Third-person camera and vehicle transitions

These rules come from defects found in `koreauni-gta`. [Internal]

1. **Keep collision zoom smoothing.** Applying `min()` right after damping cancels the smoothing and makes the camera jump (`camera.ts:195-196`). Zoom in fast, zoom out slowly, and do not clamp the damped result.
2. **Match camera and character timing.** A camera that snaps in one frame while the character boards over `0.55s` feels wrong (`camera.ts:127-128`). Use the same duration for position and FOV.
3. **Do not auto-align while reversing.** Alignment to velocity flips the camera by 180° when `forwardSpeed < 0` and tangles steering (`camera.ts:154-157`). Disable or strongly reduce it in reverse.
4. **Limit entry speed and explain a blocked exit.** Check relative speed before boarding. If a wall blocks the exit, show a message, play a sound or use the opposite door.

---

## 6. Controls, onboarding and telemetry checklist

**First 30 seconds**
- [ ] The first useful input works within 3 s of the game appearing, with no tutorial dialog. [Default]
- [ ] Every input shows a visible response on the next rendered frame.
- [ ] The first obstacle teaches one action and forgives mistakes.
- [ ] Touch, keyboard and gamepad each reach the same action.

**Feel**
- [ ] Input one tick inside the coyote and buffer windows succeeds, and one tick outside fails.
- [ ] A held or repeated key cannot trigger a second jump, purchase or hit.
- [ ] `blur`, `pointercancel` and pause release every held input.
- [ ] Hitstop, pose, sound and shake start on the same tick.
- [ ] Reduce Motion turns off shake and flashes and leaves the hit readable.
- [ ] The same seed and inputs give the same result with effects on or off.

**Difficulty**
- [ ] Tighten one window at a time. Never shrink forgiveness and speed up hazards in the same stage.
- [ ] Check that a skilled player can clear every pattern at the tightest setting.

**Telemetry**

| Event | Fields | Question it answers |
|---|---|---|
| `first_input` | ms since first frame, device | Do players find the controls? |
| `jump_rejected` | ms late, ms early, grounded | Are forgiveness windows too short? |
| `hit` | tier, hitstop ms, frame time | Does feedback hold up on slow devices? |
| `stuck_or_rescue` | position, action | Where does movement break? |
| `settings_changed` | reduce motion, shake, sensitivity | Is the default too strong? |

Collect only what you need, and follow the privacy rules of the platform and region.

---

## Related guides
- Research behind difficulty, near-misses and feedback strength is in [Reference 16](./16-science-of-fun-and-player-psychology.md).
- Springs, squash and stretch, camera code and layered audio are in [Reference 17](./17-prototype-to-studio-quality-up-playbook.md).
