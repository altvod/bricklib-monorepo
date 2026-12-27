"""Schedule independent local construction chains and sample shared boundaries."""

from collections import defaultdict
from dataclasses import dataclass
from math import ceil
from random import Random

import numpy as np


@dataclass(frozen=True)
class Schedule:
    """Absolute seconds within one transition. Source schedules run backwards."""

    starts: dict
    parents: dict
    rigid: dict
    duration: float
    flight: float
    reverse: bool


def construction(state, delay, lead, assembled):
    """Derive each child's local arrival deadline from its own attachment."""
    primary = {x.key: k for k, x in state.items() if not x.reserve}
    children = defaultdict(lambda: defaultdict(list))
    parents = {}
    for k in primary.values():
        x = state[k]
        parent = primary.get(x.parent)
        children[parent][x.order].append(k)
        if parent is not None:
            parents[k] = parent
    arrivals = {}
    rigid = {}

    def visit(k, t, leader=None):
        slots = children[k]
        if leader is not None:
            rigid[k] = leader
        elif assembled and state[k].copied:
            leader = k
        arrivals[k] = t if k in parents or leader else -len(slots) * delay
        last = t - lead if k in parents else 0
        for j, order in enumerate(sorted(slots, reverse=True)):
            for child in slots[order]:
                visit(child, arrivals[k] if leader else last - j * delay, leader)

    for roots in children[None].values():
        for k in roots:
            visit(k, 0)
    return arrivals, parents, rigid


def schedule(clip, scene, index):
    config = scene.settings[index]
    timing = config.get("timing", {})
    d = timing.get("duration_seconds", 1.2)
    s = timing.get("delay_seconds", 0.08)
    lead = timing.get("subassembly_lead_seconds", s)
    src, dst = scene.states[index : index + 2]
    a, b = clip.endpoints[index : index + 2]
    authority = config.get("scheduling", "automatic")
    if authority == "automatic":
        authority = (
            "destination"
            if b["type"] == "manual"
            else "source"
            if a["type"] == "manual"
            else "simultaneous"
        )
    reverse = authority == "source"
    parents = {}
    rigid = {}
    ids = sorted(src.keys() | dst.keys())
    if authority in ("source", "destination"):
        if not s and lead:
            raise ValueError("Simultaneous attachment requires zero lead")
        arrivals, parents, rigid = construction(
            src if reverse else dst,
            s,
            lead,
            config.get("repetition", {}).get("mode") == "assembled",
        )
        other = dst if reverse else src
        for k, leader in rigid.items():
            group = src if reverse else dst
            if (k in other) != (leader in other) or (
                k in other
                and not np.allclose(
                    np.linalg.inv(group[leader].pose) @ group[k].pose,
                    np.linalg.inv(other[leader].pose) @ other[k].pose,
                )
            ):
                raise ValueError("Loose copies require independent construction")
    else:
        if authority == "simultaneous":
            s = 0
        order = timing.get("order", "random")
        first, second = (
            (src, dst) if timing.get("coordinates") == "source" else (dst, src)
        )

        def rank(k):
            p = (first.get(k) or second[k]).pose[:3, 3]
            if order in ("distance", "inside-out", "outside-in"):
                distance = np.linalg.norm(p - timing.get("point_mm", [0] * 3))
                return -distance if order == "outside-in" else distance
            return p @ timing.get(
                "vector", [0, 0, 1] if order == "bottom-to-top" else [1, 0, 0]
            )

        if order == "random":
            Random(config["seed"]).shuffle(ids)
        else:
            ids.sort(key=rank)
        arrivals = {k: i * s for i, k in enumerate(ids)}
    earliest = min(arrivals.values(), default=0)
    span = max(arrivals.values(), default=0) - earliest
    starts = {k: t - earliest for k, t in arrivals.items()}
    for k in ids:
        incoming = k not in src
        outgoing = k not in dst
        options = config.get("incoming_bricks" if incoming else "outgoing_bricks", {})
        if (incoming or outgoing) and options.get("mode") == "error":
            raise ValueError(
                f"Transition {index}: "
                f"unmatched {'incoming' if incoming else 'outgoing'} brick {k[0]}"
            )
        if k not in starts:
            mode = options.get("timing", "distributed")
            ratio = {"start": 0, "end": 1}.get(
                mode, Random(f"{config['seed']}/{k}").random()
            )
            starts[k] = span * (1 - ratio if reverse else ratio)
    return Schedule(starts, parents, rigid, span + d, d, reverse)


@dataclass(frozen=True)
class Sequence:
    """Freeze endpoints once, even when a clip is sampled in separate workers."""

    scene: object
    schedules: tuple
    holds: tuple
    reverse: bool

    def intervals(self, rate):
        start = ceil(self.holds[0] * rate - 1e-9)
        for motion, hold in zip(self.schedules, self.holds[1:], strict=False):
            end = start + max(1, ceil(motion.duration * rate - 1e-9))
            yield start, end
            start = end + ceil(hold * rate - 1e-9)

    def frames(self, rate):
        return (
            1 + list(self.intervals(rate))[-1][1] + ceil(self.holds[-1] * rate - 1e-9)
        )

    def locate(self, frame, rate):
        if self.reverse:
            frame = self.frames(rate) - 1 - frame
        for i, (start, end) in enumerate(self.intervals(rate)):
            if frame <= end:
                return i, max(0, (frame - start) / (end - start))
        return len(self.schedules) - 1, 1.0


def plan_sequence(clip, scene):
    return Sequence(
        scene,
        tuple(schedule(clip, scene, i) for i in range(len(clip.transitions))),
        tuple(x.get("hold_seconds", 0) for x in clip.endpoints),
        clip.playback == "reverse",
    )
