"""MHeatmap — core rendering.

Reads .funscript files and draws the row-style heatmap: one row per axis,
a filename banner, speed stats, a heat band and a speed curve.

The numbers and the colours follow @eroscripts/funlib: peaks only for the stats,
the same OKLCH speed ramp, a heat gradient built from merged >= 1 s segments, and
funscript 2.0 (`channels`) for the merged export.
"""
from __future__ import annotations

import bisect
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from . import styles

APP_NAME = "MHeatmap"
VERSION = "1.3.0"

# ------------------------------------------------------------------ geometry
TOP_MARGIN = 4
ROW_HEIGHT = 104          # classic_hybrid
ROW_HEIGHT_TALL = 132     # gradient_curve / mirrored_wave
BANNER_HEIGHT = 44
THIN_BAND_HEIGHT = 8
AXIS_COLUMN = 96
RIGHT_PAD = 5
STATS_WIDTH = 400
MIN_WIDTH = 640
MAX_WIDTH = 4096
DEFAULT_WIDTH = 1920
BAND_ALPHA = 212          # 细色带与曲线的实色不透明度

# ------------------------------------------------------------------ axes
# (name, label colour, filename tokens)
AXES = (
    ("L0", (213, 126, 18), ("l0", "stroke")),
    ("L1", (16, 196, 53), ("l1", "surge")),
    ("L2", (218, 88, 18), ("l2", "sway")),
    ("R0", (205, 166, 0), ("r0", "twist")),
    ("R1", (53, 153, 154), ("r1", "roll")),
    ("R2", (20, 205, 20), ("r2", "pitch")),
    ("vib", (155, 98, 220), ("vib",)),
    ("pump", (48, 178, 214), ("pump",)),
)
AXIS_TOKENS = {token: name for name, _colour, tokens in AXES for token in tokens}
SEPARATORS = (".", "_", "-", " ")

# ------------------------------------------------------------------ channels
# Axis id -> funscript channel name (@eroscripts/funlib utils/converter.ts).
CHANNEL_NAMES = {
    "L0": "stroke",
    "L1": "surge",
    "L2": "sway",
    "R0": "twist",
    "R1": "roll",
    "R2": "pitch",
    "A1": "suck",
}
# funlib writes the channels in this order.
CHANNEL_ORDER = ("stroke", "surge", "sway", "twist", "roll", "pitch", "suck")


BUNDLED_FONT = "assets/NotoSansCJKsc-Regular.otf"
_font_cache: dict[int, ImageFont.FreeTypeFont] = {}
_font_source: Path | None = None


