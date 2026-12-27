# Reference 14 — Game Art Direction, Visual Readability and Anti-Slop UI

> Korean mirror: [14-game-art-and-ui-direction.ko.md](./14-game-art-and-ui-direction.ko.md)
>
> **Core principle.** This guide gives **questions, checks and defect signals**. It does not offer a menu of finished palettes, fonts or styles. A fixed menu pushes AI toward the same screen every time. Derive each visual decision from **this game's core verb and material**.
>
> Numeric thresholds are MAGA starting values unless a source is linked. For step-by-step production, see [Reference 17](./17-prototype-to-studio-quality-up-playbook.md).

---

## 1. Five direction rules

1. **Write one rule that makes sense only in this game, and derive the look from it.**
2. **Describe in one line the obvious screen anyone would imagine first.** If you cannot explain which scene or rule changed in your final version and why, start again. A new color is not a new direction. Use genre research to learn conventions and facts. Do not copy a look.
3. **Plan the start, first input, escalation, failure and retry as one flow.** Scrolling plays a web page, and **player input plays a game**. For each state change, decide *what stays, what changes and what the player learns*.
4. **Show only what the player needs for the current decision.** Consider placing it inside the world first, and use whichever version reads faster.
5. **Check the busiest moment at real play size.** If the player, danger and goal cannot be told apart within 1 second, fix that before adding decoration.

---

## 2. Web and SaaS rules that harm games

Copying dashboard rules into a game produces **a gray admin panel on top of a game scene**.

| Item | Web or SaaS UI | Game design |
|---|---|---|
| **Main interface** | Panels and buttons | **The game world.** The HUD supports information the world cannot show |
| **Hierarchy** | Reading order from top to bottom | **Reaction time.** Threat → player → goal → reward → background |
| **Neutral colors** | Neutral buttons and toolbars | **Keep the playfield calm** so actors and threats stand out. Take UI material from the game and keep it **quieter than threats**. Limit neutral system chrome to settings and pause menus |
| **Color** | One restrained accent | Color signals enemies, danger, rewards and factions. **Give each color one meaning, and use the same color for the same meaning.** Add **at least two of shape, motion, value and sound** for color-blind players |
| **Motion** | Minimal | Impact, windup, hitstop and shake are physical responses to input. Remove only **meaningless decoration**. Provide a **Reduce Motion setting** for shake and flashes, and keep **full-screen flashes to 3 per second or fewer (WCAG limit)** |
| **First screen** | Persuade with title, copy and CTA | **Let people touch the game quickly.** Avoid landing-page paragraphs and centered pop-ups. Show the living world and player immediately |
| **Review target** | Static page screenshot | **The most crowded threat moment at real play size (desktop and 390 px mobile)** |
| **Accessibility tree** | ARIA on every DOM element | It does not map to objects inside a canvas. **Titles, menus, settings, pause and result screens still need keyboard focus and ARIA** |

---

## 2.5 Game UI in HTML is still game UI

Because web games use JS, HTML and CSS, agents tend to place **Notion, Tailwind or Shadcn-style buttons and modals** on top of the scene. Even a beautiful background then looks like a game canvas inserted into a web page.

### Five patterns to ban before you start (`UI_WEB_APP_CHROME`)
1. **White rounded modal ("card inside a card").** Do not wrap a receipt, scoreboard or character in another flat dialog with `border-radius`.
2. **Pill badges.** Do not place `TIME UP`, `CLEAR` or `STAGE 2` in a `border-radius: 999px` capsule in the corner.
3. **Segmented web toolbar.** Do not join 4–5 text and icon buttons, such as `Sound | Shake | Stage | Retry`, in one rounded bar. It also gets cut off in narrow windows.
4. **Smooth single-color CSS buttons with thin 1.5 px icons.** They clash with brushed, pixel or 3D textures. Lucide and Feather-style line icons have the same problem.
5. **Web-form button layout.** Do not print `(R)` keyboard hints inside a button or leave one button, such as `Receipt PNG`, alone on a second line.

### How to build game UI in HTML
- **Remove the outer modal and show the object.** A physical item from the world appears directly on screen.
- **Use 9-slice sprites or frames from the same art pipeline.** Make buttons and HUD frames with the same process as backgrounds and characters, such as an `i2i` UI sheet, pixel-art 9-slice, or textured canvas and SVG frames. Apply them with CSS `border-image` 9-slice or sprite layers.
- **Match icon style and add physical response.** Use custom or sprite icons that match the game's line weight and texture. On hover and press, combine **squash, slight tilt and a stamp or switch sound** with the color change.
- **Break up the toolbar.** Show **one pause icon** that opens a small overlay in the game's material for sound and shake, or keep 1–2 small floating tokens.

