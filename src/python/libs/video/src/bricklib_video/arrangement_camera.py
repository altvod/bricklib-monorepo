"""Plan orthographic camera targets and half-heights on the clip's sample grid."""

import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter1d
from scipy.optimize import linprog

from bricklib_core.orchestration.cancellation import raise_if_cancelled
from bricklib_video.arrangement_motion import ease, turn
from bricklib_video.arrangements import corners


def smooth(values, seconds, rate):
    if not seconds:
        return values
    sigma = min(seconds * rate / 4, len(values))
    return gaussian_filter1d(values, sigma, axis=0, mode="nearest")


def stabilize(values, threshold):
    """Ignore small excursions inside a dead band, symmetrically in playback."""
    if not threshold:
        return values

    def follow(rows):
        result = rows.copy()
        for i in range(1, len(rows)):
            delta = rows[i] - result[i - 1]
            distance = np.linalg.norm(delta)
            result[i] = rows[i] - delta * (threshold / max(distance, threshold))
        return result

    return (follow(values) + follow(values[::-1])[::-1]) / 2


def fit_static(samples, reference, margin):
    """Fit every projected edge while penalizing off-center orbit pivots."""
    directions, edges = [], []
    for axes, low, high in samples:
        directions.extend((axes, -axes))
        edges.extend((high, -low))
    if not edges:
        raise ValueError("No visible geometry selected for framing")
    normals = np.concatenate(directions)
    offsets = np.concatenate(edges) - normals @ reference
    # Prefer the original center on axes with spare space (including depth).
    identity = np.eye(3)
    matrix = np.vstack(
        (
            np.column_stack(
                (-normals, -np.ones(len(normals)), np.zeros((len(normals), 3)))
            ),
            np.block(
                [
                    [identity, np.zeros((3, 1)), -identity],
                    [-identity, np.zeros((3, 1)), -identity],
                ]
            ),
        )
    )
    result = linprog(
        [0, 0, 0, 1, 0.12, 0.12, 0.12],
        matrix,
        np.r_[-offsets, np.zeros(6)],
        bounds=[(None, None)] * 3 + [(0, None)] * 4,
    )
    if not result.success:
        raise ValueError("Cannot fit arrangement camera")
    shift = result.x[:3]
    return reference + shift, max(0.01, (offsets - normals @ shift).max()) * margin


