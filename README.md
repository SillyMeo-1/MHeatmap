# MHeatmap

[![build](https://github.com/SillyMeo-1/MHeatmap/actions/workflows/build.yml/badge.svg)](https://github.com/SillyMeo-1/MHeatmap/actions/workflows/build.yml)
[![license](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Funscript Heatmap Generator** — a small desktop app that turns `.funscript`
files into one row-per-axis heatmap (filename banner, speed stats, speed visuals),
with three visual styles, four palettes, axis selection, an adjustable background
opacity and an optional multi-axis `.funscript` export.

English + 中文 UI. **English by default**; the first launch asks which language
you want, and you can switch anytime from the top bar.

![English UI](shots/ui-studio.png)

## Install (Windows)

1. Download `MHeatmap.zip` from [Releases](../../releases).
2. Unpack it anywhere and run `MHeatmap.exe` (no installer, no Python).
3. If Windows says “Windows protected your PC”, choose *More info → Run anyway* —
   that is the normal prompt for an unsigned exe.

Or run from source (Python 3.10+):

```powershell
py -3 -m pip install -r requirements.txt
py -3 app.py
```

## Screenshots

| English UI | 中文界面 |
|---|---|
| ![English](shots/ui-studio.png) | ![中文](shots/ui-studio-zh.png) |

First launch asks for the language:

![language](shots/first-run-language.png)

## Visual styles

**Gradient curve** (default) — the smoothed speed becomes a mountain silhouette,
coloured by speed, with a soft fill and a bright rim.

![Gradient curve](shots/style-gradient-curve.png)

**Mirrored wave** — an audio-style wave mirrored around the row centre.

![Mirrored wave](shots/style-mirrored-wave.png)

**Classic hybrid** — the heat capsule on top plus the position curve, with the
fastest segment marked by a dot.

![Classic hybrid](shots/style-classic-hybrid.png)

## Layout

```
MHeatmap/
├─ app.py                  # Tkinter UI (bilingual, first-run language picker)
├─ mheatmap/
│  ├─ core.py              # funscript parsing, stats, merge, row layout
│  ├─ styles.py            # gradient curve / mirrored wave renderers (NumPy)
│  ├─ i18n.py              # English / 中文 strings
│  └─ __init__.py
├─ assets/
│  ├─ NotoSansCJKsc-Regular.otf   # bundled font (SIL OFL, see OFL.txt)
│  ├─ OFL.txt
│  └─ icon.ico
├─ packaging/README.txt    # readme that goes into the release zip
├─ tools/
│  ├─ build_release.ps1    # build exe + zip
│  ├─ make_sample.py       # six-axis demo scripts for the self test
│  ├─ run_checks.py        # automated checks
│  └─ shot.py              # window screenshots (PrintWindow, DPI-safe)
├─ .github/workflows/build.yml   # CI: test + build exe + release on tag
├─ MHeatmap.spec           # PyInstaller build
├─ requirements.txt
└─ README.md
```

## Features

- **One image per script set**: every axis gets a row (L0/L1/L2/R0/R1/R2 + vib/pump),
  with a translucent filename banner (`name.surge.funscript::surge`),
  Duration / Actions / MaxSpeed / AvgSpeed stats and a speed visual.
- **Three visual styles**
  - *Gradient curve* (default) — the smoothed speed becomes a mountain silhouette,
    coloured by speed, with a soft fill and a bright rim.
  - *Mirrored wave* — an audio-style wave mirrored around the row centre.
  - *Classic hybrid* — the heat capsule on top plus the position curve, with the
    fastest segment marked by a dot.
- **Four palettes**: `Classic`, `Sunset` and `Cyber Neon` ramps, plus
  `funlib (absolute speed)`, which keeps the reference colours (slow = cyan,
  fast = red/magenta).
- **Preview canvas**: floating toolbar with `Dark` / `Light` / `Checker` background,
  the current zoom, `Fit` and zoom in/out; wheel to zoom, drag to pan,
  double-click to fit.
- **Auto preview**: changing axes, style, palette or the opacity slider redraws
  after 140 ms; `F5` redraws immediately.
- **Script queue**: one row per script group with the axes it contains — click a row
  to preview it.
- **Pick the axes**: L0…R2 pills with their axis colour, plus `All` / `L0 only`.
- **Export card**: width input with `1080 / 1380 / 1920 / 2560` presets, opacity
  slider with `0 % / 50 % / 100 %` presets.
- **Copy image** (or `Ctrl+C`): puts the current preview on the clipboard as
  CF_DIB **and** PNG, so Paint, Word, browsers and chat apps all paste it.
- **Merge .funscript** is its own button: it only writes
  `xxx_merged.funscript` (funscript **2.0** — `actions` = stroke axis, `channels` =
  the other axes as `stroke` / `surge` / `sway` / `twist` / `roll` / `pitch`; every
  action is an `{at, pos}` object, `metadata.duration` is in seconds and
  `durationTime` keeps its `HH:MM:SS.mmm` form) without generating any PNG.
- **Background opacity slider**: 0 % = fully transparent PNG, 100 % = solid,
  values in between work too; output names carry `_bg<value>` when it is not 100.
  Below 40 % the stats get a dark capsule so they stay readable on light pages.
- **funlib-compatible colours**: speed → colour uses funlib's OKLCH ramp, and the
  heat capsule replays funlib's gradient — peaks only, segments merged to ≥ 1 s,
  zero-speed anchors at both ends.
- **Interactive UI**: rounded buttons and pills with hover/press states, cards, a
  status dot that pulses while working, and toast messages for copy / save / merge.
- **English + 中文 UI**, English by default, first launch asks for the language.
- **Single-file Windows build**: no installer, no Python.

## Run / build

```powershell
py -3 -m pip install -r requirements.txt
py -3 app.py                      # run from source
py -3 app.py --selftest "D:\path\to\scripts"   # render check without the window

py -3 -m pip install "PyInstaller>=6.11,<7"
powershell -ExecutionPolicy Bypass -File tools\build_release.ps1
# -> dist\MHeatmap.exe + dist\MHeatmap.zip
```

Pushing a `v*` tag triggers the GitHub Actions workflow, which builds the exe on
`windows-latest` and attaches both files to the release.

## File / axis naming

| Axis | Tokens accepted in the filename |
|---|---|
| L0 (stroke) | `.l0`, `.stroke` (also a plain `name.funscript`) |
| L1 (surge)  | `.l1`, `.surge` |
| L2 (sway)   | `.l2`, `.sway` |
| R0 (twist)  | `.r0`, `.twist` |
| R1 (roll)   | `.r1`, `.roll` |
| R2 (pitch)  | `.r2`, `.pitch` |
| vib / pump  | `.vib`, `.pump` |

Scripts in the same folder with the same base name are grouped into one image.
Dropping a single file also picks up its sibling axes.

## Output

- `<group>_Axes.png` — solid background (100 %).
- `<group>_Axes_bg<value>.png` — any other background opacity (0 = transparent).
- `<group>_merged.funscript` — when the “Merge .funscript” button is pressed.

Default width 1920 px. A row is 132 px tall for *Gradient curve* / *Mirrored wave*
and 104 px for *Classic hybrid*, so six axes give a 1920×796 or 1920×628 image
(fewer selected axes → shorter image).

## Checks

```powershell
py -3 tools/run_checks.py
```

Covers parsing/grouping, render geometry for every style, background-alpha
behaviour, the stats capsule, axis filtering, the heat gradient stops, the merged
funscript structure (both matched against the numbers @eroscripts/funlib
produces), palette switching, curve colours (holding segments must stay cyan,
never black), clipboard formats (CF_DIB + PNG), the bilingual string table and the
real Tk flow (preview → save → copy → merge → switch language).

## Changelog

### 1.3.0 (latest)

Changes since 1.2.4:

- Studio layout: a scrollable workbench on the left (script queue, axes with colour
  dots and `All` / `L0 only`, visual style, palette, export presets) and a large
  preview on the right with a floating toolbar.
- Three visual styles: *Gradient curve* (default), *Mirrored wave* and
  *Classic hybrid*.
- Four palettes: `Classic`, `Sunset`, `Cyber Neon` and `funlib (absolute speed)`.
- Canvas background switch (`Dark` / `Light` / `Checker`), zoom readout and `Fit`.
- Changing axes, style, palette or opacity redraws after 140 ms; `F5` still redraws
  immediately.
- Default output width is now 1920 px (six axes: 1920×796 or 1920×628).
- Transparent exports below 40 % opacity get a dark capsule behind the stats.
- Row rendering is NumPy + Pillow at 2× supersampling.
- The packaged exe is a single file again; still no installer.

### 1.2.4

- The heat band replays funlib's gradient: peaks only, segments merged to ≥ 1 s,
  zero-speed anchors at both ends and sRGB interpolation between stops. It keeps
  the same opacity and 21 % tail, so slow sections stay readable.
- Speed-curve colours merge same-direction segments up to 500 ms, so one colour
  covers a whole stroke instead of flickering.
- The x axis and the Duration stat use `metadata.duration`, so a 15 s script reads
  `0:15` and the row is no longer stretched to the last action point.
- Merged `.funscript` is funscript 2.0: `channels` keyed `stroke` / `surge` /
  `sway` / `twist` / `roll` / `pitch`, the original metadata preserved, `duration`
  in seconds plus `durationTime`. @eroscripts/funlib reads it back with the right
  axes and stats. vib / pump axes are kept too.
- Folder input scans subfolders.

## Notes

- Bundled font: Noto Sans CJK SC, licensed under the SIL Open Font License —
  see `assets/OFL.txt`.