### Three example conversions (*do not copy these, derive your own*)
- **Hand-drawn diorama.** Replace the white modal with a torn paper receipt or note lying at an angle on the desk. Buttons are 9-slice masking tape or rubber stamps in the same gouache style.
- **Retro pixel arcade.** Replace smooth CSS boxes with 9-slice metal or stone frames at matching pixel density, a 1 px or 2 px pixel font and 2-frame press sprites.
- **Sci-fi tactics or simulation.** Replace web cards with chamfered instrument panels or a diegetic visor frame and physical toggle sounds.

---

## 3. Derivation chain

Derive each visual decision from the one before it.

```text
Core verb
  → change the verb makes to an object or the world
    → material and visible damage
      → light that best reveals the material
        → value roles across three layers
          → camera that leaves room to react
            → UI material quieter than the world
              → typography and sound
```

> **Keep the material consistent.** When an idea calls for a texture, carry the same light and density through backgrounds, objects, HUD and type. A single flat area left for convenience looks more unnatural than a simpler consistent style.

### Three examples of the reasoning (*do not copy these*)
- **Verb: "slide to avoid being sliced."** The body is cut along a line and loses area. Darken the floor to a mid tone, contrast it with a bright body and sharp cut, and separate the value and roughness of the cut face from the outer surface.
- **Verb: "locate enemies by sound in the dark."** Footsteps spread as waves. Keep the background at very low contrast, reveal silhouettes only when a wave reaches them, and show distance through wave spacing instead of HUD numbers.
- **Verb: "balance heavy cargo between two people."** The object sags and cracks with tilt and load. Show durability through sag angle, cracks and creaking pitch, and mark the safe unloading area with a floor pattern.

---

## 4. Three-layer value separation

Assign **grayscale value (luminance `L*`)** before choosing colors or textures.

| Layer | Role | Starting target *(tune from here)* |
|---|---|---|
| **Background** | Mood and depth | Narrow value range, low detail, no outline stronger than the player |
| **Playfield (midground)** | Walkable space and rule boundaries | One stable mid tone, with texture contrast lower than actor contrast |
| **Foreground** | Player, threats, rewards and interaction | **Player vs floor `ΔL* ≥ 25`**, **active threat vs floor `ΔL* ≥ 30`** |

- **Measure rendered pixels.** Lighting, metalness and tone mapping change the albedo hex value.
- **Squint test.** Convert a real capture to linear grayscale luminance at about 360 px wide. **Player, threat and safe space** should be distinct at once. Use **the frame with the most threats**, since a calm frame hides problems.
- **Redundant channels.** Every active threat uses **at least two of shape, motion, value, position and sound** besides color, and at least one must be visual.
- **Fix in this order.** ① Floor value, ② actor value, ③ rim light and contact shadow, ④ outline as the last resort.

An early greybox may start from `ΔL* ≥ 20`, as described in [Reference 17](./17-prototype-to-studio-quality-up-playbook.md). Use the 25 and 30 targets above for release.

---

## 5. Four UI layers (Diegetic, Spatial, Meta, Non-Diegetic)

Two questions decide the layer. Does the information exist **in the game's fiction**, and does it exist **in the game's space**?

| Layer | In fiction | In space | Examples |
|---|---|---|---|
| **Diegetic** | Yes | Yes | A body that is cut or cracked, marks on the floor, character expression or pose |
| **Spatial** | No | Yes | Floor telegraph, impact ring, marker above a head |
| **Meta** | Yes | No | Raindrops, heat or dirt at the screen edge. Keep the center clear |
| **Non-diegetic (HUD)** | No | No | Exact values (%, distance, score), mute, pause and settings |

### Seven placement rules (use the first match)
1. **System functions** such as pause, mute and accessibility → `non-diegetic` HUD or menu
2. A warning that needs a **reaction within 1 second** and belongs to **one place** → `spatial` signal at that place
3. A visible **object or character changing state** → `diegetic` change on that object
4. An **exact number** that changes a decision → `non-diegetic` HUD, paired with a diegetic change where possible
5. **Overall condition or environmental pressure** → `meta`, with the center view clear
6. Information needed **only between rounds** → title or result screen
7. Anything else → **remove it**

- **Do not repeat events in a toast.** A large on-screen event such as a hit or cut, or a number that just updated, needs no message. Use toasts for changes that are easy to miss, such as **a new pattern or stage increase**.
- **390 px fallback.** Promote a diegetic signal to a spatial one when it is hard to see on a small screen or at peak threat.

---

## 6. Visual quality guardrails for 3D and 2D

