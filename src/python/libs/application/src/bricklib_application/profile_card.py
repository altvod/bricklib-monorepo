"""Fixed-size brick profile typography and layout in export pixels."""

from functools import lru_cache
from importlib.util import find_spec
from math import ceil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from bricklib_assets.asset_library.geometry.transformation import (
    RawRotationStep,
    RawTranslationStep,
)

SIZES = {"landscape": (3600, 2400), "portrait": (2400, 3600), "square": (3000, 3000)}
LABELS = ("90°", "180°", "270°", "Front", "Right", "Top", "Back", "Left", "Bottom")
INK = "#132840"
MUTED = "#49647b"
ACCENT = "#175ec9"
LINE = "#cedde9"


def profile_options(value):
    if not isinstance(value, dict):
        raise ValueError("Expected brick profile settings")
    layout = value.get("layout", "landscape")
    mode = value.get("connections", "standard")
    transparent = value.get("transparent", False)
    if (
        not isinstance(layout, str)
        or layout not in SIZES
        or mode not in ("none", "standard", "detailed", "auto")
        or not isinstance(transparent, bool)
    ):
        raise ValueError("Invalid brick profile settings")
    width, height = SIZES[layout]
    return dict(width=width, height=height, connections=mode, transparent=transparent)


@lru_cache(maxsize=256)
def _font(size, bold=False):
    # Open Sans ships with the installed rendering backend on every platform.
    root = Path(find_spec("pyrender").origin).parent / "fonts"
    return ImageFont.truetype(
        str(root / ("OpenSans-Bold.ttf" if bold else "OpenSans-Regular.ttf")), size
    )


def _placement(step):
    def vector(v):
        return v.dx.body, v.dy.body, v.dz.body

    if isinstance(step, RawTranslationStep):
        return "Translate (" + ", ".join(vector(step.vector)) + ")"
    if isinstance(step, RawRotationStep):
        origin = step.axis.origin
        point = (origin.x.body, origin.y.body, origin.z.body)
        direction = vector(step.axis.direction)
        axes = {("1", "0", "0"): "X", ("0", "1", "0"): "Y", ("0", "0", "1"): "Z"}
        axis = axes.get(direction, "(" + ", ".join(direction) + ")")
        if point != ("0", "0", "0"):
            axis += " at (" + ", ".join(point) + ")"
        return f"Rotate {axis}   {step.angle.body}"
    return "Identity"


def _entry(connection, detailed):
    lines = [(connection.name.name, True), (connection.connection_port_id.value, False)]
    if detailed:
        lines.extend((_placement(s), False) for s in connection.offset.steps)
        if not connection.offset.steps:
            lines.append(("Identity", False))
    return [(line, bold) for text, bold in lines for line in text.splitlines()]


def _grid(connections, width, height, detailed):
    # Evaluate every column count against actual text widths and line counts.
    entries = [_entry(c, detailed) for c in connections]
    longest = (
        max(_font(100, bold).getlength(s) for lines in entries for s, bold in lines)
        / 100
    )
    lines = max(map(len, entries))
    best = None
    for cols in range(1, len(entries) + 1):
        rows = ceil(len(entries) / cols)
        w, h = width / cols, height / rows
        if detailed:
            side = min(w * 0.41, h * 0.94)
            size = min(44, (w - side - 36) / longest, (h - 20) / (lines * 1.38))
        else:
            size = min(46, (w - 32) / longest, h * 0.30 / (lines * 1.38))
            side = min(w * 0.94, h - 16 - size * lines * 1.38)
        score = min(size, side / 7) + side / 100
        if best is None or score > best[0]:
            best = (score, cols, w, h, side, max(1, int(size)), entries)
    return best[1:]


def connection_grid(connections, width, height, mode):
    if mode == "detailed" or (mode == "auto" and len(connections) <= 6):
        grid = _grid(connections, width, height, True)
        if mode == "detailed" or (grid[4] >= 30 and grid[3] >= 255):
            return True, grid
    return False, _grid(connections, width, height, False)


def xray_image(path):
    with Image.open(path) as source:
        image = source.convert("RGBA")
    # The GL blend pass attenuates alpha twice against a clear background.
    # Lift the faint surfaces and emphasize depth breaks at thumbnail scale.
    alpha = image.getchannel("A")
    edges = alpha.filter(ImageFilter.FIND_EDGES).filter(ImageFilter.MaxFilter(5))
    image.putalpha(alpha.point(lambda a: min(86, a * 3)))
    outline = Image.new("RGBA", image.size, INK)
    outline.putalpha(edges.point(lambda a: min(160, a * 5)))
    image.alpha_composite(outline)
    return image


def framed_image(image, crop, size):
    """Match the pixel centers used for the depth tests."""
    left, top, side = crop
    base = Image.new("RGBA", (size, size))
    base.alpha_composite(
        image.resize((side, side), Image.Resampling.LANCZOS), (left, top)
    )
    return base


def _connection_images(base, arrows):
    for arrow in arrows:
        result = np.array(base)
        x, y = arrow.x, arrow.y
        # Fade ink and outline together into the actual X-ray image. Keep the
        # background alpha for transparent exports. Two crossings at 20% leave
        # about 33% of the original contrast.
        coverage = (0.8 ** (2.5 * arrow.layers))[:, None]
        color = np.where(arrow.ink[:, None], (23, 94, 201), (255, 255, 255))
        background_alpha = result[y, x, 3:] / 255 * (1 - coverage)
        alpha = coverage + background_alpha
        result[y, x, :3] = np.rint(
            (coverage * color + background_alpha * result[y, x, :3]) / alpha
        )
        result[y, x, 3:] = np.rint(255 * alpha)
        yield Image.fromarray(result)


