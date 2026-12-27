"""Resolve saved arrangements and retain the structure lost when groups merge."""

from collections import Counter

from bricklib_assembly.errors import (
    InvalidConnectionEnactmentMotionError,
    MissingConnectionEnactmentError,
)
from bricklib_assembly.geometry_processor import reference_port_direction
from bricklib_assembly.placement import ConnectedPlacement
from bricklib_core.ids.project import ManualId
from bricklib_core.models.asset_reference import materialized_brick_reference_name
from bricklib_video.arrangements import (
    Brick,
    composition,
    extents,
    matrix,
    place,
    point_bounds,
    reconcile,
)
from bricklib_video.serialization.schemas.arrangement import TransitionStyleSchema
from bricklib_workspace.converters.asset_library_to_assembly import (
    ProjectBrickInstantiator,
)
from bricklib_workspace.manual.plan.runner import ManualPlanAssembler
from bricklib_workspace.manual.processor import ManualPlanProcessor
from bricklib_workspace.project.asset_resolver import ProjectAssetResolver


class History(ManualPlanProcessor):
    """Record each attachment in the coordinate system of its moving anchor."""

    def __init__(self, registry):
        super().__init__(ProjectBrickInstantiator(registry))
        self.parents = {}
        self.copies = set()
        self.pending = {}
        self.axes = {}
        self.serial = 0

    def anchor(self, key):
        while key in self.parents:
            key = self.parents[key][0]
        return key

    def _attach(self, request, apply):
        item = request.items[0]
        base = self.anchor(item.base.brick.brick_instance_id)
        moving = self.anchor(item.moving.brick.brick_instance_id)
        ref = self._connection_reference
        geo = self.geometry_processor
        name = getattr(request, "enactment_name", None)
        path = ()
        try:
            if len(request.items) > 1:
                motion = geo.resolve_multi_connection_enactment_motion(
                    tuple(
                        (ref(i.moving), ref(i.base), i.rotation) for i in request.items
                    ),
                    name,
                )
            elif self.brick_buffer.contains(item.moving.brick):
                motion = geo.resolve_brick_connection_enactment_motion(
                    moving,
                    ConnectedPlacement(
                        moving_connection_name=item.moving.connection_name,
                        reference=ref(item.base),
                        rotation=item.rotation,
                    ),
                    name,
                )
            else:
                motion = geo.resolve_subassembly_connection_enactment_motion(
                    ref(item.moving), ref(item.base), item.rotation, name
                )
            anchor = next(
                x for x in motion.final_transforms if x.brick_instance_id == moving
            )
            path = (anchor.final_transform, motion.scene_steps)
        except MissingConnectionEnactmentError, InvalidConnectionEnactmentMotionError:
            pass
        result = apply(request)
        self.serial += 1
        self.parents[moving] = (base, self.serial, path)
        ref_id = item.base.brick.brick_instance_id
        self.axes[moving] = (
            ref_id,
            reference_port_direction(
                self.state.brick_instances[item.moving.brick.brick_instance_id],
                item.moving.connection_name,
                self.state.brick_instances[ref_id],
                item.base.connection_name,
            ),
        )
        if hasattr(request, "enactment"):
            self.pending[request.enactment.enactment_id] = moving
        return result

    def connect_bricks(self, request):
        return self._attach(request, super().connect_bricks)

    def connect_bricks_many(self, request):
        return self._attach(request, super().connect_bricks_many)

    def enact_connection(self, request):
        return self._attach(request, super().enact_connection)

    def enact_connections_many(self, request):
        return self._attach(request, super().enact_connections_many)

    def continue_all_enactments(self, request):
        before = set(self.state.active_connection_enactments)
        super().continue_all_enactments(request)
        done = before - set(self.state.active_connection_enactments)
        if len(done) > 1:
            self.serial += 1
            for key in done:
                moving = self.pending[key]
                parent, _, path = self.parents[moving]
                self.parents[moving] = (parent, self.serial, path)

    def _copy_subassembly(self, source_subassembly, copy):
        result = super()._copy_subassembly(source_subassembly, copy)
        keys = {
            a.brick_instance_id: b.brick_instance_id
            for a, b in copy.brick_handles.items()
        }
        for old, new in keys.items():
            if old in self.parents:
                parent, order, path = self.parents[old]
                self.parents[new] = (keys[parent], order, path)
                ref_id, axis = self.axes[old]
                self.axes[new] = (keys[ref_id], axis)
            if old in self.copies or old not in self.parents:
                self.copies.add(new)
        return result

    def read(self, plan, group):
        assembler = ManualPlanAssembler(self)
        for _ in assembler.iter_prepared(plan):
            pass
        assembler.require_complete(plan)
        groups = {
            key.value: key
            for key, g in self.state.subassemblies.items()
            if g.brick_instance_ids
        }
        if group is None and len(groups) == 1:
            group = next(iter(groups))
        if not groups or group != "all" and group not in groups:
            raise ValueError(f"Choose a final group from {list(groups)} or all")
        results = []
        for name, key in groups.items():
            if group not in (name, "all"):
                continue
            items = []
            for obj in self.snapshot_subassembly_objects(key):
                k = obj.brick_instance_id
                parent, order, path = self.parents.get(k, (None, 0, ()))
                direction = None
                if k in self.axes:
                    ref_id, axis = self.axes[k]
                    base_pose = matrix(self.state.brick_instance_transforms[ref_id])
                    direction = tuple(map(float, base_pose[:3, :3] @ axis))
                items.append(
                    Brick(
                        k.value,
                        materialized_brick_reference_name(obj.materialized_brick_id),
                        matrix(obj.transform),
                        parent.value if parent else None,
                        order,
                        k in self.copies,
                        path,
                        direction=direction,
                    )
                )
            results.append(items)
        return results


