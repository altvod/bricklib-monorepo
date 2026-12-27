"""Random-access sampling of rigid brick paths and visibility."""

import math
from random import Random

import numpy as np
from scipy.spatial.transform import Rotation

from bricklib_manuals.animation.style import AnimationEasing
from bricklib_video.animation import ease_progress
from bricklib_video.arrangements import matrix, pose
from bricklib_video.manual_rendering import (
    _enactment_transform,
    _sample_remaining_steps,
)


def ease(t, settings, default="linear"):
    start = settings.get("start_ratio", 0)
    end = settings.get("end_ratio", 1)
    return ease_progress(
        (t - start) / (end - start), AnimationEasing(settings.get("easing", default))
    )


def turn(config, t, pivot):
    angle = config["angle_degrees"] * ease(t, config)
    axis = config.get("axis", "z")
    center = np.asarray(config.get("pivot_mm", pivot))
    m = pose()
    m[:3, :3] = Rotation.from_euler(axis, angle, degrees=True).as_matrix()
    m[:3, 3] = center - m[:3, :3] @ center
    return m


def unit(v):
    size = np.linalg.norm(v)
    return v / size if size > 1e-8 else np.array([1.0, 0, 0])


def interpolate(a, b, t):
    result = pose()
    result[:3, 3] = a[:3, 3] * (1 - t) + b[:3, 3] * t
    delta = Rotation.from_matrix(b[:3, :3] @ a[:3, :3].T)
    result[:3, :3] = Rotation.from_rotvec(t * delta.as_rotvec()).as_matrix() @ a[:3, :3]
    return result


def enact(brick, t):
    anchor, steps = brick.enactment
    remaining = _sample_remaining_steps(steps, len(steps), 1 - t)
    return (
        brick.pose
        @ np.linalg.inv(matrix(anchor))
        @ matrix(_enactment_transform(anchor, remaining))
    )


def direction(brick, center, random_axis):
    if brick.enactment:
        for t in (0.01, 0.5, 1.0):
            delta = enact(brick, t)[:3, 3] - brick.pose[:3, 3]
            if np.linalg.norm(delta) > 1e-7:
                return unit(delta)
    if brick.direction:
        return unit(np.asarray(brick.direction))
    v = brick.pose[:3, 3] - center
    return unit(v) if np.linalg.norm(v) > 1e-6 else random_axis


def constraint(brick, config, axis, scale):
    if brick is None or config.get("mode") == "none":
        return None
    if config.get("mode") == "full":
        if not brick.enactment:
            if brick.parent is not None:
                raise ValueError(f"No enactment path for {brick.key}")
            return None
        return lambda u: enact(brick, u)
    if brick.parent is None:
        return None
    return lambda u: (
        pose(axis * config.get("distance_mm", scale * 0.12) * u) @ brick.pose
    )


def flight(a, b, t, path, rng, departure=None, approach=None):
    result = interpolate(a, b, t)
    kind = path.get("type", "straight")
    if kind == "straight":
        return result
    delta = b[:3, 3] - a[:3, 3]
    # Hermite endpoint tangents connect the free curve to authored motion.
    if departure:
        start = (a[:3, 3] - departure(0.999)[:3, 3]) * 1000
        result[:3, 3] += t * (1 - t) ** 2 * (start * (4 if approach else 3) - delta)
    if approach:
        end = (approach(0.999)[:3, 3] - b[:3, 3]) * 1000
        result[:3, 3] += t * t * (t - 1) * (end * (4 if departure else 3) - delta)
    axis = unit(delta)
    x = unit(np.cross(axis, np.eye(3)[np.argmin(abs(axis))]))
    y = np.cross(axis, x)
    variation = path.get("variation", 1)
    angle = rng.random() * math.tau * variation
    radius = np.linalg.norm(delta) * path.get("curvature_ratio", 0.3)
    if kind == "spiral":
        angle += (
            math.tau
            * path.get("turns", 2)
            * t
            * (-1 if path.get("handedness") == "left" else 1)
        )
        radius = path.get("radius_mm", radius) * (1 - t) * 2
    result[:3, 3] += (
        16 * (t * (1 - t)) ** 2 * radius * (x * math.cos(angle) + y * math.sin(angle))
    )
    return result


def visibility(options, u, enter):
    cfg = options.get("appearance", {})
    kind = cfg.get(
        "type", "fade" if options.get("mode") in ("materialize", "fade") else "visible"
    )
    if kind == "visible":
        return 1.0
    value = (
        float(u >= cfg.get("start_ratio", 0.5)) if kind == "instant" else ease(u, cfg)
    )
    return value if enter else 1 - value


