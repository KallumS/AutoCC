#!/usr/bin/env python3
"""
Checks what AutoCC sends, by playing MIDI through the real @block code in ysfx
and reading every message that comes out.

    tools/build_host.sh                  # once: builds tools/build/uihost
    python3 tools/midicheck.py           # every check, a few seconds
    python3 tools/midicheck.py --jsfx copy.jsfx   # another copy (tools/bite.py --midi)

Each case is a fresh instance. Lanes 5-7 are set up, cleared and renumbered
through test hooks added at the start of @block in a temporary copy; the
hooks call the same functions the window's buttons do. Nothing here has been
run inside REAPER.
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
IDLE, RISE, SETTLE, SUSTAIN, FALL, CARRY = range(6)
CC1, CC11, CC7, CC21 = 1, 11, 7, 21

# What the window does, callable from the host with "setvar t_hook N".
HOOKS = """
t_hook == 1 ? ( s_cc[4] = 30; s_floor[4] = 20; s_peak[4] = 100; s_sus[4] = 100; s_atk[4] = 100; s_dcy[4] = 0; set_en(4, 1); );
t_hook == 2 ? ( push_undo(); clear_slot(4); set_en(4, 0); );
t_hook == 3 ? ( s_cc[4] = 31; );
t_hook == 4 ? do_undo();
t_hook == 5 ? ( all_notes_off(); reset_runtime(); );
t_hook == 6 ? ( s_cc[4] = 1; );
t_hook = 0;
"""


class Run:
    """One instance played from a script; `at` marks name points in it."""

    def __init__(self, fx, script):
        lines, self.marks, names = [], {}, []
        for item in script:
            if item.startswith("mark "):
                names.append(item[5:])
                lines += ["out", "var note_cnt", "mem 176 7", "mem 208 7"]
            else:
                lines.append(item)
        r = subprocess.run([HOST, fx], input="\n".join(lines) + "\n", capture_output=True, text=True, timeout=60)
        if r.returncode:
            raise RuntimeError("host failed: " + r.stderr.strip()[-300:])
        seg, vals = [], []
        for l in r.stdout.splitlines():
            w = l.split()
            if w[0] == "MIDI":
                seg.append((int(w[1]), int(w[2], 16), int(w[3]), int(w[4])))
            elif w[0] == "VAR":
                vals = [float(w[1].split("=")[1])]
            elif w[0] == "MEM":
                vals.append([float(x) for x in w[1:]])
                if len(vals) == 3:
                    self.marks[names[len(self.marks)]] = {
                        "midi": seg, "notes": int(vals[0]), "stage": [int(x) for x in vals[1]], "val": vals[2]}
                    seg = []

    def __getitem__(self, name):
        return self.marks[name]

    def ccs(self, name, ch, cc):
        return [m[3] for m in self.marks[name]["midi"] if m[1] == 0xB0 | ch and m[2] == cc]

    def last(self, ch, cc):
        """The value the instrument was left at, over the whole run."""
        v = [m[3] for s in self.marks.values() for m in s["midi"] if m[1] == 0xB0 | ch and m[2] == cc]
        return v[-1] if v else None


def on(n, ch=1, v=100):
    return "midi %x %d %d" % (0x90 | ch - 1, n, v)


def off(n, ch=1):
    return "midi %x %d 0" % (0x80 | ch - 1, n)


def cc(num, v, ch=1):
    return "midi %x %d %d" % (0xB0 | ch - 1, num, v)


def slider(n, v):
    return "slider %d %g" % (n, v)


def ms(n):
    return "ms %g" % n


def hook(n):
    return ["setvar t_hook %d" % n, "block 1"]


STRINGS = [slider(1, 1), ms(50)]
CASES = []


def case(f):
    CASES.append(f)
    return f


# ---------------------------------------------------------------- the envelope, as documented
@case
def presets_and_modes(play):
    want = {0: (91, 115), 1: (85, 116), 2: (102, 109), 3: (46, 63)}
    for preset, (floor, peak) in want.items():
        for mode in range(3):
            r = play([slider(1, preset), slider(18, mode), "mark start", on(60, v=127), ms(5000), off(60), ms(3000), "mark end"])
            v = r.ccs("end", 0, CC1)
            yield max(v) == peak and v[-1] == floor and r["end"]["stage"][0] == IDLE, \
                "preset %d mode %d swells to %d and returns to %d" % (preset, mode, peak, floor), str((max(v), v[-1], r["end"]["stage"]))


@case
def short_gated_note(play):
    r = play(STRINGS + ["mark a", on(60), ms(200), off(60), ms(2000), "mark b"])
    v = r.ccs("b", 0, CC1)
    yield 88 <= max(v) <= 94 and v[-1] == 85, "a 200 ms gated note swells part way and falls back", str(v)


@case
def zero_length_stages(play):
    r = play(STRINGS + ["setvar tscale 0", on(60), ms(50), "mark on", off(60), ms(50), "mark off"])
    yield r["on"]["stage"][0] == SUSTAIN and r["off"]["stage"][0] == IDLE, "zero-length stages fall straight through", \
        str((r["on"]["stage"], r["off"]["stage"]))


@case
def retrigger_in_the_fall(play):
    r = play(STRINGS + [slider(4, 1), on(60), ms(3000), off(60), ms(400), "mark fall", on(62), ms(20), "mark again"])
    a, b = r["fall"]["val"][0], r["again"]["val"][0]
    yield r["again"]["stage"][0] == RISE and abs(a - b) < 4, "Retrigger in the fall starts from the current value", str((a, b))


@case
def legato_gap(play):
    for gap, stage, word in ((250, CARRY, "carries the line on"), (550, RISE, "starts a new swell")):
        r = play(STRINGS + [on(60), ms(3000), off(60), ms(gap), on(62), ms(20), "mark a"])
        yield r["a"]["stage"][0] == stage, "a note %d ms after key-up %s" % (gap, word), str(r["a"]["stage"])


@case
def sizes_and_rates(play):
    for bs, rate in ((32, 44100), (512, 96000), (2048, 48000)):
        r = play(["blocksize %d %d" % (bs, rate)] + STRINGS + ["mark a", on(60), ms(3000), off(60), ms(2000), "mark b"])
        v = r.ccs("b", 0, CC1)
        yield max(v) in (115, 116) and v[-1] == 85 and r["b"]["stage"][0] == IDLE, "same swell at %d samples, %d Hz" % (bs, rate), str((max(v), v[-1]))


# ---------------------------------------------------------------- the CC output channel
@case
def follow_new_channel(play):
    r = play(["mark a", on(60, ch=2), ms(3000), "mark b"])
    m = r["b"]["midi"]
    before = {x[2]: x[3] for x in m[:[i for i, x in enumerate(m) if x[1] == 0x91][0]] if x[1] == 0xB1}
    yield before == {1: 91, 11: 85, 7: 94, 21: 92}, "a new channel gets every starting value before its note", str(before)


@case
def follow_joining_channel(play):
    r = play([on(60), ms(500), "mark a", on(64, ch=2), ms(500), "mark b"])
    m = r["b"]["midi"]
    before = {x[2] for x in m[:[i for i, x in enumerate(m) if x[1] == 0x91][0]] if x[1] == 0xB1}
    yield before == {1, 11, 7, 21}, "a channel joining a held line gets every current value before its note", str(before)


@case
def output_channel_changed(play):
    r = play([on(60), ms(3000), "mark a", slider(6, 5), ms(100), "mark b"])
    yield (r.last(4, CC7), r.last(4, CC21), r.last(4, CC1)) == (94, 92, round(r["a"]["val"][0])), "changing CC Out in a held note fills the new channel", \
        str([r.last(4, c) for c in (7, 21, 1)])
    yield r.last(0, CC1) == 91, "and leaves the old channel at rest", str(r.last(0, CC1))
    r = play([on(60), ms(3000), "mark a", slider(6, 1), ms(100), "mark b"])
    yield not r.ccs("b", 0, CC1), "naming the channel already in use sends nothing", str(r.ccs("b", 0, CC1))


@case
def no_repeats(play):
    r = play([on(60), ms(3000), off(60), ms(2000), "mark a"])
    v = r.ccs("a", 0, CC1)
    yield all(a != b for a, b in zip(v, v[1:])) and len(r.ccs("a", 0, CC7)) == 1, "an unchanged value is not sent again", str(v)


# ---------------------------------------------------------------- held notes
@case
def same_pitch_two_channels(play):
    r = play([on(60), on(60, ch=2), ms(3000), "mark both", off(60), ms(1500), "mark one", off(60, ch=2), ms(1500), "mark none"])
    yield r["both"]["notes"] == 2 and r["one"]["stage"][0] == SUSTAIN, "one pitch on two channels is two notes", str((r["both"]["notes"], r["one"]["stage"]))
    yield r["none"]["stage"][0] == IDLE, "and the last one up releases", str(r["none"]["stage"])


@case
def doubled_note_on(play):
    r = play([on(60), ms(500), on(60), ms(2500), off(60), ms(1500), "mark a"])
    yield r["a"]["notes"] == 0 and r["a"]["stage"][0] == IDLE, "two note-ons and one note-off do not stick", str(r["a"]["stage"])


@case
def input_channel_changed(play):
    r = play([on(60), ms(3000), slider(5, 2), off(60), ms(1500), "mark away", on(62, ch=2), ms(500), "mark next", off(62, ch=2), ms(1500), "mark end"])
    yield r["away"]["notes"] == 0 and r["away"]["stage"][0] == IDLE, "changing MIDI In lets go of notes it can no longer hear", str((r["away"]["notes"], r["away"]["stage"]))
    yield r["next"]["notes"] == 1 and r["end"]["stage"][0] == IDLE, "and the next note works", str(r["end"]["stage"])
    r = play([on(60), ms(3000), slider(5, 1), ms(500), "mark a"])
    yield r["a"]["notes"] == 1 and r["a"]["stage"][0] == SUSTAIN, "narrowing MIDI In to the playing channel keeps the note", str(r["a"]["stage"])
    r = play([on(60), cc(64, 127), ms(3000), off(60), ms(100), slider(5, 2), ms(1500), "mark a"])
    yield r["a"]["stage"][0] == IDLE, "nor can a pedal it can no longer hear hold on", str(r["a"]["stage"])


@case
def crowded_block(play):
    r = play([on(60), ms(3000)] + [cc(2, i % 128) for i in range(2100)] + [off(60), ms(1500), "mark a"])
    n = sum(1 for m in r["a"]["midi"] if m[1] == 0xB0 and m[2] == 2)
    yield r["a"]["stage"][0] == IDLE, "a note-off after 2100 events in one block is heard", str(r["a"]["stage"])
    yield r.ccs("a", 0, 2) == [i % 128 for i in range(2100)], "and all of them pass through in order", str(n)


@case
def note_order(play):
    r = play(["mark a", "midi 90 60 100 10", "midi 80 60 0 100", "midi 90 62 100 200", "block 1", "mark b"])
    yield [(m[1], m[2]) for m in r["b"]["midi"] if m[1] < 0xB0] == [(0x90, 60), (0x80, 60), (0x90, 62)], "events in one block keep their order", ""


@case
def panic(play):
    for name, how in (("CC123", [cc(123, 0)]), ("Panic", hook(5))):
        r = play([on(60), ms(1000), on(60, ch=3), ms(1000)] + how + [ms(1500), "mark a"])
        yield r["a"]["notes"] == 0 and r["a"]["stage"][0] == IDLE and r.last(2, CC1) == 91, \
            "%s lets go of everything" % name, str((r["a"]["notes"], r["a"]["stage"], r.last(2, CC1)))
    yield r.last(0, CC1) == 91, "Panic brings every channel back to the floor", str(r.last(0, CC1))


# ---------------------------------------------------------------- mode changes
@case
def mode_changes(play):
    r = play(STRINGS + [on(60), ms(3000), slider(18, 2), "block 2", "mark a", off(60), ms(1500), "mark b"])
    yield r["a"]["stage"][0] == FALL and r["a"]["val"][0] > 110, "Gated to ADR in the sustain falls from the current value", str((r["a"]["stage"], r["a"]["val"][0]))
    yield r["b"]["stage"][0] == IDLE, "and reaches rest", str(r["b"]["stage"])
    r = play(STRINGS + [on(60), ms(3000), slider(18, 1), ms(3000), "mark a"])
    yield r["a"]["stage"][0] == IDLE, "Gated to One-Shot in the sustain reaches rest", str(r["a"]["stage"])
    for mode, wait, name in ((1, 3000, "One-Shot to Gated in the hold"), (2, 500, "ADR to Gated in the rise")):
        r = play(STRINGS + [slider(18, mode), slider(19, 5000), on(60), ms(100), off(60), ms(wait), slider(18, 0), ms(1500), "mark a"])
        yield r["a"]["stage"][0] == IDLE, name + " with no key down reaches rest", str(r["a"]["stage"])
    r = play(STRINGS + [slider(18, 1), slider(19, 9000), on(60), ms(3000), slider(18, 0), ms(1500), "mark a"])
    yield r["a"]["stage"][0] == SUSTAIN, "One-Shot to Gated with a key down keeps holding", str(r["a"]["stage"])


# ---------------------------------------------------------------- the pedal
@case
def pedal(play):
    r = play(STRINGS + [on(60), ms(3000), cc(64, 127), off(60), ms(1000), "mark held", cc(64, 0), ms(1500), "mark up"])
    yield r["held"]["stage"][0] == SUSTAIN and r["up"]["stage"][0] == IDLE, "the pedal holds the line, and lifting it lets go", str((r["held"]["stage"], r["up"]["stage"]))
    r = play(STRINGS + [on(60), ms(3000), cc(64, 127), off(60), ms(1000), cc(64, 0), ms(200), on(62), ms(20), "mark a"])
    yield r["a"]["stage"][0] == CARRY, "a note just after a holding pedal lifts carries on", str(r["a"]["stage"])
    for name, pre, press in (("with Pedal off, a pedal-up", [slider(7, 0)], [cc(64, 127)]),
                             ("a pedal-up that ended nothing", [], [])):
        r = play(STRINGS + pre + [on(60), ms(3000)] + press + [off(60), ms(450), cc(64, 0), ms(150), on(62), ms(20), "mark a"])
        yield r["a"]["stage"][0] == RISE, name + " does not suppress the next swell", str(r["a"]["stage"])
    r = play(STRINGS + [on(60), ms(3000), off(60), ms(300), cc(64, 127), ms(150), cc(64, 0), ms(150), on(62), ms(20), "mark a"])
    yield r["a"]["stage"][0] == RISE, "nor does a pedal tapped during the fall", str(r["a"]["stage"])
    half = [x for i in range(20) for x in (ms(50), cc(64, 40 - i))]
    r = play(STRINGS + [on(60), ms(3000), off(60)] + half + [ms(150), "mark a"])
    yield r["a"]["stage"][0] == IDLE, "a continuous pedal's low values do not stretch the fall", str((r["a"]["stage"], r["a"]["val"][0]))
    r = play(STRINGS + [on(60), ms(3000), cc(64, 127), off(60), ms(500), slider(7, 0), ms(1500), "mark a"])
    yield r["a"]["stage"][0] == IDLE, "turning Pedal off lets go of a line it was holding", str(r["a"]["stage"])


# ---------------------------------------------------------------- custom lanes
@case
def custom_lanes(play):
    lane = hook(1) + [ms(50)]
    held = lane + [on(60), ms(1000), "mark a"]
    r = play(held + hook(2) + [ms(100), "mark b"])
    yield r.last(0, 30) == 20 and r.ccs("a", 0, 30)[-1] > 80, "Clear Lane returns its controller to the floor", str(r.last(0, 30))
    r = play(held + hook(2) + [ms(50)] + hook(4) + [ms(50), off(60), ms(1500), "mark b"])
    yield r.last(0, 30) == 20, "and Undo afterwards brings the lane back at rest", str(r.last(0, 30))
    r = play(held + hook(3) + [ms(50), "mark b"])
    yield r.last(0, 30) == 20 and (r.last(0, 31) or 0) > 80, "a new CC number rests the old controller and drives the new", str((r.last(0, 30), r.last(0, 31)))
    r = play(held + [slider(15, 0), ms(100), "mark b"])
    yield r.last(0, 30) == 20, "muting a lane rests its controller", str(r.last(0, 30))
    r = play(lane + [on(60), ms(500), on(62, ch=2), ms(500), "mark a"] + hook(2) + [ms(50), "mark b"])
    yield (r.last(0, 30), r.last(1, 30)) == (20, 20), "Clear Lane rests every channel the lane had reached", str((r.last(0, 30), r.last(1, 30)))
    r = play(held + [slider(10, 1), "block 2"] + hook(2) + [ms(50), "mark b", slider(10, 0), ms(50), "mark c"])
    yield not r.ccs("b", 0, 30) and r.last(0, 30) == 20, "a lane cleared while bypassed is rested when the engine is back", str((r.ccs("b", 0, 30), r.last(0, 30)))


@case
def shared_controller(play):
    r = play(hook(1) + hook(6) + [ms(50), on(60), ms(3000), "mark a", slider(15, 0), ms(100), "mark b"])
    yield not r.ccs("b", 0, CC1), "muting a lane leaves a controller another lane is driving alone", str(r.ccs("b", 0, CC1))


@case
def saved_state(play):
    r = play([slider(1, 1), slider(15, 1)] + hook(1) + [ms(50), "mark a", "reload", ms(50), "mark b", on(60, ch=2), ms(3000), off(60, ch=2), ms(2000), "mark c"])
    first = {m[2]: m[3] for m in r["b"]["midi"] if m[1] == 0xB0}
    yield first.get(1) == 85 and first.get(30) == 20, "a reopened project sends its saved lanes' resting values", str(first)
    v = r.ccs("c", 1, 30)
    yield v and max(v) > 90 and v[-1] == 20, "and plays them", str(v[-3:])


def main():
    global HOST
    ap = argparse.ArgumentParser()
    ap.add_argument("--jsfx", default=os.path.join(HERE, "..", "AutoCC.jsfx"))
    a = ap.parse_args()
    HOST = os.path.join(os.environ.get("AUTOCC_BUILD", os.path.join(HERE, "build")), "uihost")
    if not os.path.exists(HOST):
        sys.exit("no test host: run tools/build_host.sh first")
    src = open(a.jsfx, encoding="utf-8").read()
    if len(re.findall(r"(?m)^@block$", src)) != 1:
        sys.exit("no @block section to add the test hooks to")
    with tempfile.TemporaryDirectory() as tmp:
        fx = os.path.join(tmp, "AutoCC.jsfx")
        open(fx, "w", encoding="utf-8").write(re.sub(r"(?m)^@block$", lambda m: "@block" + HOOKS, src))

        def run(f):
            try:
                return [(bool(ok), name, detail) for ok, name, detail in f(lambda s: Run(fx, s))]
            except Exception as e:               # noqa: BLE001 - a broken case is a failed case
                return [(False, f.__name__, "%s: %s" % (type(e).__name__, e))]
        with ThreadPoolExecutor(max_workers=4) as pool:
            res = [x for r in pool.map(run, CASES) for x in r]
    for ok, name, detail in res:
        print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  -  " + detail))
    bad = sum(not x[0] for x in res)
    print("\n%d passed, %d failed" % (len(res) - bad, bad))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
