# AutoCC

**A REAPER JSFX that plays your CC curves for you.**

AutoCC watches incoming MIDI notes and generates orchestral controller curves
automatically. Play a note and it draws the arc — a rise, a sustain, and a fall —
across up to seven CC lanes at once, shaped to match how the real instrument
family behaves.

The point: program orchestral libraries with **both hands on the keys**, instead
of riding a mod wheel with one hand and playing with the other.

---

## Install

**With ReaPack** (easiest, and it keeps it up to date): Extensions ->
ReaPack -> Import repositories, paste
`https://raw.githubusercontent.com/KallumS/AutoCC/main/index.xml`,
then Browse packages, find AutoCC and Install. That link only works
once this has been merged into the main branch.

**By hand:**

1. Copy `AutoCC.jsfx` into your REAPER resource folder under `Effects/`
   (REAPER → *Options → Show REAPER resource path…* → `Effects/`).
   A subfolder like `Effects/AutoCC/` is fine.
2. In REAPER, open the FX browser (`F`) and hit *Options → Rescan…* if it
   doesn't show up immediately.
3. Add it to a track's FX chain **before** your sample library — the library
   needs to receive the CCs AutoCC generates.

```
[MIDI keyboard] → [AutoCC] → [Kontakt / Spitfire / VSL / …]
```

To bake the result into the item, use REAPER's *Track → Render/Apply track FX
to items (MIDI output)*.

---

## The CC lanes

Every preset — including the default state — drives four **fixed** lanes
simultaneously:

| Lane | CC   | Typical use                                      |
|------|------|--------------------------------------------------|
| 1    | CC1  | Dynamics / modwheel (layer crossfade)            |
| 2    | CC11 | Expression                                       |
| 3    | CC7  | Volume                                           |
| 4    | CC21 | Aux — vibrato, tightness, alt dynamics           |

Their CC numbers cannot be changed. Everything else about them can.

Each lane sits in its own value range so they don't fight each other:

| Lane | Floor | Peak | Sustain | Across the presets |
|------|-------|------|---------|--------------------|
| CC1  | 46–102 | 63–116 | 63–116 | starts at the dynamic, swells +7 to +31 |
| CC11 | 69–94 | 85–118 | 82–118 | follows CC1 at ~0.84 of its swell |
| CC7  | 94    | 94      | 94    | **held** — a level, not a gesture |
| CC21 | 92    | 92      | 92    | **held** — a level, not a gesture |

CC7 and CC21 hold still. In the mock-ups AutoCC's presets are measured from,
Lorne Balfe sets each one as a level per track and leaves it: 85% of notes see
no CC7 movement, and 78% none on CC21. The presets use his median levels, 94
for CC7 and 92 for CC21. Set them to whatever your library wants; if your
library uses CC21 for something other than vibrato, turn the lane off.

### Where the numbers come from

The presets are fitted to Lorne Balfe's own mock-ups, which AutoCC treats as
the reference: 21 cues, almost all in Spitfire libraries, with 17 mock-ups of
other scores as a cross-check (`docs/research/per-note-analysis.md`). The
envelope matches his average held note to within one or two CC steps. What
that data says, and AutoCC now does:

- **A note starts at the dynamic, not at zero.** Strings start CC1 at 85,
  brass at 102, woodwinds at 46. How loud the piece is matters more than the
  instrument: brass CC11 starts at 109–125 in his action themes and 45–60 in
  quiet *His Dark Materials* cues. **Dynamic** in the Global strip moves that
  starting level for CC1 and CC11 together, keeping the swell the same size.
  Turn it down for a quiet passage, or automate it to shape a phrase.
- **The swell is fast early:** strings +31 over about 2 seconds, woodwinds
  +17 within a second, both held for as long as the note is. Brass blooms by
  about +7 almost at once, then eases back.
- **CC11 follows CC1.** On the same notes the two correlate 0.97, with CC11
  moving about 0.84 as far as CC1.
- **Notes that follow closely don't swell again.** In Legato, a note that starts
  within 0.4 seconds of the last key coming up carries on from where the lane
  is, as a player continuing a line would.
- **Velocity barely changes the swell** in Balfe's parts, so it scales CC1's
  swell by only 10% and leaves CC11 alone. Velocity still reaches the library
  directly, as it always does.

If your library treats CC11 as the main dynamics control, or you want CC11 to
stay still, mute its lane or flatten it (set *Peak* and *Sustain* to its
*Floor*).

