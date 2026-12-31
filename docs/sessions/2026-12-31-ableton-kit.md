# 2026-12-31 - The Ableton kit: changes are whole

The shared kit (`ableton/kit/`) was brought level with Midi Variator's, where the reasons are recorded (its decision 0019, "In Live too, a change is whole"). A change to the Live set is now checked and, if Live refuses part of it, all taken back. Writing into the open clip leaves muted notes and notes outside the loop alone.

- This device only reads from the Live set, so nothing it does changes; the bundle is rebuilt because it carries the file.
- Not opened in Live: tested in Node on a stand-in for Max and Live.
