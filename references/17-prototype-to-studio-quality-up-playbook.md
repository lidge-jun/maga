# Reference 17 — Prototype to Studio Quality-Up Playbook

> Korean mirror: [17-prototype-to-studio-quality-up-playbook.ko.md](./17-prototype-to-studio-quality-up-playbook.ko.md)
>
> **Purpose.** Raise a playable greybox to a cohesive, polished game in small steps, with a test at the end of each step.

**Evidence labels**
- **[Opened]** means the source page, paper, slides or code was read.
- **[Default]** means a MAGA starting value that needs playtesting.

Art direction comes from [Reference 14](./14-game-art-and-ui-direction.md). Short copyable versions are available through `maga recipe game-feel`, `juice-camera`, `i2i-sprite-ui`, `3d-stylized` and `audio-layering`.

**Fix in this order.** Controls → readability → impact timing → failure and retry → audio → cohesive art → decoration.

---

## 1. Visual upgrade ladder

Finish one level before you start the next. Added detail makes an unreadable scene harder to fix.

| Level | 2D and 2.5D | 3D | Exit test |
|---|---|---|---|
| **0. Greybox** | Flat shapes with the final camera and hitboxes | Primitives with the final camera and scale | Someone retries by choice with no art |
| **1. Readable** | Three value groups for background, play space, and actors or threats | The same groups with distinct silhouettes | A 360 px grayscale thumbnail of the busiest frame still shows player, threat and goal |
| **2. Cohesive** | One style anchor drives the backdrop, characters and UI | One language for materials, bevels and light | No asset looks imported from another game |
| **3. Polished** | Expressions, secondary motion and contact shadows | Rim light, reflections, edge wear and camera response | Idle, action, failure and retry all look authored |

### Checks for each level

**Level 0 to 1**
- [ ] Actors differ from their local background by `ΔL* ≥ 20`. [Default] Release targets in Reference 14 are 25 for the player and 30 for active threats.
- [ ] Meaningful non-text graphics reach **3:1 contrast** with adjacent colors, following [WCAG 2.2](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html). [Opened] The criterion covers interface components and graphics needed to understand content. MAGA also uses it as a floor for threats.
- [ ] Every threat reads without color.

**Level 1 to 2**
- [ ] One approved anchor image or scene exists.
- [ ] Light direction, line weight, edge treatment and texture density match across a contact sheet.
- [ ] Buttons and HUD come from the world's materials.

**Level 2 to 3**
- [ ] Idle, effort, danger, failure and recovery have distinct poses or expressions.
- [ ] Every actor has a contact shadow.
- [ ] Reduce Motion and low-end settings still look complete.
- [ ] A person has reviewed desktop and 390 px captures.

### Shadows and silhouettes

Valve's [*Team Fortress 2* paper](https://cdn.fastly.steamstatic.com/apps/valve/2007/NPAR07_IllustrativeRenderingInTeamFortress2.pdf) says shadows "go to cool, not black" and silhouettes are emphasized "with rim highlights rather than dark outlines". [Opened] Use both ideas as a starting point, then follow your own game's light.

---

## 2. 2D and 2.5D recipe with one style anchor

The workflow below is a MAGA default, used for the illustrated example games. It reduces drift. It does not remove the need to inspect each frame.

### 2.1 Order of work
1. **Approve the backdrop first.** It sets light, palette, line and texture for everything else.
2. **Ground characters in the backdrop.** Use it as the `i2i` reference for the character sheet.
3. **Create expressions from the approved character and the original anchor.** Returning to the original each time limits accumulated drift.
4. **Create one UI sprite sheet from the same anchor.** Include buttons, HUD frame, icons and result object.
5. **Remove the background, clean the edges and check pivots.**
6. **Assemble a contact sheet** at play size with every expression, direction and button state.
7. **Record generator, license and disclosure** for each file, as described in [Reference 03](./03-modeling-hybrid-pipeline.md).

Many directions and equipped items increase drift. Compare the cost with a sheet baked from a rigged 3D model before you generate dozens of frames.

### 2.2 Remove a white matte

Flood-fill from the image border. This keeps white eyes and highlights inside the figure. Feather alpha by 1 px, then remove the white color left in the edge with **`F = (C - (1 - a)) / a`**, clamped to 0–1.