Plus three **free lanes** (5–7). Pick any CC number `0–127` and draw whatever
curve you want. They start blank.

### Turning lanes off

Any lane can be switched off individually, either with the box at the
left of its row in the GUI or via its parameter (**Lane 1–7**, sliders 11–17).
Both are the same control, so the toggle and the parameter always agree, and
because it is a real parameter it can be automated and is saved with the
project and with presets.

When you mute a lane, AutoCC sends its floor value once and then stops
transmitting on that CC entirely — so the lane is left at a known resting value
rather than frozen wherever the envelope happened to be, and the CC is free for
you to write by hand.

Lane enables are deliberately **not** part of the instrument presets: switching
from Strings to Brass will never turn a lane back on behind your back.

---

## How the arc works

```
          peak ....┌──╮
                  ╱     ╰──────────────╮        ← SETTLE drops to the
                 ╱       sustain        ╲         sustain level
                ╱                        ╲
   floor ──────╯                          ╰────  ← FALL returns to floor
               │  RISE  │      hold      │ FALL │
             note-on                  note-off
```

* **Rise** — from the current value up to *peak*, following the rise curve.
* **Settle** — peak eases down to the *sustain* level (the natural post-attack
  settle of a real breath). Measured at velocity 100, the drop is about 3
  points on Brass CC1 and CC11 and 4 on Woodwinds CC11. Strings don't settle:
  the measured string parts keep their swell for as long as the note is held.
* **Sustain** — holds while the note is held.
* **Fall** — on note-off, drops from wherever it is back to *floor*, following
  the fall curve.

*Floor* is the resting value sent when nothing is playing, so the library is
always in a sane state.

### Envelope modes

*Mode* in the Global strip decides whether the arc follows your key or runs on
its own.

| Mode | Stages | Note-off |
|------|--------|----------|
| **Gated** (default) | rise → settle → sustain *while held* → fall | starts the fall |
| **One-Shot** | rise → settle → hold for *Hold* ms → fall | **ignored** |
| **ADR** | rise → settle → fall, no sustain at all | **ignored** |

**One-Shot** plays the whole arc on a key press however briefly you touch the
key — useful for stabs, short marcato notes, and anywhere you want a consistent
swell regardless of how long you happened to hold the note. Because there is no
key to wait for, the sustain length comes from *Hold* instead.

**ADR** drops the sustain plateau entirely: the settle runs straight into the
fall. Note that this is still a *three*-stage fall shape, not a decay to zero —
*Settle* takes the peak down to the *Sustain* level, then *Fall* takes it from
there to the floor, each with its own curve. Total length is *Rise* + *Settle* +
*Fall* and nothing else affects it.

Measured on Strings CC1 (start 85, rise 2200, settle 0, fall 1000, Hold 800)
with the key touched for only 200 ms:

| Mode | What happens |
|------|--------------|
| Gated | fall starts at 200 ms, CC1 peaks at **91** — six points into the swell |
| One-Shot | full arc, peaks at **116**, finishes at 4000 ms |
| ADR | full arc, peaks at **116**, finishes at 3200 ms |

In One-Shot and ADR the sustain pedal does nothing, since there is no note-off
to defer. The canvas draws the hold band to scale in these modes, so what you
see is the real length.

One refinement worth knowing: in Legato trigger mode a new note normally will
not restart an arc already in progress — but once a one-shot has finished, the
next note *does* start a fresh one. Otherwise a finished shot could never fire
again while a key was still down.

In Gated mode with Legato, a note that starts **within 0.4 seconds** of every
key coming up doesn't start a new rise either: the lane stops falling and holds
where it is until the keys come up again. That is how the measured
professional parts treat a line played with small gaps, and roughly nine
notes in ten in Balfe's mock-ups started that soon after the last. After a
longer break the next note swells as usual. Retrigger mode still restarts
on every note.

### Per-lane parameters

| Field       | Meaning                                                       |
|-------------|---------------------------------------------------------------|
| CC Number   | Target controller (editable on lanes 5–7 only)                |
| Floor       | Resting / idle value                                          |
| Peak        | Top of the rise                                               |
| Sustain     | Level held while the note sustains                            |
| Velocity    | How much note velocity scales the peak (0% = velocity ignored)|
| Rise        | Attack time, ms                                               |
| Settle      | Peak → sustain time, ms                                       |
| Fall        | Release time, ms                                              |
| Rise Shape  | Curve exponent: `<1` fast off the mark, `>1` slow swell       |
| Fall Shape  | Curve exponent for the release                                |