def merge(default, custom):
    result = dict(default)
    for k, v in custom.items():
        result[k] = merge(default.get(k, {}), v) if isinstance(v, dict) else v
    return result


def resolve_scene(resolver, clip, geometry=None):
    project = resolver.registry
    assets = ProjectAssetResolver(project)

    def qualified(key):
        return assets.resolve_materialized_brick(key).qualified_name

    required = {
        e["composition"]
        for e in (
            *clip.endpoints,
            clip.inventory,
            clip.leftovers or {},
            *(ep.get("leftovers", {}) for ep in clip.endpoints),
        )
        if "composition" in e
    }
    compositions = {
        x.id.value: [
            dict(row, materialized_brick_id=qualified(row["materialized_brick_id"]))
            for row in x.config["instances"]
        ]
        for x in project.all_compositions
        if x.id.value in required
    }
    if missing := required - compositions.keys():
        raise ValueError(f"Unknown compositions: {sorted(missing)}")
    styles = {x.id.value: x.style for x in project.transition_styles}
    settings = []
    for i, t in enumerate(clip.transitions):
        style = {}
        if "style" in t:
            if t["style"] not in styles:
                raise ValueError(f"Unknown transition style {t['style']}")
            style = TransitionStyleSchema().dump(styles[t["style"]])
        config = merge(style, t)
        config.setdefault("seed", clip.seed + i)
        settings.append(config)
    groups = []
    manuals = {}
    for ep in clip.endpoints:
        if ep["type"] == "manual":
            manual = resolver._get_manual_definition(ManualId(ep["manual"]))
            key = manual.id, ep.get("group")
            if key not in manuals:
                plan = resolver._compile_manual_plan(manual, None)
                manuals[key] = History(project).read(plan, key[1])
            groups.append(manuals[key])
        elif ep["type"] == "composition":
            groups.append([composition(compositions[ep["composition"]])])
        else:
            groups.append([])
    inv = clip.inventory
    inventory = None
    if inv.get("type") == "set":
        selected = next((x for x in project.sets if x.id.value == inv["set"]), None)
        if selected is None:
            raise ValueError(f"Unknown inventory set {inv['set']}")
        inventory = Counter()
        for b in selected.bricks:
            inventory[qualified(b.materialized_brick_id)] += b.count + (
                b.extra_count if inv.get("include_extras") else 0
            )
    elif inv.get("type") == "composition":
        inventory = Counter(
            x["materialized_brick_id"] for x in compositions[inv["composition"]]
        )
    kinds = {x.kind for g in groups for items in g for x in items} | set(
        inventory or {}
    )
    if geometry:
        boxes, axes, settle = geometry(project, clip, kinds)
    else:
        # Metadata-only resolution can run without mesh files.
        boxes = point_bounds(kinds)
        axes = settle = None
    primary = []
    for group in groups:
        items = []
        for part in group:
            if items:
                offset = extents(items, boxes)[1, 0] + 10 - extents(part, boxes)[0, 0]
                part = place(part, {"offset_mm": [offset, 0, 0]}, boxes)
            items.extend(part)
        primary.append(items)
    return reconcile(
        clip, primary, settings, boxes, compositions, inventory, axes, settle
    )


def resolve_sequence(resolver, clip, index):
    from bricklib_video.arrangement_timing import plan_sequence

    if resolver.prepared_directory:
        path = resolver.prepared_directory / f"arrangement-{index}.json"
        if path.is_file():
            from bricklib_video.arrangement_archive import load

            return load(path, clip)
    return plan_sequence(
        clip, resolve_scene(resolver, clip, resolver.arrangement_geometry)
    )
