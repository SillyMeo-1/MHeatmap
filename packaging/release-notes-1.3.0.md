MHeatmap 1.3.0 — studio layout with three visual styles
==========================================================

Layout
------

The window is now a workbench: a scrollable panel on the left and a large preview on
the right, with a floating toolbar over the canvas.

Left panel:

- **Scripts** — one row per script group with the axes it contains; click a row to
  preview that script.
- **Axes** — L0/L1/L2, R0/R1/R2 and vib/pump with their axis colour, plus
  `All` and `L0 only` shortcuts. Axes the script does not have are greyed out.
- **Visual style** — three styles (below).
- **Palette** — four presets (below).
- **Export** — width with 1080 / 1380 / 1920 / 2560 presets, the background opacity
  slider with 0 % / 50 % / 100 % presets, and the output folder.

Canvas toolbar: `Dark` / `Light` / `Checker` background, the current zoom, `Fit` and
zoom in/out. Wheel zooms, drag pans, double-click fits.

Visual styles
-------------

- **Gradient curve** (default) — the smoothed speed becomes a mountain silhouette,
  coloured by speed, with a soft fill and a bright rim.
- **Mirrored wave** — an audio-style wave mirrored around the row centre.
- **Classic hybrid** — the heat capsule on top plus the position curve, with the
  fastest segment marked by a dot.

Palettes: `Classic`, `Sunset`, `Cyber Neon` ramps, plus `funlib (absolute speed)`,
which keeps the reference colours of 1.2.4 (slow = cyan, fast = red/magenta).

![Gradient curve](https://raw.githubusercontent.com/SillyMeo-1/MHeatmap/main/shots/style-gradient-curve.png)

![Mirrored wave](https://raw.githubusercontent.com/SillyMeo-1/MHeatmap/main/shots/style-mirrored-wave.png)

![Classic hybrid](https://raw.githubusercontent.com/SillyMeo-1/MHeatmap/main/shots/style-classic-hybrid.png)

Size
----

The default output width is 1920 px. A row is 132 px for Gradient curve / Mirrored
wave and 104 px for Classic hybrid, so six axes give **1920×796** or **1920×628**.

Other changes
-------------

- Changing axes, style, palette or opacity redraws after 140 ms; `F5` still redraws
  immediately.
- Transparent exports below 40 % opacity get a dark capsule behind the stats, so the
  numbers stay readable on a light page.
- Row rendering uses NumPy + Pillow at 2× supersampling; it is still a single exe
  with no installer.
- Merging still writes funscript 2.0 with a `channels` object.
- The interface keeps English + 中文, and the first launch asks for the language.

Install (Windows)
-----------------

1. Download `MHeatmap.zip`, unpack it anywhere.
2. Run `MHeatmap.exe`.
3. If SmartScreen shows up: *More info → Run anyway* (unsigned exe, normal).
