"""Resolve shared brick identities, poses and visible reserves before scheduling."""

from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from itertools import product
from random import Random

import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial.transform import Rotation

from bricklib_core.geometry.preprocessing.transformation import transformation_matrix
from bricklib_core.orchestration.cancellation import raise_if_cancelled


def pose(position=(0, 0, 0), angles=(0, 0, 0)):
    result = np.eye(4)
    result[:3, :3] = Rotation.from_euler("xyz", angles, degrees=True).as_matrix()
    result[:3, 3] = position
    return result


def matrix(transform):
    return np.array(transformation_matrix(transform), dtype=float)


@dataclass(frozen=True)
class Brick:
    """A primary or reserve placement. Parent keys refer to local group anchors."""

    key: str
    kind: str
    pose: np.ndarray
    parent: str | None = None
    order: int = 0
    copied: bool = False
    enactment: tuple = ()
    reserve: bool = False
    direction: tuple | None = None


def point_bounds(kinds):
    """For metadata validation only, with no mesh dependency."""
    return {k: np.zeros((2, 3)) for k in kinds}


def composition(items):
    return [
        Brick(
            x["id"],
            x["materialized_brick_id"],
            pose(x["position_mm"], x["rotation_degrees"]),
        )
        for x in items
    ]


def corners(bounds, transform):
    points = np.array(list(product(*zip(*bounds, strict=False))))
    return points @ transform[:3, :3].T + transform[:3, 3]


def extents(items, boxes):
    points = np.concatenate([corners(boxes[x.kind], x.pose) for x in items])
    return np.array([points.min(axis=0), points.max(axis=0)])


def place(items, settings, boxes, relative=None, axes=None):
    if not items or not settings:
        return items
    rot = pose(angles=settings.get("rotation_degrees", [0] * 3))
    result = [
        replace(
            x,
            pose=rot @ x.pose,
            direction=tuple(map(float, rot[:3, :3] @ x.direction))
            if x.direction
            else None,
        )
        for x in items
    ]
    box = extents(result, boxes)
    shift = np.array(settings.get("offset_mm", [0] * 3), dtype=float)
    if settings.get("mode") == "adjacent":
        if not relative:
            raise ValueError("Adjacent placement requires a nonempty reference")
        right, up = axes if axes is not None else np.eye(3)[[0, 2]]
        directions = dict(right=right, left=-right, above=up, below=-up)
        for k, axis in zip("xyz", np.eye(3), strict=False):
            directions[k] = axis
            directions["-" + k] = -axis
        axis = directions[settings.get("direction", "left")].copy()
        other = extents(relative, boxes)
        delta = other.mean(axis=0) - box.mean(axis=0)
        if settings.get("alignment") == "floor":
            axis[2] = 0
            if np.linalg.norm(axis) < 1e-8:
                raise ValueError("Choose a horizontal direction for floor alignment")
            axis /= np.linalg.norm(axis)
            delta[2] = other[0, 2] - box[0, 2]
        gap = settings.get("gap_mm", 10)
        shift += delta + axis * (
            gap + abs(axis) @ (other[1] - other[0] + box[1] - box[0]) / 2
        )
    elif settings.get("alignment") == "center":
        shift -= box.mean(axis=0)
    elif settings.get("alignment") == "floor":
        shift[2] -= box[0, 2]
    return [replace(x, pose=pose(shift) @ x.pose) for x in result]


