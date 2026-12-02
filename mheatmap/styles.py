"""Visual styles for one heatmap row (NumPy + Pillow only).

Two of the styles are drawn here; ``classic_hybrid`` is assembled in :mod:`core`
from the thin band and the position curve. Every row body is rendered at 2x and
downsampled with LANCZOS so the curve has no staircase edges.

Colours come from a palette: a 0..1 ramp (``classic`` / ``sunset`` / ``cyber``) or
the absolute-speed ramp used by the reference renderer (``funlib``).
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageFilter

SUPERSAMPLE = 2

STYLES = ("gradient_curve", "mirrored_wave", "classic_hybrid")
DEFAULT_STYLE = "gradient_curve"

STYLE_LABELS = {
    "gradient_curve": ("Gradient curve", "融合山峰曲线"),
    "mirrored_wave": ("Mirrored wave", "镜像波形"),
    "classic_hybrid": ("Classic hybrid", "经典升级"),
}

PALETTES = {
    "classic": {
        "label": ("Classic", "经典"),
        "stops": (
            (0.00, (30, 58, 138)),
            (0.18, (6, 182, 212)),
            (0.38, (34, 197, 94)),
            (0.58, (234, 179, 8)),
            (0.76, (249, 115, 22)),
            (0.90, (239, 68, 68)),
            (1.00, (217, 70, 239)),
        ),
    },
    "sunset": {
        "label": ("Sunset", "暖焰"),
        "stops": (
            (0.00, (35, 17, 81)),
            (0.25, (124, 29, 111)),
            (0.50, (203, 56, 95)),
            (0.75, (247, 129, 56)),
            (1.00, (253, 231, 94)),
        ),
    },
    "cyber": {
        "label": ("Cyber Neon", "霓虹青紫"),
        "stops": (
            (0.00, (15, 23, 66)),
            (0.25, (14, 165, 233)),
            (0.55, (56, 239, 195)),
            (0.80, (168, 85, 247)),
            (1.00, (244, 63, 94)),
        ),
    },
    "funlib": {
        "label": ("funlib (absolute speed)", "funlib（绝对速度）"),
        "stops": None,
    },
}
DEFAULT_PALETTE = "classic"

_LUT_CACHE: dict[str, np.ndarray] = {}


def style_label(name: str, lang: str = "en") -> str:
    entry = STYLE_LABELS.get(name, STYLE_LABELS[DEFAULT_STYLE])
    return entry[1] if lang == "zh" else entry[0]


def palette_label(name: str, lang: str = "en") -> str:
    entry = PALETTES.get(name, PALETTES[DEFAULT_PALETTE])["label"]
    return entry[1] if lang == "zh" else entry[0]


def _ramp_lut(name: str) -> np.ndarray:
    cached = _LUT_CACHE.get(name)
    if cached is not None:
        return cached
    stops = PALETTES[name]["stops"]
    positions = np.array([stop[0] for stop in stops], dtype=np.float32)
    colours = np.array([stop[1] for stop in stops], dtype=np.float32)
    sample = np.linspace(0.0, 1.0, 256, dtype=np.float32)
    lut = np.stack([np.interp(sample, positions, colours[:, channel]) for channel in range(3)],
                   axis=-1)
    lut = np.clip(lut, 0, 255).astype(np.uint8)
    _LUT_CACHE[name] = lut
    return lut


def _speed_lut() -> np.ndarray:
    cached = _LUT_CACHE.get("funlib")
    if cached is not None:
        return cached
    from .core import speed_to_rgb

    lut = np.array([speed_to_rgb(index * 2000.0 / 255.0) for index in range(256)],
                   dtype=np.uint8)
    _LUT_CACHE["funlib"] = lut
    return lut


def palette_rgb(palette: str, norm: np.ndarray, speeds: np.ndarray | None = None) -> np.ndarray:
    """Map a 0..1 normalised value (or absolute speeds) to RGB."""
    entry = PALETTES.get(palette, PALETTES[DEFAULT_PALETTE])
    if entry["stops"] is None:
        source = speeds if speeds is not None else np.asarray(norm) * 2000.0
        index = np.clip(np.asarray(source, dtype=np.float32) / 2000.0 * 255.0, 0, 255)
        return _speed_lut()[index.astype(np.int32)]
    index = np.clip(np.asarray(norm, dtype=np.float32) * 255.0, 0, 255).astype(np.int32)
    return _ramp_lut(palette if palette in PALETTES else DEFAULT_PALETTE)[index]


def ramp_colour(palette: str, norm: float) -> tuple[int, int, int]:
    """Single colour from a 0..1 ramp palette."""
    lut = _ramp_lut(palette if palette in PALETTES else DEFAULT_PALETTE)
    index = int(round(min(1.0, max(0.0, norm)) * 255))
    return tuple(int(value) for value in lut[index])


def gaussian_smooth_1d(values: np.ndarray, sigma: float = 2.0) -> np.ndarray:
    if sigma <= 0 or len(values) == 0:
        return values
    radius = max(1, int(3 * sigma))
    x = np.arange(-radius, radius + 1, dtype=np.float32)
    kernel = np.exp(-0.5 * (x / sigma) ** 2)
    kernel /= kernel.sum()
    padded = np.pad(values, radius, mode="edge")
    return np.convolve(padded, kernel, mode="valid").astype(np.float32)


def _prepare(speeds, width: int, sigma_scale: float = 2.2) -> np.ndarray:
    """Resample a speed series to ``width`` columns, smooth it and normalise to 0..1."""
    source = np.asarray(speeds, dtype=np.float32)
    if source.size < 2:
        source = np.zeros(2, dtype=np.float32)
    resampled = np.interp(np.linspace(0.0, 1.0, width),
                          np.linspace(0.0, 1.0, source.size), source).astype(np.float32)
    smooth = gaussian_smooth_1d(resampled, sigma=sigma_scale * SUPERSAMPLE)
    peak = float(smooth.max()) if smooth.size else 0.0
    norm = np.clip(smooth / max(peak, 1e-6), 0.0, 1.0)
    return norm, smooth


def _finish(rgba: np.ndarray, width: int, height: int, glow: bool) -> Image.Image:
    image = Image.fromarray(rgba, mode="RGBA")
    if glow:
        blurred = image.filter(ImageFilter.GaussianBlur(radius=2 * SUPERSAMPLE))
        glow_rgba = np.array(blurred, dtype=np.float32)
        glow_rgba[:, :, 3] *= 0.28
        image = Image.alpha_composite(Image.fromarray(glow_rgba.astype(np.uint8), "RGBA"), image)
    if (width, height) != image.size:
        image = image.resize((width, height), Image.Resampling.LANCZOS)
    return image


def speed_curve_row(speeds, width: int, height: int, palette: str = DEFAULT_PALETTE) -> Image.Image:
    """Mountain silhouette: height = smoothed speed, colour = the palette."""
    ss = SUPERSAMPLE
    w, h = max(2, width * ss), max(4, height * ss)
    pad_top, pad_bot = int(6 * ss), int(3 * ss)
    usable = max(1, h - pad_top - pad_bot)

    norm, smooth = _prepare(speeds, w)
    y_norm = np.power(norm, 0.85)
    y_curve = (h - pad_bot) - y_norm * usable

    rgb = palette_rgb(palette, norm, smooth)
    grid = np.arange(h, dtype=np.float32)[:, None]
    top = y_curve[None, :]
    below = grid >= top
    baseline = np.maximum((h - pad_bot) - top, 1.0)
    depth = np.clip((grid - top) / baseline, 0.0, 1.0)
    alpha = np.where(below, 0.82 * np.power(1.0 - depth, 1.35) + 0.06, 0.0)
    alpha *= np.clip(norm[None, :] * 4.0, 0.15, 1.0)

    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[:, :, :3] = rgb[None, :, :]
    rgba[:, :, 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)

    rim = np.clip(rgb.astype(np.float32) * 1.15 + 30, 0, 255)
    distance = np.abs(grid - top)
    half_w = 1.1 * ss
    stroke = np.clip(1.0 - (distance - half_w * 0.5) / (half_w * 0.8), 0.0, 1.0)
    stroke *= np.clip(norm[None, :] * 3.0 + 0.35, 0.35, 1.0)

    blend = stroke[:, :, None]
    out_rgb = rgba[:, :, :3].astype(np.float32) * (1.0 - blend) + rim[None, :, :] * blend
    out_alpha = np.maximum(rgba[:, :, 3].astype(np.float32), stroke * 255.0)
    rgba[:, :, :3] = np.clip(out_rgb, 0, 255).astype(np.uint8)
    rgba[:, :, 3] = np.clip(out_alpha, 0, 255).astype(np.uint8)
    return _finish(rgba, width, height, glow=True)


def mirrored_wave_row(speeds, width: int, height: int, palette: str = DEFAULT_PALETTE) -> Image.Image:
    """Audio-style wave mirrored around the row centre."""
    ss = SUPERSAMPLE
    w, h = max(2, width * ss), max(4, height * ss)
    pad = int(4 * ss)

    norm, smooth = _prepare(speeds, w)
    half = np.power(norm, 0.85) * (h / 2.0 - pad)

    rgb = palette_rgb(palette, norm, smooth)
    grid = np.arange(h, dtype=np.float32)[:, None]
    centre = h / 2.0
    distance = np.abs(grid - centre)
    span = np.maximum(half[None, :], 1e-6)
    inside = distance <= span
    ratio = np.clip(distance / span, 0.0, 1.0)
    alpha = np.where(inside, 0.86 * np.power(1.0 - ratio, 1.1) + 0.06, 0.0)
    alpha *= np.clip(norm[None, :] * 3.0, 0.15, 1.0)

    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[:, :, :3] = rgb[None, :, :]
    rgba[:, :, 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)

    # crisp edge outline on both sides
    rim = np.clip(rgb.astype(np.float32) * 1.2 + 24, 0, 255)
    edge = np.abs(distance - span)
    stroke = np.clip(1.0 - (edge - 0.5 * ss) / (0.9 * ss), 0.0, 1.0)
    stroke *= np.clip(norm[None, :] * 3.0 + 0.3, 0.3, 1.0)
    blend = stroke[:, :, None]
    out_rgb = rgba[:, :, :3].astype(np.float32) * (1.0 - blend) + rim[None, :, :] * blend
    out_alpha = np.maximum(rgba[:, :, 3].astype(np.float32), stroke * 255.0)
    rgba[:, :, :3] = np.clip(out_rgb, 0, 255).astype(np.uint8)
    rgba[:, :, 3] = np.clip(out_alpha, 0, 255).astype(np.uint8)

    # faint centre guide
    centre_row = int(min(h - 1, max(0, round(centre))))
    rgba[centre_row, :, 3] = np.maximum(rgba[centre_row, :, 3], 70)
    return _finish(rgba, width, height, glow=True)


def position_fill(positions, width: int, height: int, rgb=(210, 225, 255),
                  peak_alpha: float = 0.12) -> Image.Image:
    """Very light vertical gradient under a 0..100 position curve."""
    ss = SUPERSAMPLE
    w, h = max(2, width * ss), max(4, height * ss)
    values = np.asarray(positions, dtype=np.float32)
    if values.size < 2:
        values = np.zeros(2, dtype=np.float32)
    sampled = np.interp(np.linspace(0.0, 1.0, w), np.linspace(0.0, 1.0, values.size), values)
    top = (1.0 - np.clip(sampled / 100.0, 0.0, 1.0)) * (h - 1)

    grid = np.arange(h, dtype=np.float32)[:, None]
    inside = grid >= top[None, :]
    depth = np.clip((grid - top[None, :]) / np.maximum(h - top[None, :], 1.0), 0.0, 1.0)
    alpha = np.where(inside, peak_alpha * np.power(1.0 - depth, 1.4), 0.0)

    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[:, :, :3] = np.array(rgb, dtype=np.uint8)[None, None, :]
    rgba[:, :, 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA").resize((width, height), Image.Resampling.LANCZOS)


def render_row(style: str, speeds, width: int, height: int,
               palette: str = DEFAULT_PALETTE) -> Image.Image:
    if style == "mirrored_wave":
        return mirrored_wave_row(speeds, width, height, palette)
    return speed_curve_row(speeds, width, height, palette)