```ts
// rgba is ImageData.data from an opaque image on a near-white background. It is edited in place.
export function removeWhiteMatte(rgba: Uint8ClampedArray, w: number, h: number, near = 244): void {
  const bg = new Uint8Array(w * h);
  const stack: number[] = [];
  const visit = (x: number, y: number): void => {
    if (x < 0 || y < 0 || x >= w || y >= h) return;
    const p = y * w + x;
    if (bg[p]) return;
    const i = p * 4;
    if (rgba[i] < near || rgba[i + 1] < near || rgba[i + 2] < near) return;
    bg[p] = 1;
    stack.push(p);
  };
  for (let x = 0; x < w; x += 1) { visit(x, 0); visit(x, h - 1); }
  for (let y = 0; y < h; y += 1) { visit(0, y); visit(w - 1, y); }
  while (stack.length > 0) {
    const p = stack.pop() as number;
    const x = p % w;
    const y = (p - x) / w;
    visit(x + 1, y); visit(x - 1, y); visit(x, y + 1); visit(x, y - 1);
  }

  for (let y = 0; y < h; y += 1) {
    for (let x = 0; x < w; x += 1) {
      const p = y * w + x;
      const i = p * 4;
      if (bg[p]) { rgba[i + 3] = 0; continue; }
      let solid = 0;
      let count = 0;
      for (let dy = -1; dy <= 1; dy += 1) {
        for (let dx = -1; dx <= 1; dx += 1) {
          const nx = x + dx;
          const ny = y + dy;
          if (nx < 0 || ny < 0 || nx >= w || ny >= h) continue;
          count += 1;
          solid += bg[ny * w + nx] ? 0 : 1;
        }
      }
      const a = solid / count;                       // 1 px feather
      if (a < 1) {
        for (let c = 0; c < 3; c += 1) {
          const C = rgba[i + c] / 255;
          rgba[i + c] = 255 * Math.min(1, Math.max(0, (C - (1 - a)) / a));
        }
      }
      rgba[i + 3] = 255 * a;
    }
  }
}
```

- White clothing that touches the background can be removed by mistake. Generate those characters on a contrasting flat color and adapt the formula, or request native transparency.
- Check the result on black, white and the real backdrop.

### 2.3 Textured buttons with stable text

Keep image, rotation and filter on `::before`. The text stays on an untransformed element.

```css
.game-btn {
  position: relative;
  isolation: isolate;
  border: 0;
  background: none;
}
.game-btn::before {
  content: "";
  position: absolute;
  inset: 0;
  z-index: -1;
  background: url("./ui/button.webp") center / 100% 100% no-repeat;
  transform: rotate(-1.5deg);
  filter: drop-shadow(0 3px 0 rgb(0 0 0 / 0.4));
}
.game-btn:active::before { transform: rotate(-1.5deg) scale(1.04, 0.92); }
.game-btn:focus-visible { outline: 3px solid currentColor; outline-offset: 4px; }
```

`isolation: isolate` keeps the negative `z-index` inside the button. Some projects have used this layout after text disappeared under GPU-composited filters. That browser bug was not reproduced for this guide, so treat the pattern as a precaution.

### 2.4 Depth [Default]
- **Parallax.** Start at 0.1–0.2 for far layers, 0.4–0.6 for middle layers, 1.0 for play space and 1.1–1.3 for foreground.
- **Contact shadow.** As an object rises, widen the shadow and lower its opacity.

### 2.5 Expressions with hysteresis

Drive expressions from real danger. The exit threshold sits below the entry threshold, which prevents flicker.

```ts
export type Mood = 'idle' | 'effort' | 'panic';

export function nextMood(current: Mood, danger: number): Mood {
  if (current === 'panic') return danger < 0.65 ? 'effort' : 'panic';
  if (danger > 0.8) return 'panic';
  if (current === 'effort') return danger < 0.3 ? 'idle' : 'effort';
  return danger > 0.45 ? 'effort' : 'idle';
}
```

Add a separate `aftermath` pose when the run ends.

### 2.6 Squash, stretch and springs