class Motion:
    """Sample a transition on a shared clock."""

    def __init__(self, sequence, index, center, radius):
        self.schedule = sequence.schedules[index]
        self.settings = sequence.scene.settings[index]
        self.src, self.dst = sequence.scene.states[index : index + 2]
        self.center = center
        self.radius = radius
        self.axes = sequence.scene.axes
        self.trajectory = self.settings.get("trajectory", {})
        self.paths = {}
        for key in self.schedule.starts:
            src = self.src.get(key)
            dst = self.dst.get(key)
            if (
                src
                and dst
                and np.allclose(src.pose, dst.pose, rtol=0, atol=1e-8)
                and key not in self.schedule.parents
            ):
                continue
            rng = Random(f"{self.settings['seed']}/{key}")
            axis = unit(np.array([rng.uniform(-1, 1) for _ in range(3)]))
            a = (
                direction(src, center, axis)
                if src and self.trajectory.get("departure", {}).get("mode") != "none"
                else axis
            )
            b = (
                direction(dst, center, axis)
                if dst and self.trajectory.get("approach", {}).get("mode") != "none"
                else axis
            )
            start = src.pose if src else self.generated(dst, b, True)
            end = dst.pose if dst else self.generated(src, a, False)
            distance = np.linalg.norm(end[:3, 3] - start[:3, 3])
            departure = constraint(
                src, self.trajectory.get("departure", {}), a, distance
            )
            approach = constraint(dst, self.trajectory.get("approach", {}), b, distance)
            if not distance and (not src or not dst):
                departure = approach = None
            self.paths[key] = (start, end, departure, approach, rng.random())

    def generated(self, brick, axis, enter):
        options = self.settings.get(
            "incoming_bricks" if enter else "outgoing_bricks", {}
        )
        if options.get("mode") in ("materialize", "fade"):
            return brick.pose
        if "offset_mm" in options:
            return pose(options["offset_mm"]) @ brick.pose
        projected = np.linalg.norm([v @ axis for v in self.axes]) if self.axes else 1.0
        if projected < 0.12:
            axis = unit(axis + self.axes[0])
            projected = np.linalg.norm([v @ axis for v in self.axes])
        return pose(axis * (3 * self.radius / projected)) @ brick.pose

    def sample(self, progress):
        if progress <= 0 or progress >= 1:
            return {
                k: (x.pose, 1.0)
                for k, x in (self.src if progress <= 0 else self.dst).items()
            }
        schedule = self.schedule
        reverse = schedule.reverse
        control = self.src if reverse else self.dst
        clock = (1 - progress if reverse else progress) * schedule.duration
        result = {}

        def sample_one(k):
            if k in result:
                return result[k]
            if k in schedule.rigid:
                leader = schedule.rigid[k]
                m, opacity = sample_one(leader)
                m = m @ np.linalg.inv(control[leader].pose) @ control[k].pose
            else:
                u = max(0.0, min(1.0, (clock - schedule.starts[k]) / schedule.flight))
                t = 1 - u if reverse else u
                m, opacity = self.individual(k, t)
                parent = schedule.parents.get(k)
                if (
                    parent
                    and u > 0
                    and self.trajectory.get("reference_frame", "subassembly")
                    == "subassembly"
                ):
                    p, _ = sample_one(parent)
                    delta = p @ np.linalg.inv(control[parent].pose)
                    if u < 1:
                        delta = interpolate(np.eye(4), delta, u * u * (3 - 2 * u))
                    m = delta @ m
            result[k] = (m, opacity)
            return m, opacity

        for k in schedule.starts:
            sample_one(k)
        rotation = self.settings.get("model_rotation")
        if rotation:
            turntable = turn(rotation, progress, self.center)
            return {k: (turntable @ m, v) for k, (m, v) in result.items()}
        return result

    def individual(self, k, t):
        if k not in self.paths:
            return self.src[k].pose, 1.0
        start, end, departure, approach, seed = self.paths[k]
        if t <= 0:
            return start, float(k in self.src)
        if t >= 1:
            return end, float(k in self.dst)
        opacity = 1.0
        if k not in self.src:
            opacity = visibility(self.settings.get("incoming_bricks", {}), t, True)
        elif k not in self.dst:
            opacity = visibility(self.settings.get("outgoing_bricks", {}), t, False)
        p = ease(t, self.settings.get("timing", {}), "ease-in-out")
        left = 0.2 if departure else 0
        right = 0.8 if approach else 1
        if p < left:
            m = departure(p / left)
        elif p > right:
            m = approach((1 - p) / (1 - right))
        else:
            m = flight(
                departure(1) if departure else start,
                approach(1) if approach else end,
                (p - left) / (right - left),
                self.trajectory.get("path", {}),
                Random(seed),
                departure,
                approach,
            )
        spin = self.settings.get("spin")
        if spin:
            m = turn(spin, t, m[:3, 3]) @ m
        return m, opacity