def scatter(ids, boxes, seed):
    """Jitter a single layer of disjoint cells, keeping every base on the floor."""
    if not ids:
        return {}
    rng = Random(seed)
    ids = sorted(ids)
    rng.shuffle(ids)
    size = max(np.linalg.norm(boxes[k][1] - boxes[k][0]) for k, _ in ids) * 1.25
    n = int(np.ceil(np.sqrt(len(ids))))
    result = {}
    for i, identity in enumerate(ids):
        kind, j = identity
        m = pose(angles=[0, 0, rng.uniform(0, 360)])
        cloud = corners(boxes[kind], m)
        center = cloud.mean(axis=0)
        center[2] = cloud[:, 2].min()
        m[:3, 3] = (
            np.array(
                [
                    size * (coord - (n - 1) / 2 + rng.uniform(-0.08, 0.08))
                    for coord in (i % n, i // n)
                ]
                + [0]
            )
            - center
        )
        result[identity] = Brick(f"reserve-{kind}-{j}", kind, m, reserve=True)
    return result


def counts(items):
    return Counter(x.kind for x in items)


def assign(items, stock, previous, randomize, seed):
    """Minimize travel per kind, preferring visible instances."""
    matched = {}
    by_kind = defaultdict(list)
    for x in items:
        by_kind[x.kind].append(x)
    for kind, targets in sorted(by_kind.items()):
        raise_if_cancelled()
        ids = [(kind, i) for i in range(stock[kind])]
        if randomize:
            Random(f"{seed}/{kind}").shuffle(ids)
        ids.sort(key=lambda x: x not in previous)
        visible = [i for i in ids if i in previous]
        if not visible or randomize:
            matched.update(zip(ids, targets, strict=False))
            continue
        a = np.array([previous[i].pose for i in visible])
        b = np.array([x.pose for x in targets])
        from scipy.spatial.distance import cdist

        distance = cdist(a[:, :3, 3], b[:, :3, 3])
        distance += 1e-8 * cdist(
            a[:, :3, :3].reshape(len(a), 9), b[:, :3, :3].reshape(len(b), 9)
        )
        rows, cols = linear_sum_assignment(distance)
        for r, c in zip(rows, cols, strict=False):
            matched[visible[r]] = targets[c]
        remaining = sorted(set(range(len(targets))) - set(cols))
        matched.update(
            zip(ids[len(visible) :], (targets[j] for j in remaining), strict=False)
        )
    return matched


@dataclass(frozen=True)
class Scene:
    """Resolved endpoints and motion settings shared by adjacent transitions."""

    states: tuple
    stock: Counter
    boxes: dict
    settings: tuple
    axes: tuple | None = None

    def warnings(self, clip):
        messages = []
        options = clip.camera.get("framing", {})
        framing = options.get(
            "mode", "static" if "bounds" in options else "static-scene"
        )
        fixed = framing in ("static-model", "static-scene") or (
            framing == "static" and options.get("bounds", "motion") != "motion"
        )
        if framing == "static-model":
            messages.append(
                "Other arrangements and leftovers may fall outside the model frame."
            )
        for i, config in enumerate(self.settings):
            path = config.get("trajectory", {})
            label = f"Transition {i + 1}"
            if fixed and path.get("path", {}).get("type") in (
                "curved",
                "spiral",
            ):
                messages.append(f"{label} may carry bricks outside the fixed frame.")
            if config.get("scheduling") == "sequential" and any(
                endpoint["type"] == "manual" for endpoint in clip.endpoints[i : i + 2]
            ):
                messages.append(
                    f"{label} may leave pieces floating with sequential timing."
                )
            for j, side in enumerate(("departure", "approach")):
                if path.get(side, {}).get("mode", "direction") != "direction":
                    continue
                missing = [
                    b.key
                    for b in self.states[i + j].values()
                    if b.parent is not None and not b.enactment and not b.direction
                ]
                if missing:
                    messages.append(
                        f"{label} uses fallback {side} directions for "
                        f"{len(missing)} connections including {missing[0]}."
                    )
        return messages

    def report(self):
        rows = []
        for i, state in enumerate(self.states):
            previous = self.states[i - 1] if i else {}
            for kind, n in sorted(self.stock.items()):
                visible = {k for k in state if k[0] == kind}
                before = {k for k in previous if k[0] == kind}
                primary = sum(not state[k].reserve for k in visible)
                rows.append(
                    dict(
                        arrangement=i,
                        brick=kind,
                        available=n,
                        primary=primary,
                        leftover=n - primary,
                        hidden=n - len(visible),
                        incoming=len(visible - before),
                        outgoing=len(before - visible),
                    )
                )
        return rows


def reconcile(
    clip, primary, settings, boxes, compositions, inventory=None, axes=None, settle=None
):
    """Freeze shared states before sampling transitions."""
    endpoints = clip.endpoints
    primary = list(primary)
    for i in reversed(range(len(primary))):
        if endpoints[i].get("omit_unused"):
            needed = counts(primary[i + 1])
            filtered = []
            for x in primary[i]:
                if needed[x.kind] > 0:
                    filtered.append(x)
                    needed[x.kind] -= 1
            primary[i] = filtered
        if not primary[i] and endpoints[i]["type"] != "empty":
            raise ValueError(f"Arrangement {i} has no placed bricks")
    stock = Counter()
    for items in primary:
        stock |= counts(items)
    if inventory is not None:
        stock = inventory
    ids = {(k, j) for k, n in stock.items() for j in range(n)}
    placed = {}

    def resolve(i, stack=()):
        if i in stack or i >= len(primary):
            raise ValueError("Circular or invalid placement reference")
        if i not in placed:
            p = endpoints[i].get("placement", {})
            ref = (
                resolve(p.get("relative_to", i - 1 if i else 1), (*stack, i))
                if p.get("mode") == "adjacent"
                else None
            )
            placed[i] = place(primary[i], p, boxes, ref, axes)
        return placed[i]

    states = []
    conserved = clip.inventory.get("mode") == "conserved"
    shared = {}
    for i, ep in enumerate(endpoints):
        if ep["type"] == "empty":
            states.append({})
            continue
        for kind, n in counts(primary[i]).items():
            if stock[kind] < n:
                raise ValueError(
                    f"Arrangement {i}, {kind}: requires {n}, available {stock[kind]}"
                )
        prev = states[-1] if states else {}
        t = settings[i - 1] if i else {}
        layout = (
            ep.get("leftovers")
            or clip.leftovers
            or {"type": "scatter" if conserved else "hidden"}
        )
        mode = layout["type"]
        items = resolve(i)
        if mode == "composition":
            reserve = composition(compositions[layout["composition"]])
            if counts(reserve) != stock - counts(items):
                raise ValueError(
                    f"Arrangement {i}: leftover Composition has incorrect quantities"
                )
            extra = place(reserve, layout.get("placement"), boxes, items, axes)
            items = items + [replace(x, reserve=True) for x in extra]
        state = assign(
            items, stock, prev, t.get("matching") == "random", t.get("seed", clip.seed)
        )
        rest = ids - state.keys()
        if mode == "keep":
            for k in sorted(rest & prev.keys()):
                state[k] = replace(
                    prev[k], reserve=True, parent=None, enactment=(), direction=None
                )
            rest = ids - state.keys()
            if rest and "fallback" not in layout:
                raise ValueError(
                    f"Arrangement {i}: keep needs a fallback for hidden stock"
                )
            mode = layout.get("fallback", "hidden")
        if mode == "scatter" and rest:
            seed = layout.get("seed", clip.seed)
            if layout.get("gravity"):
                if layout.get("shared", False):
                    raise ValueError("Gravity requires independent leftover piles")
                pile = (
                    settle(sorted(rest), seed + i)
                    if settle
                    else scatter(rest, boxes, seed + i)
                )
            elif layout.get("shared", True):
                if seed not in shared:
                    shared[seed] = scatter(ids, boxes, seed)
                pile = shared[seed]
            else:
                pile = scatter(rest, boxes, seed + i)
            placement = layout.get("placement")
            reference = resolve(i)
            if not placement:
                # Keep reserves clear of all occurrences.
                reference = [x for j in range(len(endpoints)) for x in resolve(j)]
                placement = dict(mode="adjacent", direction="left", alignment="floor")
            positions = place(list(pile.values()), placement, boxes, reference, axes)
            state.update(
                (k, x) for k, x in zip(pile, positions, strict=False) if k in rest
            )
        if conserved and state.keys() != ids:
            raise ValueError(
                f"Arrangement {i}: conserved inventory requires visible leftovers"
            )
        states.append(state)
    return Scene(tuple(states), stock, boxes, tuple(settings), axes)
