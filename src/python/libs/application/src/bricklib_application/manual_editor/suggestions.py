"""Rank reachable attachments using only authored history before the cursor."""

from collections import Counter

from bricklib_application.manual_editor.runtime import match, ports
from bricklib_assembly.errors import IncompatibleConnectionError
from bricklib_core.ids.assembly import BrickInstanceId
from bricklib_workspace.converters.asset_library_to_assembly import (
    ProjectBrickInstantiator,
)


def options(cursor, base, port, moving):
    result = []
    for name in cursor.available(moving):
        if not base:
            result.append(dict(name=name))
            continue
        try:
            pair = match(base, port, moving, name)
        except IncompatibleConnectionError:
            continue
        entries = []
        for brick, key in [(moving, name), (base, port)]:
            definition = brick.spec.connection_ports[
                ports(brick)[key].connection_port_id
            ]
            for motion in definition.enactments:
                entries.append(motion.name.value if motion.name else "")
        result.append(
            dict(
                name=name,
                primitive=pair.primitive.id.value,
                role=pair.moving_role.value,
                rotations=getattr(
                    pair.primitive.rotation_symmetry, "rotation_count", None
                ),
                motions=list(dict.fromkeys(entries)),
            )
        )
    return result


def substitution(old, current, attachment):
    """Infer an unambiguous per-part palette mapping between equal geometries."""
    changes = {}
    for part, material in old.items():
        new = current.get(part, current.get("*"))
        changes.setdefault(material, set()).add(new)
    return {
        k: next(iter(changes[m])) if m in changes and len(changes[m]) == 1 else m
        for k, m in attachment.items()
    }


def rank(cursor, base, items):
    assets = cursor.assets
    group = cursor.state.brick_instance_subassemblies[base.id]
    current = assets[cursor.asset(base.id)]
    local = Counter(
        cursor.asset(k) for k in cursor.state.subassemblies[group].brick_instance_ids
    )
    history = []
    last_ports = {}
    for bid, mid, primitive, role, port in reversed(cursor.history):
        attached = assets[cursor.asset(mid)]
        last_ports.setdefault(attached["geometry"], port)
        history.append((bid, assets[cursor.asset(bid)], attached, (primitive, role)))

    for item in items:
        port = last_ports.get(item["geometry"])
        if any(p["name"] == port for p in item["ports"]):
            item["suggested_port"] = port

    def score(item):
        matches = {(p["primitive"], p["role"]) for p in item["ports"]}
        key = item["id"]
        materials = set(item["parts"].values())
        bonus = (
            4 * len(materials & set(current["parts"].values()))
            + min(5, local[key])
            + min(3, cursor.used[key])
        )
        votes = 0
        best = (0, "Available")
        for age, (bid, old, attached, pair) in enumerate(history):
            recent = 10 / (1 + age / 12)
            if pair not in matches:
                if (
                    old["id"] == key
                    and attached["geometry"] == current["geometry"]
                    and any(p == pair[0] and r != pair[1] for p, r in matches)
                ):
                    best = max(best, (20 + recent, "Previously connected in reverse"))
                continue
            if old["id"] == current["id"] and attached["id"] == key:
                item["reason"] = "Last used on this brick and primitive"
                return (0, age)
            if attached["geometry"] != item["geometry"]:
                continue
            same = old["geometry"] == current["geometry"]
            fixed = attached["id"] == key
            adapted = (
                same
                and substitution(old["parts"], current["parts"], attached["parts"])
                == item["parts"]
            )
            votes += (fixed + adapted) * recent / 2
            reason = (
                "Matching material variant"
                if adapted
                else "Used on this geometry"
                if same
                else "Used on this primitive"
            )
            best = max(
                best,
                (
                    recent
                    + 40 * same
                    + 15 * fixed
                    + 21 * adapted
                    + 10 * (bid == base.id),
                    reason,
                ),
            )
        item["reason"] = best[1]
        return (1, -(best[0] + bonus + min(votes, 30)))

    items.sort(key=score)


def choices(cursor, payload, *, enforce_counts=True):
    base = cursor.by_id[payload["base"]] if payload.get("base") else None
    port = payload.get("port")
    if base and port not in cursor.available(base):
        raise ValueError("Select an available base port")
    items = []
    instances = []
    for brick in cursor.by_id.values():
        group = cursor.state.brick_instance_subassemblies.get(brick.id)
        if group and (
            not base
            or group == cursor.state.brick_instance_subassemblies[base.id]
            or cursor.state.subassemblies[group].brick_instance_ids & cursor.locked
        ):
            continue
        candidates = options(cursor, base, port, brick)
        if (candidates or not base) and brick.id in cursor.refs:
            instances.append(
                dict(
                    id=brick.id.value,
                    group=group.value if group else None,
                    ports=candidates,
                )
            )
    factory = ProjectBrickInstantiator(cursor.app.registry)
    recency = {cursor.asset(bid): i for i, bid in enumerate(cursor.order)}
    for i, asset in enumerate(cursor.catalog):
        remaining = asset["count"]
        if remaining is not None:
            remaining -= cursor.used[asset["id"]]
            if enforce_counts and remaining <= 0:
                continue
        brick = factory.instantiate(asset["id"], BrickInstanceId(f"candidate-{i}"))
        candidates = options(cursor, base, port, brick)
        if candidates or not base:
            items.append(
                dict(
                    **asset,
                    remaining=remaining,
                    ports=candidates,
                    uses=cursor.used[asset["id"]],
                    order=i,
                    recent=recency.get(asset["id"], -1),
                )
            )
    if base:
        rank(cursor, base, items)
    else:
        items.sort(key=lambda item: -item["uses"])
    return dict(items=items, instances=instances)