def compose(
    options, asset_id, geometry_id, materials, dimensions, connections, frames, arrows
):
    width, height = options["width"], options["height"]
    card = Image.new(
        "RGBA", (width, height), (0, 0, 0, 0) if options["transparent"] else "white"
    )
    draw = ImageDraw.Draw(card)
    margin = 100
    inner = width - 2 * margin

    def text(x, y, value, size, color=INK, bold=False, anchor="lm", limit=None):
        font = _font(size, bold)
        if limit and font.getlength(value) > limit:
            font = _font(max(1, int(size * limit / font.getlength(value))), bold)
        draw.text((x, y), value, font=font, fill=color, anchor=anchor)

    def picture(index, x, y, w, h, crop=True):
        with Image.open(frames[index]) as source:
            image = source.convert("RGBA")
        if crop and (
            box := image.getchannel("A").point(lambda a: 255 if a > 10 else 0).getbbox()
        ):
            image = image.crop(box)
        factor = min(w / image.width, h / image.height)
        image = image.resize(
            (max(1, round(image.width * factor)), max(1, round(image.height * factor))),
            Image.Resampling.LANCZOS,
        )
        card.alpha_composite(
            image, (round(x + (w - image.width) / 2), round(y + (h - image.height) / 2))
        )

    def rule(y):
        draw.line((margin, y, width - margin, y), fill=LINE, width=3)

    draw.rounded_rectangle((margin, 76, margin + 15, 207), radius=7, fill=ACCENT)
    text(margin + 52, 135, asset_id, 128, bold=True, limit=inner - 690)
    text(width - margin, 101, "BRICK PROFILE", 37, ACCENT, True, "rm")
    measure = "    ".join(
        f"{axis}  {value:.2f}".rstrip("0").rstrip(".")
        for axis, value in zip("XYZ", dimensions, strict=True)
    )
    text(width - margin, 177, measure + "  mm", 39, MUTED, False, "rm", 610)
    top = 266
    if materials:
        labels = [("Geometry   " + geometry_id, None), *materials]
        # Reserve a bounded header even on bricks with many materialized parts.
        for size in range(36, 0, -1):
            x = margin
            row = 0
            placements = []
            for label, color in labels:
                length = _font(size).getlength(label) + (1.5 * size if color else 0)
                if x > margin and x + length > width - margin:
                    x = margin
                    row += 1
                placements.append((x, row, label, color))
                x += length + 2 * size
            if row * size * 1.65 <= 120:
                break
        for x, row, label, color in placements:
            y = top + row * size * 1.65
            if color:
                draw.ellipse(
                    (x, y - size / 2, x + size, y + size / 2),
                    fill=color,
                    outline=MUTED,
                    width=2,
                )
                x += 1.5 * size
            text(x, y, label, size, MUTED, limit=inner - 2 * size)
        top = round(y)
        top += 68
    rule(top)
    n = len(connections)
    bottom = height - 80
    if n:
        fraction = 0.32 if n <= 4 else 0.39 if n <= 8 else 0.54
        bottom = round(height * (1 - fraction))
    area = bottom - top - 74
    portrait = width < height
    main_w = inner * (0.76 if portrait else 0.51)
    main_h = area - (inner / 6 + 74 if portrait else 0)
    picture(0, margin + 44, top + 80, main_w - 88, main_h - 100)
    for i, label in enumerate(LABELS):
        if portrait and i >= 3:
            w, h = inner / 6, area - main_h
            x, y = margin + (i - 3) * w, top + 40 + main_h
        else:
            cols = 1 if portrait else 3
            w, h = (inner - main_w) / cols, main_h / 3
            x, y = margin + main_w + (i % cols) * w, top + 36 + (i // cols) * h
        picture(i + 1, x + 18, y + 12, w - 36, h - 90, False)
        text(x + w / 2, y + h - 45, label, 35, MUTED, True, "mm")
    if not n:
        return card
    rule(bottom)
    text(margin, bottom + 78, "CONNECTIONS", 40, ACCENT, True)
    text(margin + 342, bottom + 78, str(n).zfill(2), 40, MUTED)
    start = bottom + 146
    detailed, (cols, w, h, side, size, entries) = connection_grid(
        connections, inner, height - start - 58, options["connections"]
    )
    images = _connection_images(frames[10], arrows)
    for i, (lines, image) in enumerate(zip(entries, images, strict=True)):
        length = max(1, round(side - (22 if detailed else 10)))
        image = image.resize((length, length), Image.Resampling.LANCZOS)
        x = margin + (i % cols) * w
        y = start + (i // cols) * h
        if i % cols:
            draw.line((x, y + 20, x, y + h - 20), fill=LINE, width=2)
        if i >= cols:
            draw.line((x + 18, y, x + w - 18, y), fill=LINE, width=2)
        line = size * 1.38
        if detailed:
            card.alpha_composite(image, (round(x + 14), round(y + (h - length) / 2)))
            tx, ty, anchor = x + side + 12, y + (h - line * (len(lines) - 1)) / 2, "lm"
        else:
            card.alpha_composite(image, (round(x + (w - length) / 2), round(y + 5)))
            tx, ty, anchor = x + w / 2, y + side + line / 2, "mm"
        for j, (value, bold) in enumerate(lines):
            text(
                tx,
                ty + j * line,
                value,
                size,
                INK if bold else ACCENT if j == 1 else MUTED,
                bold,
                anchor,
            )
    return card
