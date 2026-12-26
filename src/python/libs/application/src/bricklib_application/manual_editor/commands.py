"""Generate BAMS fragments from choices and replay before publication."""

from __future__ import annotations

import math
from functools import lru_cache

from bricklib_application.manual_editor.pairs import pair_choices
from bricklib_application.manual_editor.runtime import Cursor
from bricklib_application.manual_editor.suggestions import choices, options
from bricklib_core.ids.assembly import AssemblyEnactmentId, SubassemblyId
from bricklib_manuals.dsl.source import identifier, unique


def number(n, precision=6):
    value = float(n)
    if not math.isfinite(value):
        raise ValueError("Enter a finite number")
    return format(value, f".{precision}g")


def vector(values, unit):
    if len(values) != 3:
        raise ValueError("Expected three coordinates")
    coordinates = []
    for value in values:
        numeric = float(value)
        coordinates.append('"0"' if numeric == 0 else f'"{number(numeric)}{unit}"')
    return ", ".join(coordinates)


def rotation(action):
    point = vector(action.get("pivot", [0, 0, 0]), " mm")
    direction = vector(action.get("axis", [0, 0, 1]), "")
    angle = number(action["angle"])
    return f'axis=axis(point({point}), direction({direction})), angle="{angle} deg"'


def connection(cursor, action, allocation, moving):
    bases = []
    ends = []
    turns = []
    for pair in [action, *action.get("extra", [])]:
        base = cursor.by_id[pair["base"]]
        port = pair["port"]
        other = pair["moving_port"]
        if pair is not action:
            moving = cursor.by_id[pair["moving"]]
        if port not in cursor.available(base):
            raise ValueError("This port is occupied")
        info = next(
            (x for x in options(cursor, base, port, moving) if x["name"] == other), None
        )
        if not info:
            raise ValueError("Choose compatible ports")
        bases.append(cursor.refs[base.id] + "@" + port)
        ends.append((allocation or cursor.refs[moving.id]) + "@" + other)
        turn = pair.get("rotation", 0)
        turns.append(
            f"discrete_rotation({int(turn)})"
            if info["rotations"]
            else f'continuous_rotation("{number(turn, 16)} deg")'
        )
    grouped = len(bases) > 1

    def arg(items):
        return "[" + ", ".join(items) + "]" if grouped else items[0]

    enact = action.get("enact")
    args = [arg(bases), arg(ends), arg(turns)]
    if enact and action.get("motion"):
        args.append("enactment=" + repr(str(action["motion"])))
    call = ("enact" if enact else "connect") + "(" + ", ".join(args) + ")"
    return call if allocation or enact or grouped else call + ".moving"


