# Game Art & UI Direction Record — 집사 몰래 밀어 (Push It, Cat!)

```text
Core verb and visible consequence:
  Hold to slide fragile tableware toward the table edge with a scheming ginger cat's paw, and release the instant the background owner turns around so the cat snaps into wide-eyed angelic innocence; once center of mass passes the lip, the object pivots, plunges off, and shatters while the thermal receipt bill ticks up.

Material the verb acts on, and how it changes or breaks:
  Cohesive warm Japanese/Korean picture-book gouache & hand-inked dark espresso lineart across every layer — sunlit Seoul apartment room, painted wood/marble/glass tabletops, 3-pose consistent ginger tabby cat, 3-pose sage-sweater owner with spray bottle, and 6 illustrated fragile props that teeter and shatter into shards. Zero primitive sphere/box-assembled characters.

Habit version (frame, layout, HUD) anyone in this genre would build by default:
  Low-poly primitive Sphere/Cylinder snowman cat + Box-man owner on a flat colored rectangle, or a pastel endless-runner with SaaS dark-navy cards.

Three structurally distinct gameplay frames (camera, player position, threat entry, safe space):
  1. Top-down 2D view (hides the owner's turning expression and vertical cliff drop).
  2. Layered 2.5D eye-level storybook diorama: sunlit apartment room behind, owner tucked naturally behind the illustrated kitchen counter, foreground table spanning left-to-cliff with the ginger cat sliding right behind the teetering prop on the right edge.
  3. First-person paw view (hides the cat's deadpan guilty-to-innocent facial snap).

Chosen frame and why it comes from the verb (not just a color swap):
  Frame 2 — one glance holds all three emotional beats simultaneously: the cat's smug-to-innocent face, the wineglass wobbling on the cliff edge, and the owner turning with a spray bottle in the warm room behind.

One memorable element:
  The instant illustrated snap from `cat-sneak.png` (narrowed eyes + pink toe-bean paw reaching out) to `cat-innocent.png` (angelic wide eyes sitting politely) as the owner turns into `owner-stare.png` raising the blue spray bottle.

Value roles (background / playfield / player / active hazard / reward):
  Background: sunlit afternoon Seoul apartment (dims smoothly by 28% when owner stares)
  Playfield: hand-inked warm oak / honed marble / glass tabletop with dashed cliff-lip line
  Player: crisp-outlined ginger tabby cat with soft grounded contact shadow
  Active hazard: owner pose shift + sweeping amber-to-crimson gaze cone + comic `!` + warning tick audio
  Reward / Goal: gleaming illustrated tableware + floating hand-inked +₩ bill pop + serrated thermal receipt card

Light jobs and three distinct surface responses:
  Consistent top-left warm golden afternoon sunlight across every gouache asset (soft plaster wall, brushed wood/marble/glass tabletop, glazed ceramic/crystal props, soft tabby fur) + floating golden sunbeam dust motes.

Information table (item | urgency | layer | backup channel):
  Cat guilty/innocent/caught expression | continuous | diegetic (3 illustrated poses) | none
  Object cliff teeter & drop | continuous | diegetic (pivot tilt + gravity) | spatial (dashed cliff lip)
  Owner warning & active stare | <0.5s | diegetic (3 illustrated poses) + spatial (sweeping gaze cone & `!`) | audio tick/chord + screen-edge vignette
  Damage bill (₩), timer, hearts, controls | reference | non-diegetic (kraft-paper receipt HUD matching ink aesthetic) | keyboard ARIA

State rhythm:
  Title (100% unobstructed sunlit diorama + slim kraft-paper 5-stage dock) -> Play -> Impact (65ms hitstop + shatter + floating +₩ bill) -> Aftermath (350ms hold while R retry works) -> Result (serrated Korean thermal receipt PNG stamped with the real illustrated cat).

Rejected frames and reasons:
  Primitive 3D sphere-cat / box-owner build was explicitly rejected for feeling cheap/unfinished ("AI toy slop").

Known weakness:
  2.5D sprite poses swap cleanly between 3 key illustrations with spring squash-and-stretch rather than full skeletal mesh animation.

Accessibility:
  Owner gaze combines pose shift + sweeping cone shape + `!` icon + color shift + audio cue; Reduce Motion toggle disables shake, dust drift, and vignette pulse; keyboard focus-safe Space/Enter on all buttons.
```