class CameraPlan:
    """One deterministic trajectory shared by all requests at a given rate."""

    def __init__(self, sequence, motions, camera, aspect, rate, center, half):
        self.sequence = sequence
        self.motions = motions
        self.camera = camera
        self.aspect = aspect
        self.rate = rate
        self.center = center
        self.half = half
        self.count = sequence.frames(rate)
        self.settings = f = camera.get("framing", {})
        self.margin = 1 + f.get("margin_ratio", 0.1)
        self.views = None
        mode = f.get("mode", "static" if "bounds" in f else "static-scene")
        if mode in ("static-model", "static-scene"):
            return
        if mode == "static" and f.get("bounds") == "explicit":
            self.center = np.array(f["target_mm"])
            self.half = f["width_mm"] / (2 * aspect)
            return
        self.local = {
            kind: corners(box, np.eye(4)) for kind, box in sequence.scene.boxes.items()
        }
        self.endpoints = [self.endpoint(state) for state in sequence.scene.states]
        if mode == "static":
            self.center, self.half = fit_static(self.samples(), center, self.margin)
        else:
            self.views = self.follow(mode)

    def at(self, frame):
        if self.views is None:
            return self.center, self.half
        return self.views[0][frame], self.views[1][frame]

    def axes(self, frame):
        right, up = self.sequence.scene.axes
        axes = np.array([right / self.aspect, up])
        if orbit := self.camera.get("orbit"):
            t = frame / max(1, self.count - 1)
            rot = turn(orbit, 1 - t if self.sequence.reverse else t, self.center)
            axes = axes @ rot[:3, :3].T
        return axes

    def endpoint(self, state):
        parts = [
            self.local[b.kind] @ b.pose[:3, :3].T + b.pose[:3, 3]
            for b in state.values()
            if not b.reserve or self.settings.get("include_leftovers", True)
        ]
        return np.concatenate(parts) if parts else np.empty((0, 3))

    def geometry(self, index, p, tracking):
        raise_if_cancelled()
        m = self.motions[index]
        s = m.schedule
        clock = (1 - p if s.reverse else p) * s.duration
        parts, weights = [], []
        for key, (matrix, opacity) in m.sample(p).items():
            if opacity <= 0:
                continue
            a, b = m.src.get(key), m.dst.get(key)
            u = np.clip((clock - s.starts[key]) / s.flight, 0, 1)
            t = 1 - u if s.reverse else u
            if t < 1e-9 or t > 1 - 1e-9:
                t = round(t)
            if (
                a is None
                and t < 1
                and not self.settings.get("include_entrances", False)
            ):
                continue
            if b is None and t > 0 and not self.settings.get("include_exits", False):
                continue
            if not self.settings.get("include_leftovers", True) and not any(
                x and not x.reserve
                for x in (a if t < 1 else None, b if t > 0 else None)
            ):
                continue
            parts.append(self.local[key[0]] @ matrix[:3, :3].T + matrix[:3, 3])
            moving = key in m.paths and 0 < t < 1
            weights.append(
                1
                if not moving or tracking == "all"
                else 0
                if tracking == "settled"
                else (2 * t - 1) ** 2
            )
        if not parts:
            return None, None
        points = np.array(parts)
        full = points.reshape(-1, 3)
        if tracking == "settled":
            preferred = points[np.array(weights) > 0].reshape(-1, 3)
            return full, preferred if len(preferred) else None
        if tracking == "weighted":
            weights = np.array(weights)[:, None, None]
            focus = (points.mean(axis=1) * weights[:, 0]).sum(axis=0) / max(
                weights.sum(), 1e-9
            )
            if weights.sum() > 1e-8:
                return full, (focus + (points - focus) * weights).reshape(-1, 3)
        return full, full

    def samples(self):
        if self.settings.get("bounds") == "arrangements":
            ids = self.settings.get("arrangements", "all")
            selected = (
                self.endpoints if ids == "all" else [self.endpoints[i] for i in ids]
            )
            points = np.concatenate(selected)
            if not len(points):
                raise ValueError("Choose a nonempty framing arrangement")
            for frame in range(self.count if self.camera.get("orbit") else 1):
                axes = self.axes(frame)
                xy = points @ axes.T
                yield axes, xy.min(axis=0), xy.max(axis=0)
        else:
            for frame in range(self.count):
                axes = self.axes(frame)
                points, _ = self.geometry(
                    *self.sequence.locate(frame, self.rate), "all"
                )
                if points is not None:
                    xy = points @ axes.T
                    yield axes, xy.min(axis=0), xy.max(axis=0)

    def fit(self, points, axes):
        center = (points.min(axis=0) + points.max(axis=0)) / 2
        xy = (points - center) @ axes.T
        midpoint = (xy.min(axis=0) + xy.max(axis=0)) / 2
        center += (midpoint / (axes**2).sum(axis=1)) @ axes
        return center, max(0.01, np.abs(xy - midpoint).max() * self.margin)

    def shot(self, index, p, axes):
        f = self.settings
        a, b = self.endpoints[index : index + 2]
        wide = self.fit(np.concatenate((a, b)), axes)
        left = self.fit(a, axes) if len(a) else wide
        right = self.fit(b, axes) if len(b) else wide
        curve = f.get("easing", "ease-in-out")
        pull = ease(p, {"end_ratio": 0.25, **f.get("pull_back", {})}, curve)
        push = ease(p, {"start_ratio": 0.7, **f.get("push_in", {})}, curve)
        weights = np.array([1 - pull, pull - push, push])
        targets, sizes = zip(left, wide, right, strict=True)
        return weights @ np.array(targets), np.exp(weights @ np.log(sizes))

    def follow(self, mode):
        f = self.settings
        preferred, limits = [], []
        for frame in range(self.count):
            i, p = self.sequence.locate(frame, self.rate)
            axes = self.axes(frame)
            points, focus = self.geometry(i, p, f.get("tracking", "weighted"))
            if mode == "cinematic":
                preferred.append(self.shot(i, p, axes))
            else:
                preferred.append(self.fit(focus, axes) if focus is not None else None)
            if points is None:
                limits.append(None)
            else:
                xy = points @ axes.T
                limits.append((axes, xy.min(axis=0), xy.max(axis=0)))
        known = [i for i, v in enumerate(preferred) if v is not None]
        if not known:
            return np.tile(self.center, (self.count, 1)), np.full(self.count, self.half)
        rows = np.array(
            [np.r_[preferred[i][0], np.log(preferred[i][1])] for i in known]
        )
        path = np.column_stack(
            [np.interp(np.arange(self.count), known, col) for col in rows.T]
        )
        targets, zoom = path[:, :3], path[:, 3]
        if mode == "dynamic":
            stability = f.get("stability", {})
            smoothing = f.get("smoothing", {})
            targets = smooth(
                stabilize(
                    targets,
                    self.half * 2 * stability.get("position_tolerance_ratio", 0),
                ),
                smoothing.get("position_seconds", 1.5),
                self.rate,
            )
            zoom = smooth(
                stabilize(zoom, np.log1p(stability.get("zoom_tolerance_ratio", 0))),
                smoothing.get("zoom_seconds", 2),
                self.rate,
            )
        sizes = np.maximum(np.exp(zoom), self.half * f.get("minimum_ratio", 0.3))
        if f.get("containment", "visible") == "visible":
            # Widen ahead of a constraint and release gradually. Keep exact safety
            # even for an isolated peak or a frame at either end of the shot.
            need = np.zeros(self.count)
            for i, limit in enumerate(limits):
                if limit is not None:
                    axes, low, high = limit
                    xy = axes @ targets[i]
                    need[i] = max((high - xy).max(), (xy - low).max()) * self.margin
            extra = np.maximum(need - sizes, 0)
            envelope = maximum_filter1d(
                extra, 2 * round(self.rate * 0.35) + 1, mode="nearest"
            )
            sizes += np.maximum(extra, smooth(envelope, 0.6, self.rate))
        return targets, sizes
