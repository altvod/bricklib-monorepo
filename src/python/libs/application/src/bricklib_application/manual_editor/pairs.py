"""Find secondary port pairs without changing the proposed placement."""

from collections import Counter

from bricklib_application.manual_editor.runtime import match, ports
from bricklib_assembly.connection_rotation import (
    ContinuousConnectionRotation,
    DiscreteConnectionRotation,
)
from bricklib_assembly.state import BrickConnectionReference


def pair_choices(cursor, preview, action):
    if action["type"] != "connect" or action.get("asset"):
        raise ValueError("Select two subassemblies")
    groups = cursor.state.brick_instance_subassemblies
    base = groups.get(cursor.by_id[action["base"]].id)
    moving = groups.get(cursor.by_id[action["moving"]].id)
    if not base or not moving or base == moving:
        raise ValueError("Select two different subassemblies")
    used = set()
    for pair in [action, *action.get("extra", [])]:
        used.add((pair["base"], pair["port"]))
        used.add((pair["moving"], pair["moving_port"]))

    def eligible(group):
        for brick in cursor.by_id.values():
            if groups.get(brick.id) != group or brick.id not in cursor.refs:
                continue
            connections = ports(brick)
            for name in cursor.available(brick):
                if (brick.id.value, name) not in used:
                    yield BrickConnectionReference(brick.id, connections[name].name)

    # In a staged approach the displayed pose differs from the eventual join.
    transforms = dict(preview.state.brick_instance_transforms)
    for motion in preview.state.active_connection_enactments.values():
        for item in motion.final_transforms:
            if groups.get(item.brick_instance_id) == moving:
                transforms[item.brick_instance_id] = item.final_transform

    matches = cursor.processor.geometry_processor.matching_connections(
        list(eligible(base)), list(eligible(moving)), transforms
    )
    counts = Counter(end for m in matches for end in (m.first, m.second))
    pairs = []
    for connection in matches:
        end, ref = connection.first, connection.second
        left = cursor.state.brick_instances[ref.brick_instance_id]
        right = cursor.state.brick_instances[end.brick_instance_id]
        port, other = ref.connection_name.name, end.connection_name.name
        primitive = match(left, port, right, other).primitive
        rotation = connection.rotation
        turn = 0
        if isinstance(rotation, DiscreteConnectionRotation):
            turn = rotation.index
        elif isinstance(rotation, ContinuousConnectionRotation):
            turn = float(rotation.angle.value)
        pairs.append(
            dict(
                base=left.id.value,
                port=port,
                moving=right.id.value,
                moving_port=other,
                rotation=turn,
                rotations=getattr(primitive.rotation_symmetry, "rotation_count", None),
                ambiguous=counts[end] > 1 or counts[ref] > 1,
            )
        )
    return {"pairs": pairs}
