"""Camera-facing port glyphs with depth from the exact transformed triangles."""

from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw

from bricklib_core.orchestration.cancellation import raise_if_cancelled


@dataclass(frozen=True)
class PortLayer:
    """Sparse samples of a blue and white glyph, with surface crossing counts."""

    name: str
    tail: tuple[float, float]
    x: np.ndarray
    y: np.ndarray
    depth: np.ndarray
    layers: np.ndarray
    ink: np.ndarray


def _project(matrix, points):
    clip = points @ matrix[:, :3].T + matrix[:, 3]
    ndc = clip[..., :3] / clip[..., 3:]
    return ndc * (0.5, -0.5, 1) + (0.5, 0.5, 0)


def _crossings(triangles, x, y, depth):
    """Count distinct triangle hits closer than each glyph pixel in NDC.

    Bound work by intersecting face boxes with the sparse footprint. Interpolate
    post-projection depth on both the triangle and the glyph at pixel centers.
    """
    counts = np.zeros(len(x), dtype=np.uint8)
    if not len(x):
        return counts
    left, top = x.min(), y.min()
    right, bottom = x.max(), y.max()
    lookup = np.full((bottom - top + 1, right - left + 1), -1, dtype=np.int32)
    lookup[y - top, x - left] = np.arange(len(x))
    lo = np.maximum(np.ceil(triangles[:, :, :2].min(axis=1) - 0.5), (left, top))
    hi = np.minimum(np.floor(triangles[:, :, :2].max(axis=1) - 0.5), (right, bottom))
    valid = (hi >= lo).all(axis=1)
    lo = lo[valid].astype(int)
    extent = hi[valid].astype(int) - lo + 1
    faces = triangles[valid]
    sizes = extent.prod(axis=1)
    ends = sizes.cumsum()
    start = 0
    hits = []
    while start < len(faces):
        raise_if_cancelled()
        offset = ends[start] - sizes[start]
        stop = max(start + 1, np.searchsorted(ends, offset + 250000, side="right"))
        face = np.repeat(np.arange(start, stop), sizes[start:stop])
        index = np.arange(len(face)) + offset - (ends[face] - sizes[face])
        px = lo[face, 0] + index % extent[face, 0]
        py = lo[face, 1] + index // extent[face, 0]
        sample = lookup[py - top, px - left]
        keep = sample >= 0
        sample = sample[keep]
        a, b, c = faces[face[keep]].transpose(1, 2, 0)
        u, v = b - a, c - a
        dx = x[sample] + 0.5 - a[0]
        dy = y[sample] + 0.5 - a[1]
        det = u[0] * v[1] - u[1] * v[0]
        with np.errstate(divide="ignore", invalid="ignore"):
            s = (dx * v[1] - dy * v[0]) / det
            t = (dy * u[0] - dx * u[1]) / det
            z = a[2] + s * u[2] + t * v[2]
            mask = (
                (s >= 0)
                & (t >= 0)
                & (s + t <= 1)
                & (z >= -1)
                & (z < depth[sample] - 1e-7)
            )
        hits.append((sample[mask], z[mask]))
        start = stop
    if hits:
        samples, z = (np.concatenate(values) for values in zip(*hits, strict=True))
        if len(samples):
            order = np.lexsort((z, samples))
            samples = samples[order]
            unique = np.r_[True, (np.diff(samples) != 0) | (np.diff(z[order]) > 1e-7)]
            counts = np.minimum(
                255, np.bincount(samples[unique], minlength=len(x))
            ).astype("u1")
    return counts


def _glyph(start, end, unit, size):
    """Draw the flat glyph and assign it the depth of its 3D centerline."""
    image = Image.new("L", (size, size))
    draw = ImageDraw.Draw(image)
    x, y, z = start
    dx, dy, dz = end - start
    length = np.hypot(dx, dy)
    head_on = length < unit * 0.085
    if not head_on:
        dx, dy = dx / length, dy / length

    def at(along, side=0):
        return (x + dx * along - dy * side, y + dy * along + dx * side)

    for color, pad in ((1, unit * 0.009), (2, 0)):
        if head_on:
            draw.circle((x, y), unit * 0.054 + pad, fill=color)
        else:
            head = min(unit * 0.107, length * 0.62)
            draw.line(
                [at(head * 0.85), at(length)],
                color,
                max(1, round(unit * 0.023 + 2 * pad)),
            )
            draw.polygon(
                [
                    at(unit * 0.025 - pad),
                    at(head + pad, head * 0.48 + pad),
                    at(head + pad, -head * 0.48 - pad),
                ],
                color,
            )
            draw.circle((x, y), unit * 0.028 + pad, fill=color)
    if head_on:
        draw.circle((x, y), unit * 0.041, fill=1)
        if dz > 0:  # Outward normal points away. Arrow points towards the viewer.
            draw.circle((x, y), unit * 0.019, fill=2)
        else:
            for sign in (-1, 1):
                r = unit * 0.028
                draw.line(
                    [(x - r, y - sign * r), (x + r, y + sign * r)],
                    2,
                    max(1, round(0.012 * unit)),
                )
    else:
        draw.circle((x, y), unit * 0.012, fill=1)
    mask = np.asarray(image)
    py, px = np.nonzero(mask)
    depth = np.full(len(px), z)
    if not head_on:
        along = (px + 0.5 - x) * dx + (py + 0.5 - y) * dy
        origin = (px + 0.5 - x) ** 2 + (py + 0.5 - y) ** 2 <= (unit * 0.037) ** 2
        depth += dz * np.where(origin, 0, np.clip(along / length, 0, 1))
    return px, py, depth, mask[py, px] == 2


def port_layers(clip, meshes, arrows, extent, scale=1, size=960):
    """Fit the same crop around every port and the default square render."""
    triangles = np.concatenate(
        [_project(clip, vertices)[faces] for vertices, faces in meshes]
    )
    points = triangles.reshape(-1, 3)
    low = points[:, :2].min(axis=0)
    high = points[:, :2].max(axis=0)
    unit = max(high - low) * scale
    segments = []
    for arrow in arrows:
        start = np.asarray(arrow.origin)
        end = start + np.asarray(arrow.outward) * extent * 0.45 * scale
        segment = _project(clip, np.array([start, end]))
        segments.append(segment)
        low = np.minimum(low, segment[:, :2].min(axis=0) - unit * 0.08)
        high = np.maximum(high, segment[:, :2].max(axis=0) + unit * 0.08)
    factor = round(size * 0.95 / max(high - low))
    offset = np.rint((size - (low + high) * factor) / 2).astype(int)
    triangles[:, :, :2] = triangles[:, :, :2] * factor + offset
    result = []
    for arrow, segment in zip(arrows, segments, strict=True):
        raise_if_cancelled()
        segment[:, :2] = segment[:, :2] * factor + offset
        px, py, depth, ink = _glyph(*segment, unit * factor, size)
        layers = _crossings(triangles, px, py, depth)
        result.append(
            PortLayer(arrow.name, tuple(segment[1, :2]), px, py, depth, layers, ink)
        )
    return (int(offset[0]), int(offset[1]), factor), result