Drag any field up or down to change it; hold **Command** (Ctrl on Windows) for
fine adjustment. Or press **Tab** until the field has a white ring round it and
use the arrow keys — **Shift** makes the steps finer (see *Using it from the
keyboard* below).

### Drawing custom curves

While a note is sounding, a yellow **playhead** tracks the envelope: a vertical
line at the point it has reached along its own timeline, a dot on the curve at
the value being sent, and that value in figures beside it. During sustain the
playhead parks at the right edge of the hold band, since a held note has no
fixed length.

One thing that looks like a bug and isn't: at less than full velocity the dot
sits *below* the drawn curve. The curve is the design at full velocity; the dot
is what is actually being sent. The gap between them is the *Velocity* amount
doing its job — set *Velocity* to 0 and they coincide at every dynamic.

The big panel is a live envelope display. Drag inside the **Rise** band or
the **Fall** band to draw that segment freehand — the shape is stored as a
33-point table per lane and used verbatim by the engine. Dragging across
several points interpolates between them, so a single sweep paints a smooth
curve.

*Reset Curves* regenerates the segment from the Rise Shape and Fall Shape exponents.
*Copy Shape to All* pushes the selected lane's timings and drawn curves onto
every other lane.

### Undo / redo

**Undo** and **Redo** buttons sit at the left of the row of buttons under the
fields, with
**Command-Z** / **Command-Y** (Ctrl+Z / Ctrl+Y on Windows) as shortcuts while the plugin window has focus. History
is 32 steps deep and covers everything you can change in the GUI: every
parameter field, every drawn curve, lane mutes, preset button clicks, *Reset
Curves*, *Copy Shape to All* and *Clear Lane*.

A drag is one history step, not one per frame — the state is staged when you
press the mouse and only committed once a value actually moves, so clicking a
field without dragging it leaves nothing on the stack. Making a new edit after
undoing clears the redo stack, as you would expect.

This is AutoCC's own history, not REAPER's. REAPER's undo only tracks slider
values; the drawn curves live in the effect's serialized state, which REAPER
does not snapshot per edit — so the plugin has to keep its own. Two consequences
worth knowing:

* History is per-instance and is **not** saved with the project. Reloading a
  project starts with an empty history (you can't undo into the state a previous
  session was in).
* Some REAPER configurations grab **Command-Z** (**Ctrl+Z**) before the plugin window sees it.
  If the shortcut appears to do nothing, use the buttons — they always work.

Drawing is available on **all** lanes, fixed and free alike.

---

## Instrument presets

| Preset        | CC1: start → peak, rise | Character |
|---------------|-------------------------|-----------|
| **Default**   | 91 → 115 over 2.6 s | Every family together; steady swell, held |
| **Strings**   | 85 → 116 over 2.2 s | Fast off the mark, keeps swelling, holds it |
| **Brass**     | 102 → 109 over 1.8 s, settles to 106 | Starts loud, near-instant bloom, eases back |
| **Woodwinds** | 46 → 63 over 0.8 s | Starts soft, quick swell, holds it |

Every preset falls back over 1 second when the keys come up: Balfe starts his
fade *before* the note ends, which a plug-in playing live can't see coming.

CC7 (94) and CC21 (92) are held levels in every preset.

Preset buttons only rewrite the four fixed lanes, so custom lanes you have
built survive while you audition instruments.

Touching *any* parameter flips the selector to **Custom** — the built-in
presets are never silently overwritten.

### Saving your own presets

Use REAPER's own preset system: the `+` button at the top of the FX window →
*Save preset…*. AutoCC serialises every lane parameter **and every drawn curve
table**, so your saved preset restores the exact shapes you drew. Presets can
be exported and shared as `.rpl` banks like any other REAPER preset.

---

## The window

From the top:

- **The message bar.** Point at any control — or move to it with Tab — and the
  bar says what it does. When you choose a preset, copy a shape, clear a lane,
  reset curves or hit Panic, the bar says what happened (and that Undo puts it
  back), and the message **stays until you click Dismiss** (or something newer
  replaces it); nothing disappears on a timer. A long message wraps onto a
  second line rather than being cut short. If the engine is bypassed, the bar says so. **Options** is at the
  right of the bar.