def compose(c, a):
    src = c.source
    i = c.index
    kind = a["type"]
    if kind in {"rename", "rename-local", "edit", "adjust", "remove"} and c.insert:
        raise ValueError("Select an existing step first")
    if kind == "rename":
        old = src.document.steps[i].name
        renamed = src.rename(i, a["name"])
        if old and i and src.document.steps[i - 1].name == old + "_parts":
            renamed = type(src)(renamed).rename(i - 1, a["name"] + "_parts")
        return renamed, i
    if kind in {"remove", "edit", "rename-local", "adjust"}:
        return src.change(i, a), i
    if kind in {"rotate", "repeat"}:
        if not c.rules.can_rotate_or_repeat:
            raise ValueError("Finish all enactments before rotating or repeating.")
    elif c.rules.continuation and kind not in {
        "continue",
        "continue-all",
        "tag",
        "exhausted",
    }:
        raise ValueError("Use a separate step to continue pending enactments.")
    if kind == "connect":
        mode = "enact" if a.get("enact") else "immediate"
        if c.rules.mode and mode != c.rules.mode:
            raise ValueError(
                "Immediate connections and enactments need separate steps."
            )
        if a.get("enact") and any(
            m.subassembly_id
            != c.state.brick_instance_subassemblies[c.by_id[a["base"]].id]
            for m in c.state.active_connection_enactments.values()
        ):
            raise ValueError("Enact connections on one subassembly per step.")
    step = identifier(a["step"]) if c.insert else src.document.steps[i].name
    if c.insert and step in src.names:
        raise ValueError("Choose an unused step name")
    if not c.insert and not step and not src.statements(i):
        # Name the blank starter step for later references.
        step = identifier(a.get("step") or unique(f"step_{i + 1}", src.names))
        src = type(src)(src.rename(i, step))
    used = set(src.names)
    local = (
        set()
        if c.insert
        else {str(s.children[0]) for s in src.statements(i) if s.data == "assignment"}
    )

    def name(key, default):
        n = identifier(a.get(key) or unique(default, used))
        if n in local or n == step:
            raise ValueError(f"{n} is already in use in this step")
        local.add(n)
        used.add(n)
        return n

    lines = []
    allocation = None
    if kind == "allocate":
        asset = c.assets[a["asset"]]
        line = f"{name('brick_name', 'brick')} = allocate({asset['syntax']})"
    elif kind in ("new", "connect"):
        if a.get("asset"):
            asset = c.assets[a["asset"]]
            allocation = name("brick_name", "brick")
            lines.append(f"{allocation} = allocate({asset['syntax']})")
            moving = c.instance(asset["id"])
        else:
            moving = c.by_id[a["moving"]]
        if kind == "new":
            origin = allocation or c.refs[moving.id]
            transform = f", rotate({rotation(a)})" if a.get("angle") else ""
            line = f"{name('name', 'assembly')} = new_subassembly({origin}{transform})"
        else:
            expr = connection(c, a, allocation, moving)
            if (allocation and not a.get("enact")) or (
                a.get("enact") and not a.get("name")
            ):
                line = expr
            else:
                binding = name("name", "motion" if a.get("enact") else "attachment")
                line = f"{binding} = {expr}"
    elif kind in ("rotate", "repeat"):
        group = SubassemblyId(a["group"])
        target = c.refs[group]
        if kind == "rotate":
            line = f"rotate({target}, {rotation(a)})"
        else:
            count = int(a["count"])
            if not 1 <= count <= 1000:
                raise ValueError("Choose 1 to 1000 copies")
            entries = []
            for bid in sorted(
                c.state.subassemblies[group].brick_instance_ids, key=lambda b: b.value
            ):
                if bid in c.refs and not c.refs[bid].startswith(target + "."):
                    key = unique("part", used)
                    used.add(key)
                    entries.append(f"{key} = {c.refs[bid]}")
            bindings = target + " { " + "; ".join(entries) + " }; " if entries else ""
            line = f"{bindings}{name('name', 'copies')} = repeat({target}, {count})"
    elif kind == "continue-all":
        if not c.rules.due or c.rules.due != set(c.state.active_connection_enactments):
            raise ValueError("Continue each enactment once in the following step.")
        line = "continue_all_enactments()"
    elif kind == "continue":
        handle = AssemblyEnactmentId(a["motion"])
        if handle not in c.rules.due or handle not in c.refs:
            raise ValueError("Continue a named enactment in the following step.")
        n = int(a.get("count", 1))
        line = f"continue_enactment({c.refs[handle]}, {n})"
    elif kind == "tag":
        line = f"tag({identifier(a['name'])!r})"
    elif kind == "exhausted":
        line = "assert_exhausted()"
    else:
        raise ValueError("Unknown manual action")
    lines.append(line)
    edit = src.insert(i, step, lines) if c.insert else src.append(i, lines)
    return src.apply([edit]), i


@lru_cache(maxsize=6)
def cached_cursor(app, revision, content, index, insert, set_id, style):
    payload = dict(updated_content=content, insert=insert, manual_style_id=style)
    if index is not None:
        payload["index"] = index
    cursor = Cursor(app, payload, set_id)
    cursor.registry = app.registry
    return cursor


def evaluate(app, payload, set_id):
    return cached_cursor(
        app,
        id(app.registry),
        payload["updated_content"],
        payload.get("index"),
        payload.get("insert", False),
        set_id,
        payload.get("manual_style_id"),
    )


def edit(app, payload, set_id):
    if payload.get("usage") is True:
        final = evaluate(app, dict(payload, index=None, insert=False), set_id)
        return dict(
            usage=[
                dict(
                    id=asset["id"],
                    syntax=asset["syntax"],
                    count=asset["count"],
                    uses=final.used[asset["id"]],
                )
                for asset in final.catalog
            ]
        )
    enforce_counts = payload.get("ignore_set_quantities") is not True
    c = evaluate(app, payload, set_id)
    if payload.get("choices"):
        return choices(c, payload, enforce_counts=enforce_counts)
    if not payload.get("action"):
        return c.context()
    source, index = compose(c, payload["action"])
    draft = dict(payload, updated_content=source, index=index, insert=False)
    result = evaluate(app, draft, set_id)
    if payload.get("pair_choices"):
        return pair_choices(c, result, payload["action"])
    final = (
        evaluate(app, dict(draft, index=len(result.source.steps), insert=True), set_id)
        if index + 1 < len(result.source.steps)
        else result
    )
    if final.issues:
        # Preserve pre-existing exceptions in handwritten steps.
        original = evaluate(
            app, dict(payload, index=len(c.source.steps), insert=True), set_id
        )
        for position, error in final.issues.items():
            previous = position - int(c.insert and position >= index)
            if (c.insert and position == index) or original.issues.get(
                previous
            ) != error:
                raise ValueError(f"Step {position + 1}: {error}")
    if set_id and enforce_counts:
        for asset in final.catalog:
            if final.used[asset["id"]] > asset["count"]:
                before = evaluate(
                    app, dict(payload, index=len(c.source.steps), insert=True), set_id
                )
                if final.used[asset["id"]] > before.used[asset["id"]]:
                    raise ValueError(f"No more {asset['syntax']} available in this set")
    return dict(result.context(), updated_content=source)
