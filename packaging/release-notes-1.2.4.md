MHeatmap 1.2.4 — heatmap and merge output follow funlib
======================================================

The band, the speed curve, the timeline and the merged file now use the same model
as `@eroscripts/funlib`, the library behind the EroScripts funscript preview. All
numbers below were produced by running that library on the same scripts.

Heat band
---------

The band is now funlib's `<linearGradient>`: peaks only, long segments cut into
~1 s pieces, neighbours merged until they span a second, a zero-speed anchor at
both ends, and sRGB interpolation between stops. It is still drawn at the same
opacity with the 21 % tail, so slow sections stay readable instead of going dark.

On a 15 s six-axis test script the previous band differed from the reference in
447 of 1280 columns on the stroke axis (mean colour error 42/255).

Speed curve
-----------

Segment colours follow funlib's `actionsToLines` + `mergeLinesSpeed(500)`: one
colour covers a whole stroke instead of a colour per segment.

Timeline
--------

The x axis and the Duration stat use `metadata.duration` (funlib's
`actualDuration` rule), so a 15 s script reads `0:15` instead of `0:14`, and the
row is no longer stretched to the last action point.

Merge
-----

- Output is funscript 2.0: `channels` keyed `stroke` / `surge` / `sway` / `twist` /
  `roll` / `pitch`, the original metadata preserved, `duration` in seconds plus
  `durationTime`. No `axes` array any more.
- `@eroscripts/funlib` reads the merged file back with 5 channels, 54 actions,
  a 15 s duration and the same stats (47 / 489 / 199) as a direct merge.
- vib / pump axes are kept (channel key = axis id) instead of being dropped.
- Folder input now scans subfolders, like the funlib CLI.

Checks
------

- The gradient stops (up to 1140 per axis on an 880 s script), the merged curve
  speeds and the merged JSON were compared against `@eroscripts/funlib` output:
  identical, apart from ±1 in one colour channel from float rounding.
- `py -3 tools/run_checks.py` passes and the packaged exe self test passes.

Install (Windows)
-----------------

1. Download `MHeatmap.zip`, unpack it anywhere.
2. Run `MHeatmap.exe`.
3. If SmartScreen shows up: *More info → Run anyway* (unsigned exe, normal).
