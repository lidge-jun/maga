# Game Art & UI Direction Record (`design/design-direction.md`)

```text
Core verb and visible consequence:
  Balance a nodding commuter's head upright on a swaying Seoul Line 2 subway bench; losing balance tilts the head into the scary neighbor's shoulder with a comedic THUNK and furious glare.

Material the verb acts on, and how it changes or breaks:
  Sleepy commuter head/eyelids (wide-awake -> heavy drooping -> blissful knocked-out), hanging overhead subway straps (pendulum telegraph before curves), and iced americano cup (recharges on cooldown).

Habit version (frame, layout, HUD) anyone in this genre would build by default:
  Flat neon balance meter bar on a dark purple screen with a floating white SaaS result modal, top-right segmented icon toolbar, and rounded CSS buttons with keyboard hints.

Three structurally distinct gameplay frames (camera, player position, threat entry, safe space):
  1. Front-facing 2.5D bench diorama: commuter centered between intimidating left gym guy and stern right boss, straps overhead telegraphing lateral G-force, city bokeh rushing outside the back window.
  2. Side-profile carriage corridor: obscures both neighbors' expressions and loses the symmetrical left/right shoulder comedy.
  3. First-person tilted POV: causes motion sickness and hides the commuter's own drooping face.

Chosen frame and why it comes from the verb (not just a color swap):
  Frame 1 (front-facing 2.5D subway bench diorama) lets player see their own drooping face, both neighbors' shoulders, and swinging straps in one simultaneous frame.

One memorable element:
  The physical Seoul Metro Commuter Incident Ticket ("서울교통공사 졸음 단속표") stamped directly on the dimmed carriage with exact meters left before the station and the knocked-out face.

Value roles (background / playfield / player / active hazard / reward):
  Background: mid-low warm late-night subway car interior & dim amber night window bokeh.
  Playfield: emerald-green bench seat + stainless dividers.
  Player: warm bright cream-tan overcoat & expressive head centered at high contrast.
  Active hazard: flanking dark charcoal/slate neighbors + swinging overhead straps + red-amber danger balance arc.
  Reward: cool glistening iced americano rescue burst & bright station arrival chime.

Light jobs and three distinct surface responses:
  Warm overhead fluorescent carriage glow, dark espresso hand-inked gouache outlines, matte paper-grain fabric vs glossy iced-coffee plastic vs brushed subway steel.

Game UI craft (how buttons, HUD & result avoid web-app modals, pill badges, segmented toolbars & thin web stroke icons):
  Hand-painted Seoul Line 2 UI sprites matched via i2i to the carriage background (emerald enamel metal station buttons, notched cream paper subway tickets, brushed amber brass tabs, framed enamel destination route sign HUD, single round steel-and-green pause token, illustrated iced americano button) rendered via ::before isolation; physical incident ticket sits directly on screen with zero outer web modal or toolbar.

Information table (item | urgency | layer[diegetic/spatial/meta/non-diegetic] | backup channel):
  - Head tilt & sleep expression | immediate | diegetic | spatial balance arc
  - Incoming curve/brake G-force | 0.5-0.9s | diegetic (swinging overhead straps) + spatial banner | audio metro chime
  - Drowsiness / eyelid heaviness | ambient | meta (soft screen-edge sway/vignette) | non-diegetic HUD alertness %
  - Station distance & progress | tactical | non-diegetic (enamel Line 2 route board) | audio arrival chime
  - Pause / sound / reduce-motion | system | non-diegetic (single round metro pause button -> pinned ticket menu) | keyboard Escape

State rhythm (title -> first input -> escalation -> impact -> aftermath[250-400ms] -> result -> retry):
  Live gently swaying carriage with seated commuter & neighbors -> 1-click stage plaque start -> escalating curves/brakes/feints every 2-5s -> 85ms hitstop + 380ms shoulder-thunk aftermath beat -> physical incident ticket with angled rubber stamp -> <0.1s instant retry (R or button).

Rejected frames and reasons:
  First-person sway POV (nausea + hides expressions), side-view corridor (hides symmetrical shoulder danger).

Known weakness:
  Very narrow portrait screens (<360px) compress the two neighbors slightly toward the screen edges; camera zoom adjusts dynamically to keep both shoulders and commuter head fully visible.

Accessibility (colorblind redundancy, reduce-motion/shake toggle, <=3 flashes/s, menu keyboard nav):
  Direction warnings pair color + strap swing angle + arrow text + stereo/pitch audio cue; reduce-motion toggle disables shake/vignette; <=1 flash/s; Escape/Enter/Arrow keyboard support; zoom-friendly viewport.
```