- **Preset** buttons, and **Panic / Reset** on the right.
- **CC Lanes** and the **Envelope** you draw in.
- The selected lane's **fields**, then **Undo**, **Redo**, **Reset Curves**,
  **Copy Shape to All** and (for lanes 5–7) **Clear Lane**.
- The **Global** settings.

Nothing important sits at the bottom edge, where a window often ends up off the
screen.

### Interface size

**Options → Interface Size** makes everything in the window larger: 100%,
125%, 150% or 200%. Every control, word and gap grows together, and the layout
rearranges when the window is narrow. In a window too narrow for the size you
chose, everything shrinks just enough to fit across (never below 100%), so
nothing is drawn past the right edge. If the window is too short, scroll it
with the mouse wheel (or just press Tab — the window scrolls to whatever has
the focus), or make the FX window larger. The size is saved with the project.

The edges of the fields and Global settings, and the lines on the envelope
canvas (where each stage starts and ends, and the floor), are drawn bright
enough to see against the dark ground.

On a Retina screen the window draws at full resolution, and the text uses the
system font (San Francisco on a Mac, Segoe UI on Windows).

- **Options → Theme**: the window in any of Kalibre's twenty colour themes:
  Midnight Yellow (as it always was), Violet Lime, Crimson Night, Obsidian,
  Silver Lagoon, Cobalt Flare, Emerald Glow, Ember Gold, Frostbite, Copper
  Tide, Plum Gold, Pebble Lemon, Graphite Tangerine, Gunmetal Blue, Slate
  Mint, Ink Azure, Chalk Apricot, Concrete Green, Steel Turquoise and Linen
  Meadow. Silver Lagoon, Pebble Lemon, Chalk Apricot, Concrete Green and Linen
  Meadow are the light ones.
- What a click changes in the window passes from how it was to how it is,
  instead of jumping. **Fades** in the same menu turns them off.

### Using it from the keyboard

Click in the AutoCC window first, so it has the keyboard.

| Key | What it does |
|-----|--------------|
| **Tab** / **Shift-Tab** | Move to the next / previous control, in reading order. A white ring shows where you are. |
| **Return** or **Space** | Press the button, tick or untick a lane's box, choose a lane, or step a Global setting on. |
| **Arrow keys** | Change the field or Global setting that has the ring — up or right to raise it, down or left to lower it. Hold **Shift** for finer steps. |
| **Esc** | Let go of the ring. |
| **Command-Z** / **Command-Y** | Undo / redo (when REAPER passes them on — see below). |

Clicking with the mouse hides the ring until you press Tab again.

Drawing a curve freehand needs the mouse; from the keyboard, *Rise Shape* and
*Fall Shape* set the same curves as smooth shapes, and *Reset Curves* returns to
them.

Some REAPER set-ups keep certain keys for themselves — Space often starts
playback. If a key seems to do nothing in the window, use Return instead of
Space, or turn on **Send all keyboard input to plug-in** in the FX window's
menu. (AutoCC doesn't switch that on for you, because then Space would no longer
start playback while you play.) Every setting is also an ordinary REAPER
parameter, so screen readers such as VoiceOver with the OSARA extension can
reach them through REAPER's own FX parameter list.

## Appearance

AutoCC uses a shared colour scheme: a cool grey ramp where every grey satisfies
R < G < B, a single yellow accent (`#FFF200`) for anything chosen or live —
selected buttons, lane checkmarks, the active drag outline, the envelope curve
and the playhead dot — and one red (`#D2483F`) reserved strictly for warnings, so
an alert can never be mistaken for a selection. A warning written in words uses
a lighter red, `#FF9E96`, because the house red is too dark to read as text.

Every word in the window stands out from what it sits on by at least 7 to 1
(secondary words are `#B0B6C0`), so labels stay easy to read on a dim screen.
A chosen preset is yellow; a lane that is on has a tick as well as the yellow.

Buttons are light fills carrying dark ink (`#14171C`) whether they are selected
or not, because body text on a `#A9AFBA` button would sit at about 1.6:1. Hover
and held states for the accent are computed at runtime rather than stored, so
re-tinting the scheme is a one-value change.

![Palette preview](docs/palette-preview.svg)

## Global controls

The **Global** strip under the lane's fields. *Hold*, *Depth*, *Time*,
*Dynamic* and *Rate* are drag fields like the lane parameters; the other seven
are click-through
settings — **left-click advances, right-click steps back** (from the keyboard:
Return advances, the arrow keys go either way).

**Row 1 — envelope**