### Lighting and tone mapping
- **Give each light a job.** Key light shapes the form and shadow, fill or hemisphere light colors the shadow, and rim light separates the silhouette. Start with one shadow-casting key light and tune it from the play camera.
- **Metals need an environment map.** In PBR engines such as Three.js `MeshStandardMaterial`, `metalness ≥ 0.8` without `scene.environment` or `envMap` renders **almost black**. Connect an environment (`PMREMGenerator` with `RoomEnvironment`, for example) or design a deliberately dark steel with bright edges.
- **Choose the tone mapper before the palette.** Compare the same frame with **Khronos PBR Neutral** for important color signals, **ACESFilmic** for strong cinematic contrast and **AgX** for soft rolloff in saturated highlights.

### Primitive assemblies are for greyboxing (`PRIMITIVE_ASSEMBLY_SHIP_BLOCKED`)
- **Characters, props, trees and backgrounds assembled from `Sphere`, `Box`, `Cylinder` and `Cone` are greybox prototypes** and cannot ship as finished visuals.
- Finished work meets one of these standards.
  - **2D or 2.5D.** Illustrations with one style, light direction and line weight, made through an `i2i` chain from the same reference (transparent PNG layers or sprites)
  - **3D.** GLB meshes with proper modeling, retopology, UVs and normals, plus leaf-card or clumped-canopy trees. A cone or sphere alone is not a tree
- A greybox (`visualTier: "greybox-primitive"` or `pipeline: "primitive-assembly"`) is a `WARNING` in draft and **`PRIMITIVE_ASSEMBLY_SHIP_BLOCKED` (`ERROR`)** with `--ship`.

### Materials, grounding and city consistency
- **Separate three surface responses.** Pick three materials from the world, such as a dry surface, a wet or cut section and polished metal, and vary their `roughness`, edges and texture scale. Uniform roughness and perfect edges create the plastic look.
- **Share materials through one port.** When each open-world place copies its own `MeshStandardMaterial`, the same stone or asphalt changes brightness between buildings (253 forks found in `koreauni-gta`). Inject palette, roughness and normals from a shared port.
- **Ground everything (`CITY_FACADE_OR_SHADOW_DEFECT`).** Every actor and every **fixed prop `>= 0.5m` tall** needs `castShadow = true`, contact AO or a blob shadow. Do not disable `castShadow` for a whole prop batch. Show a floor marker where an airborne threat will land.
- **Check several lighting conditions and protect landmarks.** Capture **noon, low-sun dusk, night and rain**, and confirm that thin fog does not expose distant LODs. Within 60 m of a main landmark, start with ≤24 decorations, ≤6 modules and 0 objects on the main sightline.
- **Place the camera for reaction time.** Put the player opposite the direction threats enter, and keep UI out of that path. **For 390 px portrait, recompose camera distance and FOV** instead of cropping the landscape view.
- **2D equivalent.** Use one light direction, consistent line weight and pixel density, value groups per layer and silhouette-led keyframes.

### State rhythm

| State | Visual job | Starting value *(tune from here)* |
|---|---|---|
| **Title or idle** | Show the core verb in a living world | 0% player occlusion on desktop and 390 px, one start action |
| **Play** | Quiet floor, clear threats | Minimal HUD emphasis |
| **Hit** | One decisive readable pose | Hitstop 35–80 ms light, 80–150 ms heavy |
| **Aftermath** | Let the player see the destruction, failure or breakthrough | **Hold 250–400 ms** before the result, and accept retry at once |
| **Result** | Make the damaged or surviving object the main subject | Object, one key number, instant retry and share |

---

## 7. Independent visual critique and Gate G

1. Before work starts, fill in `design/design-direction.md` (`templates/design-direction.md`) and pass the **verb swap test**. If the direction still works with another game's verb, rewrite it.
2. After implementation, capture **five states (title, calm play, peak threat, hit and aftermath, result)** at 1440 px and 390 px. A reviewer who did not build it looks **only for defects**.
   - Are the player, threat and safe space distinct at once?
   - Which core rule becomes unreadable without the HUD?
   - Which generic UI would survive a reskin into another game?
   - Does any panel look like a dashboard or web-app card?
   - At 390 px, is anything cut off, badly wrapped or covering the player?
3. Set `design/visual-spec.json` to `status: "approved"` once the direction is settled. `maga lint` **Gate G** then rejects incomplete fields, color-only threats (`HAZARD_COLOR_ONLY`), invalid layers (`INFO_LAYER_INVALID`), metals without reflections (`METAL_WITHOUT_REFLECTION`), missing shadow maps (`SHADOWS_NOT_ENABLED`), emoji `<button>` icons (`UI_EMOJI_ICON`), web-app chrome (`UI_WEB_APP_CHROME`) and, at release, primitive assemblies (`PRIMITIVE_ASSEMBLY_SHIP_BLOCKED`).

**Gate G and `maga verify` can reject an obvious defect. They cannot approve beauty or fun.** A person records final visual approval in `qa/visual-signoff.json`, bound to the hash of the contact sheet PNG from `maga verify` (`QA_EVIDENCE_MISMATCH`).
