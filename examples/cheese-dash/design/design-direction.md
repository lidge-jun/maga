# Game Art & UI Direction Record — 도마 탈출 치즈 (Cheese Dash)

```text
Core verb and visible consequence:
  Slide and quick-dash a cheddar block across a chef's butcher block; every blade hit physically slices the convex polygon along the blade's exact plane and flings the severed chunk away.

Material the verb acts on, and how it changes or breaks:
  Aged waxy cheddar rind (outer) reveals a brighter, moister pale-yellow cut face (inner) on every slice, while every blade slam carves a lasting dark cut scar into the smoked walnut board.

Habit version (frame, layout, HUD) anyone in this genre would build by default:
  Bright beige background, tan wood rectangle, floating centered white SaaS modal covering the character, neon gradient start button, and emoji-filled top HUD pills.

Three structurally distinct gameplay frames (camera, player position, threat entry, safe space):
  1. Overhead 90-degree flat 2D strip (loses knife height telegraph and 3D slice thickness).
  2. Elevated 3/4 culinary angle over a dark smoked-walnut butcher block with threats descending from above onto high-luminance floor timing rails and a ceramic finish plate approaching at the far edge.
  3. Low rear-chase camera behind the cheese (obscures lateral depth and makes diagonal X-cuts hard to judge).

Chosen frame and why it comes from the verb (not just a color swap):
  Frame 2 — elevated 3/4 angle exposes both the 3D height of incoming blades and the exact 2D cut plane on the cheese's top face, while portrait camera framing pulls back so the player sits clear above the bottom stage dock at 390px.

One memorable element:
  The live surviving cheese silhouette itself (shrinking asymmetrically with each angled cut) echoed 1:1 on the board and stamped onto the culinary ticket share card.

Value roles (background / playfield / player / active hazard / reward):
  Background: deep warm charcoal counter (L* ~13, low detail)
  Playfield: dark smoked-walnut butcher block (L* ~25-30, quiet grain)
  Player: bright golden cheddar (L* ~78-82, ΔL* > 45 vs board) + dark contact shadow
  Active hazard: gleaming brushed-steel blade (PMREM reflections) + dark-cased blazing cream/crimson spatial rail (ΔL* > 50, grayscale & colorblind safe)
  Reward / Goal: matte cream stoneware finish plate sliding in during the final 1.35m

Light jobs and three distinct surface responses:
  Studio key light (form + crisp shadows) + warm hemisphere bounce + cool rim light + RoomEnvironment PMREM (real steel/brass reflections);
  Three responses: dry matte smoked walnut (roughness 0.72), waxy/moist cheddar (roughness 0.44 outer / 0.26 fresh-cut inner), honed steel + brass bolster (metalness 0.88, roughness 0.16).

Information table (item | urgency | layer | backup channel):
  Remaining cheese shape | continuous | diegetic (live 3D polygon) | non-diegetic (% readout)
  Blade cut scar history | ambient | diegetic (scrolling board scars) | none
  Incoming blade line & slam timing | <0.7s | spatial (dark-cased converging cream/crimson rail + chevron dashes for feints) | audio ping + blade height
  Near-danger alert | <0.4s | diegetic (widening eyes + sweat bead) | spatial rail width
  Exact % / distance / stage / controls | reference | non-diegetic (small wax-paper weigh slip and walnut dash gauge) | keyboard ARIA

State rhythm:
  Title (unobstructed live board + five walnut stage planks, the chosen one in cheddar) -> First Input (instant play) -> Escalation (32%/64%/84% stage progress beats) -> Impact (55ms hitstop + slice + crumbs) -> Aftermath (350ms hold showing final cut & flying chunk while R retry already works) -> Result (wax-paper butcher ticket on the board, angled gold 완주 통과 or red 도마 탈락 stamp, one row of 다음 단계 / 다시 달리기 / 스테이지 / 공유 / 저장).

UI materials (rendered by starter/tools/render-ui.html, shipped as starter/public/ui/*.webp):
  Primary action: cheddar wax slab with dark ink lettering. One per screen.
  Secondary action: carved walnut plank with cream lettering.
  Information: torn wax paper with ink lettering (HUD slip, toast, pause sheet, result ticket).
  System control: one brass and walnut pause token. Sound, shake, retry and stage select live on the pause sheet.
  Texture and shadow sit on an isolated ::before layer. Text is never filtered or scaled.
  The shared PNG redraws the same ticket at 1200x630.

Rejected UI:
  Segmented top-right toolbar, status pills, centered dark modal card, thin stroke icons, hotkey text inside buttons, and a result row that wrapped onto a second line.

Rejected frames and reasons:
  Frame 1 hides 3D blade elevation and bevel thickness; Frame 3 obscures diagonal cut angles behind the cheese body.

Known weakness:
  Procedural wood/cheese textures stay stylized rather than photorealistic so initial web payload remains compact (~145 kB gzip of script plus 86 kB of UI images).

Accessibility:
  Color + shape + converging width + motion + sound redundancy on every hazard; Reduce Motion / Shake toggle (honors prefers-reduced-motion); <=3 flashes/s; full keyboard tab/Enter focus safety on all menus/buttons.
```