| Control    | Slider | Notes                                               |
|------------|--------|-----------------------------------------------------|
| *Mode*     | 18     | Gated / One-Shot / ADR — see below                   |
| *Hold*     | 19     | One-Shot’s sustain length (greyed out in the other modes) |
| *Trigger*  | 4      | *Legato*: a new rise starts only after a break of 0.4 s or more (Gated). *Retrigger*: every note-on restarts it (from the current value — no jumps) |
| *Depth*    | 2      | Scales all CC movement around each lane's floor      |
| *Time*     | 3      | Stretches or compresses every stage, hold included   |
| *Dynamic*  | 20     | Moves where CC1 and CC11 start, peak and sustain (−64 to +64), keeping the swell. Automate it to shape phrases |

**Row 2 — MIDI routing and output**

| Control    | Slider | Notes                                               |
|------------|--------|-----------------------------------------------------|
| *MIDI In*  | 5      | Omni, or listen to one channel only                  |
| *CC Out*   | 6      | Follow the triggering note's channel, or force one   |
| *Pedal*    | 7      | Whether CC64 keeps the envelope sustaining after the keys are released (Gated only) |
| *MIDI Thru*| 9      | Forward the incoming notes (leave on unless AutoCC feeds another instance) |
| *Rate*     | 8      | Resolution of the generated CC stream (default 5 ms) |
| *Engine*   | 10     | Active / Bypassed                                    |

Instrument preset is slider 1 (the preset buttons); lane on/off is sliders
11–17 (the boxes in the lane list).

### Why there are no slider rows above the UI

Every parameter is reachable from the custom interface, so the standard JSFX
slider panel would only duplicate it — twenty rows of it. All twenty are
therefore declared with a `-` prefix on the description, which hides the row
while leaving the parameter live, saved with the project and **automatable from
the track's envelope lanes** as normal (use the FX window's *Param* button to
find them).

If you would rather have the rows back, delete the `-` before the description on
the `sliderN:` lines at the top of `AutoCC.jsfx` — one character each, and the
custom UI keeps working either way.

---

## Implementation notes

* The envelope is advanced **between** MIDI events, so an event landing mid-block is timed to the sample. Generated CCs
  carry correct sample offsets rather than being quantised to block boundaries.
* On a note-on the starting CC value is emitted *before* the note-on is
  forwarded, so libraries that latch dynamics at note-on read the right value.
* CCs are only transmitted when the rounded 0–127 value actually changes — no
  redundant traffic. This is remembered for each channel, so the first note on a
  new channel is preceded by every lane's value.
* All input channels share one set of envelopes. In *Follow Note* the CCs go to
  the channel of the latest note. For separate arcs, use one AutoCC per channel.
* Clearing a lane, or changing its CC number or *CC Out*, sends the old
  controller back to its floor.
* Held notes are tracked by channel and pitch. In *Legato* mode the arc starts on
  the first note of a phrase and releases only when the last note (and the
  sustain pedal) is let go.
* In *Legato* with *Gated*, a note that starts within 0.4 seconds of every key
  coming up does not start a new arc: lanes that had begun to fall hold where
  they are until the keys come up again. The level is held relative to the
  floor, so *Dynamic* still moves it.
* *Dynamic* is applied as the envelope runs, not stored in the lanes: the
  *Floor*, *Peak* and *Sustain* fields keep the preset's values, and the
  canvas and the playhead show the shifted ones.
* A retrigger always starts from the *current* value, never from the floor, so
  repeated notes never produce a click or a dip.
* `CC120` (all sound off) and `CC123` (all notes off) reset the note state.
* Idle floor values are sent once when the effect starts so the library is
  initialised before the first note.
* Muting a lane queues a single floor value that is flushed on the next audio
  block (MIDI cannot be sent from the parameter-change handler). Loading a
  project where a lane was already off does not trigger that flush.
* An undo snapshot is the preset selector plus every lane parameter plus both
  curve tables — 639 words, held in two 32-entry ring buffers. Restoring one
  pushes the lane enables back out to their sliders so the GUI, the sliders and
  the engine cannot drift apart.

---

## Used elsewhere

Noterator and Miderator (KallumS) compute AutoCC's curves for a whole part
with a C++ port of this engine, so playback and exported MIDI in those apps
match what AutoCC plays live in REAPER. They are kept to the same presets.

---

## License

GNU General Public License v3 - see [LICENSE](LICENSE).