def resource_path(relative: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / relative


def _font_candidates() -> list[Path]:
    return [
        resource_path(BUNDLED_FONT),
        Path("C:/Windows/Fonts/msyh.ttc"),
        Path("C:/Windows/Fonts/YuGothR.ttc"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
    ]


def load_font(size: int) -> ImageFont.FreeTypeFont:
    global _font_source
    if size in _font_cache:
        return _font_cache[size]
    for candidate in _font_candidates():
        try:
            font = ImageFont.truetype(str(candidate), size)
            if _font_source is None:
                _font_source = candidate
            _font_cache[size] = font
            return font
        except OSError:
            continue
    font = ImageFont.load_default()
    _font_cache[size] = font
    return font


# ------------------------------------------------------------------ helpers
def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def format_duration(duration_ms: float) -> str:
    """Seconds rounded like funlib's secondsToDuration (Math.round)."""
    total = int(math.floor(duration_ms / 1000.0 + 0.5))
    if total < 3600:
        return f"{total // 60}:{total % 60:02d}"
    return f"{total // 3600}:{(total // 60) % 60:02d}:{total % 60:02d}"


# ------------------------------------------------------------------ funscript io
def read_funscript_json(path) -> dict:
    with Path(path).open("r", encoding="utf-8-sig") as handle:
        return json.load(handle)


def parse_actions(data: dict):
    """Actions as sorted (at_ms, pos) floats, clamped like funlib's normalize()."""
    actions = []
    for item in data.get("actions") or []:
        if not isinstance(item, dict):
            continue
        at, pos = item.get("at"), item.get("pos")
        if not isinstance(at, (int, float)) or not isinstance(pos, (int, float)):
            continue
        actions.append((float(max(0, round(at))), float(max(0, min(100, round(pos))))))
    actions.sort(key=lambda action: action[0])
    return actions


def metadata_duration_seconds(metadata, actions_duration: float) -> float | None:
    """metadata.duration in seconds; None when the file does not state one.

    Scripts written in milliseconds are detected the way funlib does it: a value
    more than three times the last action time is milliseconds, not seconds.
    """
    raw = (metadata or {}).get("duration")
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or raw <= 0:
        return None
    value = float(raw)
    if actions_duration > 0 and value > actions_duration * 3:
        value /= 1000.0
    return value


def actions_duration_seconds(actions) -> float:
    return actions[-1][0] / 1000.0 if actions else 0.0


def actual_duration_ms(actions, metadata) -> float:
    """Timeline length: the metadata duration when it covers the actions."""
    actions_s = actions_duration_seconds(actions)
    stated = metadata_duration_seconds(metadata, actions_s)
    if stated is None:
        return actions_s * 1000.0
    return max(stated, actions_s) * 1000.0


def script_duration_seconds(actions, metadata) -> float:
    """What funlib writes as metadata.duration: the stated duration, else the last action."""
    actions_s = actions_duration_seconds(actions)
    stated = metadata_duration_seconds(metadata, actions_s)
    return stated if stated is not None else actions_s


def format_timespan(duration_ms: float) -> str:
    """HH:MM:SS.mmm, the format funlib writes as metadata.durationTime."""
    total = int(round(duration_ms))
    sign = "-" if total < 0 else ""
    total = abs(total)
    hours, rest = divmod(total, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    seconds, millis = divmod(rest, 1000)
    return f"{sign}{hours:02d}:{minutes:02d}:{seconds:02d}.{millis:03d}"


def read_funscript(path) -> tuple[list[tuple[float, float]], float]:
    data = read_funscript_json(path)
    actions = parse_actions(data)
    return actions, actual_duration_ms(actions, data.get("metadata") or {})


def split_axis(path) -> tuple[str, str]:
    """a.surge.funscript -> ("L1", "a"); a.funscript -> ("L0", "a")."""
    stem = Path(path).stem
    lowered = stem.casefold()
    for token, axis in sorted(AXIS_TOKENS.items(), key=lambda item: len(item[0]), reverse=True):
        for separator in SEPARATORS:
            if lowered.endswith(separator + token):
                group = stem[: -len(separator + token)].rstrip(" ._-")
                if group:
                    return axis, group
    return "L0", stem


def row_label(path) -> str:
    """Full file name plus the axis token that was found, e.g. a.surge.funscript::surge."""
    name = Path(path).name
    lowered = Path(path).stem.casefold()
    for token in sorted(AXIS_TOKENS, key=len, reverse=True):
        for separator in SEPARATORS:
            if lowered.endswith(separator + token):
                return f"{name}::{token}"
    return name


def group_files(files) -> list[dict]:
    """Group scripts that belong together (same folder, same base name)."""
    buckets: dict[tuple[str, str], dict] = {}
    for path in files:
        path = Path(path)
        axis, group = split_axis(path)
        key = (str(path.parent).casefold(), group.casefold())
        entry = buckets.setdefault(key, {"group": group, "folder": path.parent, "axes": {}})
        entry["axes"].setdefault(axis, path)

    counts: dict[str, int] = {}
    for entry in buckets.values():
        counts[entry["group"]] = counts.get(entry["group"], 0) + 1

    used: dict[str, int] = {}
    groups = []
    for entry in sorted(buckets.values(), key=lambda e: (e["group"].casefold(), str(e["folder"]).casefold())):
        name, label = entry["group"], entry["group"]
        if counts[name] > 1:
            used[name] = used.get(name, 0) + 1
            name = f"{name}_{used[name]}"
            label = f"{entry['group']} ({used[name]}) · {entry['folder']}"
        groups.append({"name": name, "label": label, "folder": entry["folder"], "axes": entry["axes"]})
    return groups


def collect_inputs(paths) -> list[Path]:
    """Expand files/folders into .funscript files; a single file pulls in its sibling axes."""
    found: list[Path] = []
    for raw in paths:
        path = Path(raw)
        try:
            if path.is_file():
                if path.suffix.lower() != ".funscript":
                    continue
                _axis, group = split_axis(path)
                for sibling in sorted(path.parent.glob("*.funscript")):
                    if split_axis(sibling)[1].casefold() == group.casefold():
                        found.append(sibling)
            elif path.is_dir():
                found.extend(sorted(path.rglob("*.funscript")))
        except OSError:
            continue

    unique: list[Path] = []
    seen: set[str] = set()
    for path in found:
        key = str(path.resolve()).casefold()
        if key in seen:
            continue
        seen.add(key)
        unique.append(path)
    return unique


# --------------------------------------------------- funscript speed model
# Mirrors @eroscripts/funlib (src/utils/{misc,manipulations,converter}.ts):
# peaks are the displayed action count, MaxSpeed is the speed needed to reach the
# next peak, AvgSpeed is the time-weighted speed between peaks, and colours come
# from an OKLCH hue wheel driven by the absolute speed.
def _sign(value: float) -> int:
    return (value > 0) - (value < 0)


def speed_between(a, b) -> float:
    if not a or not b or a[0] == b[0]:
        return 0.0
    return (b[1] - a[1]) / (b[0] - a[0]) * 1000.0


def is_peak(actions, index: int) -> int:
    action = actions[index]
    previous = actions[index - 1] if index > 0 else None
    following = actions[index + 1] if index + 1 < len(actions) else None
    if previous is None:
        return 1
    if following is None:
        return -1
    speed_to = speed_between(previous, action)
    speed_from = speed_between(action, following)
    if _sign(speed_to) == _sign(speed_from):
        return 0
    if speed_to > speed_from:
        return 1
    if speed_to < speed_from:
        return -1
    return 0


def zigzag_actions(actions):
    return [item for index, item in enumerate(actions) if is_peak(actions, index) != 0]


def actions_average_speed(actions) -> float:
    zigzag = zigzag_actions(actions)
    fast = [item for index, item in enumerate(zigzag)
            if index > 0 and abs(speed_between(zigzag[index - 1], item)) > 30]
    numerator = 0.0
    denominator = 0.0
    for index, item in enumerate(fast):
        previous = fast[index - 1] if index > 0 else None
        following = fast[index + 1] if index + 1 < len(fast) else None
        speed_to = abs(speed_between(previous, item)) if previous else 0.0
        dat_next = (following[0] - item[0]) if following else 0.0
        numerator += speed_to * dat_next
        denominator += dat_next
    return numerator / (denominator or 1.0)


def actions_required_max_speed(actions) -> float:
    if len(actions) < 2:
        return 0.0
    required = []
    next_peak_index = 0
    for index, action in enumerate(actions):
        if next_peak_index == index:
            found = -1
            for idx in range(index + 1, len(actions)):
                if is_peak(actions, idx) != 0:
                    found = idx
                    break
            if found == -1:
                break
            next_peak_index = found
        next_peak = actions[next_peak_index]
        required.append((abs(speed_between(action, next_peak)), next_peak[0] - action[0]))
    required.sort(key=lambda item: item[0], reverse=True)
    for speed, duration in required:
        if duration >= 50:
            return speed
    return 0.0


def funscript_stats(actions) -> tuple[int, int, int]:
    """(actions shown as peaks, MaxSpeed, AvgSpeed) — same numbers funlib reports."""
    peaks = sum(1 for index in range(len(actions)) if is_peak(actions, index) != 0)
    return (peaks,
            int(round(actions_required_max_speed(actions))),
            int(round(actions_average_speed(actions))))


def _unlerp(left: float, right: float, value: float) -> float:
    return 0.5 if left == right else (value - left) / (right - left)


def _clamplerp(value, in_min, in_max, out_min, out_max) -> float:
    t = min(1.0, max(0.0, _unlerp(in_min, in_max, value)))
    return out_min + (out_max - out_min) * t


def speed_to_rgb(speed: float) -> tuple[int, int, int]:
    """Absolute speed -> colour (funlib's OKLCH ramp), so rows are comparable."""
    speed = abs(float(speed))
    lightness = _clamplerp(speed, 500.0, 600.0, 0.8, 0.4)
    chroma = _clamplerp(speed, 800.0, 900.0, 0.4, 0.1)
    angle = math.radians((210.0 - speed / 2.4) % 360.0)
    a = chroma * math.cos(angle)
    b = chroma * math.sin(angle)
    l_ = (lightness + 0.3963377773761749 * a + 0.2158037573099136 * b) ** 3
    m_ = (lightness - 0.1055613458156586 * a - 0.0638541728258133 * b) ** 3
    s_ = (lightness - 0.0894841775298119 * a - 1.2914855480194092 * b) ** 3

    def channel(value: float) -> int:
        if abs(value) > 0.0031308:
            encoded = math.copysign(1.0, value) * (1.055 * abs(value) ** (1 / 2.4) - 0.055)
        else:
            encoded = 12.92 * value
        # JS Math.round() half-up; Python round() is half-to-even
        return max(0, min(255, int(math.floor(255 * encoded + 0.5))))

    return (
        channel(4.076741636075958 * l_ - 3.307711539258063 * m_ + 0.2309699031821043 * s_),
        channel(-1.2684379732850315 * l_ + 2.609757349287688 * m_ - 0.341319376002657 * s_),
        channel(-0.0041960761386756 * l_ - 0.7034186179359362 * m_ + 1.7076146940746117 * s_),
    )


# ------------------------------------------------------------------ drawing
def draw_glow_text(image: Image.Image, xy, text, font, fill=(16, 16, 16),
                   glow=(255, 255, 255), anchor=None, blur: float = 1.2,
                   glow_alpha: int = 200, stroke_width: int = 1) -> None:
    """Black text with a white halo; everything goes through alpha_composite so the
    destination keeps its own alpha (important for transparent exports)."""
    glow_layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow_layer).text(xy, text, font=font, fill=(*glow, glow_alpha), anchor=anchor)
    if blur > 0:
        glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(blur))
    image.alpha_composite(glow_layer)

    text_layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    ImageDraw.Draw(text_layer).text(
        xy, text, font=font, fill=(*fill, 255), anchor=anchor,
        stroke_width=stroke_width, stroke_fill=(*glow, 255),
    )
    image.alpha_composite(text_layer)


def draw_stats(image, x, y, w, actions, duration_ms) -> None:
    peaks, max_speed, avg_speed = funscript_stats(actions)
    cells = (
        ("Duration", format_duration(duration_ms)),
        ("Actions", str(peaks)),
        ("MaxSpeed", str(max_speed)),
        ("AvgSpeed", str(avg_speed)),
    )
    cell_w = w // len(cells)
    for index, (label, value) in enumerate(cells):
        cx = x + index * cell_w + cell_w // 2
        draw_glow_text(image, (cx, y + 1), label, load_font(15), anchor="mt",
                       blur=1.0, glow_alpha=205, stroke_width=1)
        draw_glow_text(image, (cx, y + 15), value, load_font(27), anchor="mt",
                       blur=1.4, glow_alpha=230, stroke_width=2)


def gradient_stops(actions, duration_ms: float) -> list[tuple[float, float]]:
    """funlib's heat gradient as (at_ms, speed) stops.

    Only peaks are used; long segments are cut into ~1 s pieces; neighbours are
    merged until they span a second; both ends get a zero-speed anchor so the band
    fades in and out instead of starting abruptly.
    """
    if len(actions) < 2 or duration_ms <= 0:
        return []
    lines: list[list] = []
    zigzag = zigzag_actions(actions)
    for (at0, pos0), (at1, pos1) in zip(zigzag, zigzag[1:]):
        if at1 <= at0:
            continue
        speed = abs(speed_between((at0, pos0), (at1, pos1)))
        length = at1 - at0
        if length < 2000:
            lines.append([[at0, pos0], [at1, pos1], speed])
            continue
        pieces = max(1, int((length - 500) // 1000))
        for index in range(pieces):
            left = index / pieces
            right = (index + 1) / pieces
            lines.append([
                [lerp(at0, at1, left), lerp(pos0, pos1, left)],
                [lerp(at0, at1, right), lerp(pos0, pos1, right)],
                speed,
            ])

    index = 0
    while index < len(lines) - 1:
        left, right = lines[index], lines[index + 1]
        if right[1][0] - left[0][0] < 1000:
            span_left = left[1][0] - left[0][0]
            span_right = right[1][0] - right[0][0]
            total = span_left + span_right
            speed = (left[2] * span_left + right[2] * span_right) / total if total else 0.0
            lines[index:index + 2] = [[left[0], right[1], speed]]
        else:
            index += 1
    if not lines:
        return []

    stops: list[tuple[float, float]] = []
    for position, (start, end, speed) in enumerate(lines):
        before = lines[position - 1][2] if position else None
        after = lines[position + 1][2] if position + 1 < len(lines) else None
        if before is not None and after is not None and before == speed == after:
            continue
        stops.append(((start[0] + end[0]) / 2.0, speed))

    first_at, first_speed = lines[0][0][0], lines[0][2]
    last_at, last_speed = lines[-1][1][0], lines[-1][2]
    head: list[tuple[float, float]] = [(first_at, first_speed)]
    if first_at > 100:
        head.insert(0, (first_at - 100.0, 0.0))
    tail: list[tuple[float, float]] = [(last_at, last_speed)]
    if last_at < duration_ms - 100:
        tail.append((last_at + 100.0, 0.0))
    stops = head + stops + tail

    merged: list[tuple[float, float]] = []
    for position, stop in enumerate(stops):
        before = stops[position - 1][1] if position else None
        after = stops[position + 1][1] if position + 1 < len(stops) else None
        if before is not None and after is not None and before == stop[1] == after:
            continue
        merged.append(stop)
    return merged


def speed_profile(actions, duration_ms: float, width: int) -> np.ndarray:
    """Absolute speed per pixel column, read off the funlib gradient stops."""
    if width <= 0:
        return np.zeros(1, dtype=np.float32)
    stops = gradient_stops(actions, duration_ms)
    if not stops:
        return np.zeros(width, dtype=np.float32)
    at = np.array([stop[0] for stop in stops], dtype=np.float32)
    speed = np.array([stop[1] for stop in stops], dtype=np.float32)
    x = (np.arange(width, dtype=np.float32) + 0.5) / width * duration_ms
    return np.interp(x, at, speed).astype(np.float32)


def position_profile(actions, duration_ms: float, width: int) -> np.ndarray:
    """Position (0..100) per pixel column."""
    if width <= 0 or len(actions) < 2:
        return np.full(max(1, width), 50.0, dtype=np.float32)
    at = np.array([item[0] for item in actions], dtype=np.float32)
    pos = np.array([item[1] for item in actions], dtype=np.float32)
    x = (np.arange(width, dtype=np.float32) + 0.5) / width * duration_ms
    return np.interp(x, at, pos).astype(np.float32)


def curve_colour(palette: str, speed: float, peak: float) -> tuple[int, int, int]:
    """Colour for a speed value: absolute (funlib) or relative to the row peak (ramps)."""
    entry = styles.PALETTES.get(palette, styles.PALETTES[styles.DEFAULT_PALETTE])
    if entry["stops"] is None:
        return speed_to_rgb(speed)
    return styles.ramp_colour(palette, 0.0 if peak <= 0 else speed / peak)


def band_columns(actions, duration_ms, width: int, palette: str):
    """Per column (r, g, b, visible) interpolated from the funlib gradient stops."""
    if width <= 0:
        return []
    stops = gradient_stops(actions, duration_ms)
    if not stops:
        return []
    peak = max((speed for _at, speed in stops), default=0.0) or 1.0
    offsets = [clamp(at / duration_ms, 0.0, 1.0) for at, _speed in stops]
    speeds = [speed for _at, speed in stops]
    opacities = [1.0 if speed >= 100 else max(0.0, speed) / 100.0 for speed in speeds]
    colours = [curve_colour(palette, speed, peak) for speed in speeds]

    columns = []
    for column in range(width):
        moment = (column + 0.5) / width
        if moment <= offsets[0]:
            rgb, opacity = colours[0], opacities[0]
        elif moment >= offsets[-1]:
            rgb, opacity = colours[-1], opacities[-1]
        else:
            index = bisect.bisect_right(offsets, moment)
            left = index - 1
            span = offsets[index] - offsets[left]
            t = 1.0 if span <= 0 else (moment - offsets[left]) / span
            first, second = colours[left], colours[index]
            rgb = tuple(int(round(lerp(first[channel], second[channel], t)))
                        for channel in range(3))
            opacity = lerp(opacities[left], opacities[index], t)
        columns.append((rgb[0], rgb[1], rgb[2], opacity > 0))
    return columns


def draw_thin_band(image, actions, duration_ms, x, y, width,
                   height: int = THIN_BAND_HEIGHT, palette: str = styles.DEFAULT_PALETTE) -> None:
    """Rounded heat capsule (classic_hybrid): the gradient, 8 px tall."""
    columns = band_columns(actions, duration_ms, width, palette)
    if not columns or height <= 0:
        return
    strip = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    pixels = strip.load()
    for column, (red, green, blue, visible) in enumerate(columns):
        if not visible:
            continue
        for row in range(height):
            pixels[column, row] = (red, green, blue, BAND_ALPHA)
    mask = Image.new("L", (width, height), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, width - 1, height - 1),
                                           radius=max(1, height // 2), fill=255)
    strip.putalpha(ImageChops.multiply(strip.getchannel("A"), mask))
    image.alpha_composite(strip, (x, y))


def speed_lines(actions, merge_limit: int = 500):
    """funlib's actionsToLines + mergeLinesSpeed: (start, end, speed) runs.

    Segments that keep the same direction share one averaged speed while they fit
    in ``merge_limit`` ms, so a whole stroke gets a single colour.
    """
    lines = []
    for (at0, pos0), (at1, pos1) in zip(actions, actions[1:]):
        if at1 <= at0:
            continue
        signed = speed_between((at0, pos0), (at1, pos1))
        lines.append([[at0, pos0], [at1, pos1], abs(signed), _sign(signed), at1 - at0])
    index = 0
    while index < len(lines) - 1:
        last = index
        while last < len(lines) - 1 and lines[index][3] == lines[last + 1][3]:
            last += 1
        run = lines[index:last + 1]
        span = sum(item[4] for item in run)
        if index != last and span <= merge_limit:
            average = sum(item[2] * item[4] for item in run) / span if span else 0.0
            for item in run:
                item[2] = average
        index = last + 1
    return [(item[0], item[1], item[2]) for item in lines]


def draw_curve(image, actions, duration_ms, x, y, width, height,
               palette: str = styles.DEFAULT_PALETTE) -> None:
    """Position curve, each segment coloured by its own speed, plus the peak marker."""
    if len(actions) < 2 or duration_ms <= 0:
        return
    scale = 3
    overlay = Image.new("RGBA", (max(1, width * scale), max(1, height * scale)), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    def point(action):
        at, pos = action
        px = clamp(at / duration_ms, 0.0, 1.0) * width * scale
        py = (1.0 - clamp(pos / 100.0, 0.0, 1.0)) * height * scale
        return (round(px), round(py))

    lines = speed_lines(actions)
    peak = max((speed for _start, _end, speed in lines), default=0.0) or 1.0
    for start, end, speed in lines:
        rgb = curve_colour(palette, speed, peak)
        draw.line((point(start), point(end)), fill=(*rgb, 215), width=scale * 2)

    if lines:
        fastest = max(lines, key=lambda item: item[2])
        middle = ((fastest[0][0] + fastest[1][0]) / 2.0,
                  (fastest[0][1] + fastest[1][1]) / 2.0)
        cx, cy = point(middle)
        radius = 3.0 * scale
        draw.ellipse((cx - radius - 2 * scale, cy - radius - 2 * scale,
                      cx + radius + 2 * scale, cy + radius + 2 * scale),
                     fill=(255, 255, 255, 225))
        draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius),
                     fill=(*curve_colour(palette, fastest[2], peak), 255))

    overlay = overlay.resize((width, height), Image.LANCZOS)
    image.alpha_composite(overlay, (x, y))


def row_height(style: str) -> int:
    return ROW_HEIGHT_TALL if style in ("gradient_curve", "mirrored_wave") else ROW_HEIGHT


def render_group(axes: dict[str, Path], width: int = DEFAULT_WIDTH, bg_opacity: int = 100,
                 enabled=None, style: str = styles.DEFAULT_STYLE,
                 palette: str = styles.DEFAULT_PALETTE) -> Image.Image:
    """Draw one image for a group of axis scripts.

    bg_opacity: 0 = fully transparent background, 100 = opaque.
    enabled: optional set of axis names to draw (default: every axis present).
    style: gradient_curve / mirrored_wave / classic_hybrid.
    palette: classic / sunset / cyber / funlib.
    """
    wanted = set(enabled) if enabled is not None else None
    rows = [axis for axis in AXES
            if axis[0] in axes and (wanted is None or axis[0] in wanted)]
    if not rows:
        raise ValueError("no axis scripts selected")

    width = int(clamp(int(width), MIN_WIDTH, MAX_WIDTH))
    row_px = row_height(style)
    height = TOP_MARGIN + row_px * len(rows)
    bg_alpha = int(clamp(int(bg_opacity), 0, 100) * 255 // 100)
    image = Image.new("RGBA", (width, height), (0, 0, 0, bg_alpha))
    draw = ImageDraw.Draw(image)
    plot_x = AXIS_COLUMN
    plot_w = width - plot_x - RIGHT_PAD
    stats_w = min(STATS_WIDTH, max(220, plot_w // 3))

    loaded: dict[str, tuple] = {}
    duration = 0.0
    for axis_name, _colour, _tokens in rows:
        actions, duration_ms = read_funscript(axes[axis_name])
        loaded[axis_name] = (actions, duration_ms)
        duration = max(duration, duration_ms)
    duration = duration or 1.0

    for index, (axis_name, axis_colour, _tokens) in enumerate(rows):
        y = TOP_MARGIN + index * row_px
        actions, axis_duration = loaded[axis_name]
        use_duration = duration or axis_duration

        if bg_alpha:
            draw.rectangle((0, y, width, y + row_px), fill=(0, 0, 0, bg_alpha))
        draw.rectangle((0, y, plot_x, y + row_px), fill=(*axis_colour, 255))
        font_axis = load_font(56)
        while font_axis.size > 18 and draw.textlength(axis_name, font=font_axis) > plot_x - 10:
            font_axis = load_font(font_axis.size - 2)
        draw.text((plot_x / 2, y + row_px / 2), axis_name, font=font_axis,
                  fill=(0, 0, 0, 255), anchor="mm")

        banner = Image.new("RGBA", (plot_w, BANNER_HEIGHT), (0, 0, 0, 0))
        ImageDraw.Draw(banner).rounded_rectangle(
            (0, 0, plot_w - 1, BANNER_HEIGHT - 1), radius=3, fill=(202, 202, 202, 80),
        )
        image.alpha_composite(banner, (plot_x, y))

        if bg_alpha < 102:
            # keep the numbers readable when the PNG sits on a light page
            capsule = Image.new("RGBA", (stats_w + 14, 42), (0, 0, 0, 0))
            ImageDraw.Draw(capsule).rounded_rectangle(
                (0, 0, stats_w + 13, 41), radius=9, fill=(15, 17, 21, 140))
            image.alpha_composite(capsule, (plot_x + plot_w - stats_w - 11, y + 1))

        plot_y = y + BANNER_HEIGHT + 4
        plot_h = row_px - BANNER_HEIGHT - 8
        if style == "classic_hybrid":
            draw_thin_band(image, actions, use_duration, plot_x, plot_y, plot_w, palette=palette)
            curve_y = plot_y + THIN_BAND_HEIGHT + 6
            curve_h = max(8, row_px - (curve_y - y) - 6)
            if plot_w > 0 and curve_h > 0:
                fill = styles.position_fill(
                    position_profile(actions, use_duration, plot_w), plot_w, curve_h)
                image.alpha_composite(fill, (plot_x, curve_y))
            draw_curve(image, actions, use_duration, plot_x, curve_y, plot_w, curve_h,
                       palette=palette)
        else:
            speeds = speed_profile(actions, use_duration, plot_w)
            row_image = styles.render_row(style, speeds, plot_w, plot_h, palette)
            image.alpha_composite(row_image, (plot_x, plot_y))

        label = row_label(axes[axis_name])
        max_text = plot_w - stats_w - 24
        font_file = load_font(20)
        for size in range(20, 11, -1):
            font_file = load_font(size)
            if draw.textlength(label, font=font_file) <= max_text:
                break
        else:
            font_file = load_font(12)
            while label and draw.textlength(label + "…", font=font_file) > max_text:
                label = label[:-1]
            label += "…"
        draw_glow_text(image, (plot_x + 10, y + 7), label, font_file,
                       anchor="lt", blur=1.0, glow_alpha=190, stroke_width=1)

        draw_stats(image, plot_x + plot_w - stats_w - 4, y + 2, stats_w, actions, use_duration)
        draw.line((plot_x, y + row_px - 1, plot_x + plot_w, y + row_px - 1),
                  fill=(0, 150, 170, 255), width=1)

    return image


# ------------------------------------------------------------------ merging
def _channel_metadata(metadata) -> dict | None:
    """funlib keeps an axis metadata whenever it says more than duration/durationTime."""
    own = {key: value for key, value in (metadata or {}).items()
           if key not in ("duration", "durationTime")}
    return dict(own) if own else None


def merge_axes(axes: dict[str, Path], enabled=None, title: str = "") -> dict:
    """Build a funscript 2.0 script with a ``channels`` object, like funlib merge.

    ``actions`` stays the stroke axis; every other axis becomes
    ``channels.<stroke|surge|sway|twist|roll|pitch>`` with its own actions. The main
    metadata is preserved and gets ``duration`` (seconds) plus ``durationTime``.
    """
    wanted = set(enabled) if enabled is not None else None
    order = [axis[0] for axis in AXES
             if axis[0] in axes and (wanted is None or axis[0] in wanted)]
    if not order:
        raise ValueError("no axis scripts selected")

    main_axis = "L0" if "L0" in order else order[0]
    main_json = read_funscript_json(axes[main_axis])
    main_meta = main_json.get("metadata") or {}
    main_actions = parse_actions(main_json)

    loaded: dict[str, tuple] = {}
    for axis_name in order:
        data = read_funscript_json(axes[axis_name])
        loaded[axis_name] = (parse_actions(data), data.get("metadata") or {})

    last_at = max((actions[-1][0] for actions, _meta in loaded.values() if actions), default=0.0)
    stated = metadata_duration_seconds(main_meta, last_at / 1000.0)
    duration_s = stated if stated is not None else last_at / 1000.0

    metadata = dict(main_meta)
    metadata["duration"] = round(duration_s, 3)
    metadata["durationTime"] = format_timespan(duration_s * 1000.0)
    if not metadata.get("title"):
        metadata["title"] = title or Path(axes[main_axis]).stem

    # funlib's channel order first, then any extra axis (vib / pump) in AXES order
    others = sorted(
        (name for name in order if name != main_axis),
        key=lambda name: CHANNEL_ORDER.index(CHANNEL_NAMES[name])
        if name in CHANNEL_NAMES else len(CHANNEL_ORDER),
    )
    channels: dict[str, dict] = {}
    for axis_name in others:
        channel_name = CHANNEL_NAMES.get(axis_name, axis_name)
        actions, axis_meta = loaded[axis_name]
        entry: dict = {}
        own_meta = _channel_metadata(axis_meta)
        if own_meta is not None:
            channel_s = script_duration_seconds(actions, axis_meta)
            own_meta["duration"] = round(channel_s, 3)
            own_meta["durationTime"] = format_timespan(channel_s * 1000.0)
            entry["metadata"] = own_meta
        entry["actions"] = [{"at": int(at), "pos": int(pos)} for at, pos in actions]
        channels[channel_name] = entry

    data: dict = {
        "metadata": metadata,
        "actions": [{"at": int(at), "pos": int(pos)} for at, pos in main_actions],
    }
    if channels:
        data["channels"] = channels
    if main_json.get("inverted"):
        data["inverted"] = True
    range_value = main_json.get("range")
    if isinstance(range_value, (int, float)) and not isinstance(range_value, bool) and range_value != 100:
        data["range"] = range_value
    data["version"] = "2.0"
    return data


def write_funscript(path, data: dict) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_name(f".{path.name}.tmp")
    try:
        with pending.open("w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, separators=(",", ":"))
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)
    return path