*Celeste* sets jump scale to `(0.6, 1.4)` and returns each axis to 1 at `1.75` units per second, which takes about 229 ms. [Opened, [Player.cs](https://raw.githubusercontent.com/NoelFB/Celeste/master/Source/Player/Player.cs)]

For hair, straps and UI, use a damped spring. A damping ratio below 1 overshoots, and a ratio of 1 settles without oscillation. The solution below follows [Juckett's derivation](https://www.ryanjuckett.com/damped-springs/) [Opened] and stays stable at any time step. Try a ratio of 0.35–0.5 for hanging objects and 0.8–1.0 for UI. [Default]

```ts
export interface Squash { x: number; y: number }

const approach = (value: number, target: number, max: number): number =>
  value < target ? Math.min(target, value + max) : Math.max(target, value - max);

export const onJump = (s: Squash): void => { s.x = 0.6; s.y = 1.4; };

export function recoverSquash(s: Squash, dt: number): void {
  s.x = approach(s.x, 1, 1.75 * dt);
  s.y = approach(s.y, 1, 1.75 * dt);
}

export interface Spring { pos: number; vel: number }

// omega is angular frequency in radians per second. ratio is limited to 0..1.
export function stepSpring(s: Spring, target: number, omega: number, ratio: number, dt: number): void {
  const z = Math.min(1, Math.max(0, ratio));
  const y = s.pos - target;
  const v = s.vel;
  if (z > 0.9999) {
    const e = Math.exp(-omega * dt);
    const k = v + omega * y;
    s.pos = target + (y + k * dt) * e;
    s.vel = (v - k * omega * dt) * e;
    return;
  }
  const a = z * omega;
  const b = omega * Math.sqrt(1 - z * z);
  const e = Math.exp(-a * dt);
  const c = Math.cos(b * dt);
  const n = Math.sin(b * dt);
  s.pos = target + e * (y * c + ((v + a * y) / b) * n);
  s.vel = e * (v * c - ((a * v + omega * omega * y) / b) * n);
}
```

Apply these values to the visual node only. Hitboxes keep their simulation size.

---

## 3. Stylized 3D recipe

### 3.1 Rim light

The TF2 paper masks rim highlights with a Fresnel term, "typically just" **`(1 - n·v)^4`**. Its ambient rim also uses `n·u`, limited to positive values, so upward-facing surfaces receive more light. [Opened]

```glsl
// N, V and UP are normalized and in the same space.
float fresnel = pow(1.0 - clamp(dot(N, V), 0.0, 1.0), 4.0);
float upward  = max(dot(N, UP), 0.0);
color += rimColor * rimMask * fresnel * upward;
```

This is the ambient part only. The full TF2 shader also adds broad Phong rim highlights from scene lights. Use `rimMask` to keep the rim off eyes, mouths and deep folds.

### 3.2 Environment light and tone mapping

Metals need something to reflect. Build a prefiltered environment with [`PMREMGenerator`](https://threejs.org/docs/pages/PMREMGenerator.html) and assign it to `scene.environment`. [Opened]

Choose the tone mapper before you tune colors. [Khronos PBR Neutral](https://raw.githubusercontent.com/KhronosGroup/ToneMapping/main/PBR_Neutral/README.md) is designed for faithful base color, so it suits games that rely on color signals. [Opened] Compare it with AgX or ACES on the same frame when mood matters more.

```ts
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

export function setupStylizedLight(renderer: THREE.WebGLRenderer, scene: THREE.Scene): () => void {
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.toneMappingExposure = 1;
  renderer.shadowMap.enabled = true;

  const pmrem = new THREE.PMREMGenerator(renderer);
  const env = pmrem.fromScene(new RoomEnvironment(), 0.04);
  scene.environment = env.texture;
  pmrem.dispose();

  // Warm key and cool fill. Shadows move toward blue and stay above black.
  const key = new THREE.DirectionalLight(0xfff0d8, 2.4);
  key.position.set(4, 7, 5);
  key.castShadow = true;
  const fill = new THREE.HemisphereLight(0x9db8ff, 0x5a5270, 0.7);
  scene.add(key, fill);

  return () => {
    scene.remove(key, fill);
    scene.environment = null;
    env.dispose();
  };
}
```

Light colors and intensities are defaults. The WebGPU renderer uses its own `PMREMGenerator` import from `three/webgpu`.

### 3.3 Camera shake and follow

[Eiserloh's GDC 2016 slides](http://www.mathforgameprogrammers.com/gdc2016/GDC2016_Eiserloh_Squirrel_JuicingYourCameras.pdf) recommend the following. [Opened]
- Keep `trauma` in 0–1, add 0.2 or 0.5 per event and reduce it linearly.
- Use `trauma²` or `trauma³` as shake strength with smooth noise.
- Use translation and rotation in 2D. In 3D, use **rotation only**.

The slide example of 30%, 60% and 90% trauma giving 3%, 22% and 73% shake matches `trauma³`. Squaring gives 9%, 36% and 81%.

The slides also call a follow weight of 0.1 per frame at 60 FPS "reasonably fast". The frame-rate-independent form is **`1 - exp(-6.32 * dt)`**, since `-60 × ln(0.9)` is about 6.32. The conversion is MAGA's calculation.

```ts
const hash = (n: number): number => {
  const s = Math.sin(n * 127.1) * 43758.5453;
  return (s - Math.floor(s)) * 2 - 1;
};

// Smooth value noise in -1..1.
export function noise1(t: number, seed: number): number {
  const i = Math.floor(t);
  const f = t - i;
  const u = f * f * (3 - 2 * f);
  return hash(i + seed * 57) * (1 - u) + hash(i + 1 + seed * 57) * u;
}

export class CameraShake {
  private trauma = 0;
  private time = 0;
  constructor(private readonly maxRad = 0.06, private readonly decayPerSec = 1.2, public reduceMotion = false) {}

  add(amount: number): void { this.trauma = Math.min(1, this.trauma + amount); }

  // Call with real dt after the follow camera. Add the result to camera rotation in 3D.
  step(dt: number): { pitch: number; yaw: number; roll: number } {
    this.time += dt;
    const shake = this.reduceMotion ? 0 : this.trauma ** 2 * this.maxRad;
    this.trauma = Math.max(0, this.trauma - this.decayPerSec * dt);
    const t = this.time * 18;
    return { pitch: shake * noise1(t, 1), yaw: shake * noise1(t, 2), roll: shake * noise1(t, 3) };
  }
}

export const follow = (current: number, target: number, dt: number, rate = 6.32): number =>
  current + (target - current) * (1 - Math.exp(-rate * dt));
```

### 3.4 Animation principles for play

Cooper's [game version of the 12 animation principles](https://www.gameanim.com/2019/05/15/the-12-principles-of-animation-in-video-games/) explains several useful trade-offs. [Opened]

| Principle | Game use |
|---|---|
| **Anticipation** | Keep player windup short. NPC telegraphs are "desirably longer" because players must read them |
| **Follow-through and overlap** | Return control early. Let the remaining motion play if there is no new input |
| **Squash and stretch** | Show speed and impact on the visual mesh while collision stays stable |
| **Staging** | Use level, light and pose to direct attention without taking over the camera |
| **Timing** | Match larger effects with longer anticipation to create risk and reward |
| **Appeal** | Check silhouettes from the play camera |

For each enemy attack, combine a ground shape, a body pose and a sound. [Default]

---

## 4. Timing, forgiveness and juice

The verified values come from *Celeste*'s released [Player.cs](https://raw.githubusercontent.com/NoelFB/Celeste/master/Source/Player/Player.cs). Its developer says these windows are ["fudged a tiny bit in the player's favor"](https://www.maddymakesgames.com/articles/celeste_and_forgiveness/index.html). [Opened]

| Technique | Verified in *Celeste* | Starting range [Default] |
|---|---|---|
| Light hitstop | **50 ms** freeze on dash | 35–65 ms |
| Heavy hitstop | **100 ms** freeze on explosive launch | 80–140 ms |
| Coyote time | **100 ms** | 80–120 ms |
| Variable jump hold | **200 ms** | 150–220 ms |
| Dash | **150 ms** | 120–180 ms |
| Corner correction | **4 px** at 320×180 | About 2% of view height |
| Jump peak | Half gravity below 40 px/s while jump is held | Tune to jump height |
| Jump buffer | Described with no number | 65–130 ms |
| Player windup | None | 30–80 ms light, 100–200 ms heavy |

A 50 ms light hit and a 100 ms heavy hit fit every range in References 05, 14 and 17.

- **Start impact feedback on one tick.** Fire hitstop, pose, sound, shake and particles together.
- **Set an effect budget.** In a study of 3,018 players, both none and extreme juiciness performed worse than medium and high. See [Reference 16](./16-science-of-fun-and-player-psychology.md).
- **Keep forgiveness out of competitive disputes.** In multiplayer, the server needs the same rules.

### Failure and retry [Default]
1. Hold the failure pose for 300–400 ms and **accept retry input immediately**.
2. Show the result as an object from the world, such as a ticket or receipt.
3. Print the real measured miss, such as "4.2 cm short".
4. Reset state in memory. Aim for under 100 ms from retry input to a controllable frame, with no page reload or asset decoding.

---

## 5. Layered hit sound

Combine a short click, a pitched body and a burst of air. Raise the body by one semitone per combo step, up to 12, and reset it after a miss. [Default]

Vary repeated sounds by up to ±5% so they do not sound mechanical. A semitone is about 5.9%, so the body uses only ±1% during a combo. Larger variation would blur the rising scale.

```ts
export interface HitOptions { combo?: number; power?: number; random?: () => number }

const spread = (random: () => number, amount: number): number => 1 + (random() * 2 - 1) * amount;

export function createNoise(ctx: BaseAudioContext, seconds = 0.4): AudioBuffer {
  const buffer = ctx.createBuffer(1, Math.ceil(ctx.sampleRate * seconds), ctx.sampleRate);
  const data = buffer.getChannelData(0);
  for (let i = 0; i < data.length; i += 1) data[i] = Math.random() * 2 - 1;
  return buffer;
}

export function playHit(ctx: BaseAudioContext, out: AudioNode, noise: AudioBuffer, options: HitOptions = {}): void {
  const { combo = 0, power = 1, random = Math.random } = options;
  const t = ctx.currentTime;
  const scale = 2 ** (Math.min(Math.max(combo, 0), 12) / 12);

  const layer = (
    source: AudioScheduledSourceNode, type: BiquadFilterType,
    frequency: number, peak: number, decay: number, length: number,
  ): void => {
    const filter = ctx.createBiquadFilter();
    const gain = ctx.createGain();
    filter.type = type;
    filter.frequency.value = frequency;
    gain.gain.setValueAtTime(peak * Math.min(1, Math.max(0, power)), t);
    gain.gain.setTargetAtTime(0, t, decay);
    source.connect(filter).connect(gain).connect(out);
    source.start(t);
    source.stop(t + length);
  };
  const burst = (): AudioBufferSourceNode => {
    const source = ctx.createBufferSource();
    source.buffer = noise;
    source.playbackRate.value = spread(random, 0.05);
    return source;
  };

  layer(burst(), 'highpass', 3000, 0.25, 0.004, 0.03);          // click

  const body = ctx.createOscillator();
  const pitch = scale * spread(random, combo > 0 ? 0.01 : 0.05);
  body.type = 'triangle';
  body.frequency.setValueAtTime(220 * pitch, t);
  body.frequency.exponentialRampToValueAtTime(110 * pitch, t + 0.12);
  layer(body, 'lowpass', 2400, 0.4, 0.05, 0.35);                // pitched body

  layer(burst(), 'bandpass', 900, 0.18, 0.03, 0.2);             // air
}
```

- Create the noise buffer once. Resume the context on the first user gesture.
- Keep this random source separate from gameplay RNG, so sound never changes a replay.
- An exponential ramp cannot reach zero, so the gain uses `setTargetAtTime`.
- Route sounds through one bus with a limiter, and listen on phone speakers.
- No developer source was found for rising combo pitch in *Peggle* or *Balatro*. Do not credit either game for this technique.

---

## 6. Why does my game feel cheap?

These diagnoses are MAGA's synthesis of the sources above. Start with the first matching symptom.

| # | Symptom | Likely cause | First fix |
|---|---|---|---|
| 1 | **Controls feel floaty** | Constant gravity, slow acceleration and no forgiveness | Variable jump, faster falling, 100 ms coyote time and an input buffer |
| 2 | **The picture looks flat** | Everything shares one value range and shadows are black | Regroup into three value layers, cool the shadows, add rim and contact shadows |
| 3 | **Hits feel weightless** | Feedback starts on different frames | Fire hitstop, pose, sound and shake on one tick |
| 4 | **Impacts cause nausea** | Random jitter, or translation shake in 3D | Smooth noise, `trauma²`, rotation only and Reduce Motion |
| 5 | **Metal looks black or plastic** | No environment reflections and uniform roughness | Add a PMREM environment and vary roughness |
| 6 | **Color signals look washed out** | Tone mapper chosen after the palette | Compare Neutral and AgX on one frame, then retune |
| 7 | **It looks like a web app** | Rounded cards, thin icons and system fonts | Build UI from world materials and move status into objects |
| 8 | **The idle screen feels dead** | One synchronized loop | Add breathing, blinking and secondary springs with offset phases |
| 9 | **Audio becomes tiring** | One identical sample | Layer click, body and air, vary pitch and cap loudness |
| 10 | **Failure feels empty** | The result card covers the moment | Hold the pose, show the measured miss and allow instant retry |

If difficulty feels dull, more polish will not help. Return to the stage ladder in [Reference 13](./13-viral-fun-and-idea-to-playable.md).

---

## 7. Release review

- [ ] Compare before and after captures at the same moment and size.
- [ ] Play with sound off, then with the screen in grayscale.
- [ ] Play with Reduce Motion on.
- [ ] Test on a mid-range phone at 390 px and listen through its speaker.
- [ ] Confirm that the same seed and inputs give the same result with effects on and off.
- [ ] Run `maga verify --project . --ship`.
- [ ] Ask someone who did not build the game to review it. Until then, report `NOT RUN: human visual sign-off`.

Studio quality here means consistent decisions and careful checks. The ladder does not guarantee a commercial result, and automated checks cannot approve beauty or fun.
