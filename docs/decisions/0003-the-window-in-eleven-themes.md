# 0003 - The window in eleven themes, what changes fades, and no bar under a chosen button

- **Date:** 2026-12-22
- **Status:** Accepted

## Context

Kalibre, the family's DAW, shows its devices in its own eleven themes and
fades what changes in them. The musician asked for the same here, so the
window has it in REAPER too, and for the line under a chosen button to go.

## Decision

- **Options → Theme** has the eleven themes: Midnight Yellow (as it always
  was), Violet Lime, Crimson Night, Obsidian, Porcelain (the light one),
  Cobalt Flare, Emerald Glow, Ember Gold, Frostbite, Copper Tide and Plum
  Gold.
- The colours stay written as they were, in the house scheme. `kt_turn()`,
  called after a colour is set, turns it to the theme's: a grey moves along
  the theme's own ramp by its lightness, a colour keeps its hue and is made to
  stand out on the theme's ground, and the yellow becomes the theme's accent.
  The code is the same in every JSFX of the family (`kt_…`).
- After a click, a key or a drop, the window passes from how it was to how it
  is over 0.14 seconds: the last picture is kept and laid over the new one,
  fainter each frame. A drag is never faded. **Fades** in the same menu turns
  them off.
- The choice is two hidden sliders (Theme, Fades), after all the others, so
  it's saved with the project and no slider in an old project moves.
- `kt_host` is set to 1 by a host that does the themes and the fades itself,
  as Kalibre does: then neither is done here and the menu leaves them out.
- The bar drawn under a chosen button's name is gone, as the musician asked:
  its colour says it's chosen. This changes what 0001 says about colour alone.
  Apple's advice is a second cue; this is the musician's choice.

## Consequences

- A colour set without going through the theme shows the house colour in every
  theme: new drawing must turn its colours too.
- The colours are held to the ones Kalibre gives, theme by theme. They were
  checked in the family's own hosts and in Kalibre, not yet in REAPER itself.
- REAPER can't tell a script about the Mac's Reduce Motion, so the choice is
  in the window.

## Since: twenty-one themes (2026-12-28)

Ten more, as Kalibre has them, after the eleven, which keep their places and
are further apart in colour now: Pebble Lemon, Graphite Tangerine, Gunmetal
Blue, Slate Mint, Ink Azure, Chalk Apricot, Concrete Green, Steel Turquoise,
Linen Meadow and Silver Lagoon. Six are light now, two of those on a middle
grey, so what is chosen is a little darker there: light words go on it.

## Since: twenty themes (2026-12-28)

Porcelain is gone. Silver Lagoon, the last, took its place in the list, so
every other theme kept its own; a Silver Lagoon chosen when it was the last is
still Silver Lagoon.
