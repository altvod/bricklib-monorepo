from __future__ import annotations

from bricklib.assembly.brick import BrickInstance, BrickInstanceId
from bricklib.assembly.connection_rotation import (
    ConnectionRotation,
    ContinuousConnectionRotation,
    DiscreteConnectionRotation,
)
from bricklib.assembly.errors import (
    AlreadyPlacedBrickError,
    DuplicateAssemblyPartError,
    DuplicateBrickInstanceError,
    IncompatibleConnectionError,
    InvalidConnectionRotationError,
    OccupiedConnectionError,
    UnevaluatedGeometryError,
    UnknownAssemblyPartError,
    UnknownBrickInstanceError,
    UnknownConnectionError,
    UnplacedBrickError,
    UnsupportedPlacementError,
)
from bricklib.assembly.placement import (
    AbsolutePlacement,
    BrickPlacement,
    ConnectedPlacement,
    RelativePlacement,
)
from bricklib.assembly.state import (
    AssemblyPart,
    AssemblyPartId,
    AssemblyState,
    BrickConnectionReference,
    PlacedBrick,
)
from bricklib.expression.primitives.base import Unit
from bricklib.geometry.primitives.geometry import Geometry
from bricklib.geometry.primitives.transformation import (
    BasicTransformation,
    ComplexTransformation,
    NullTransformation,
    Transformation,
)
from bricklib.registry.brick_geometry import BrickConnectionName, BrickGeometry
from bricklib.registry.connection import (
    ConnectionPort,
    ConnectionPrimitive,
    ConnectionPrimitiveId,
    ContinuousRotationSymmetry,
    DiscreteRotationSymmetry,
    RotationSymmetry,
)


class AssemblyGeometryProcessor:
    """
    Mutates assembly state by registering bricks, placing them, and exposing objects.
    """

    def __init__(self, state: AssemblyState | None = None) -> None:
        self.state = state or AssemblyState.empty()

    def register_brick(self, instance: BrickInstance) -> None:
        """
        Register an unplaced brick instance.
        """
        if instance.id in self.state.brick_instances:
            raise DuplicateBrickInstanceError(
                f"Brick instance {instance.id.value!r} already exists"
            )

        self.state.brick_instances[instance.id] = instance

    def initialize_assembly_part(self, assembly_part_id: AssemblyPartId) -> None:
        """
        Create an empty assembly part.
        """
        if assembly_part_id in self.state.assembly_parts:
            raise DuplicateAssemblyPartError(
                f"Assembly part {assembly_part_id.value!r} already exists"
            )

        self.state.assembly_parts[assembly_part_id] = AssemblyPart(assembly_part_id)

    def place_brick(
        self,
        brick_instance_id: BrickInstanceId,
        placement: BrickPlacement,
    ) -> None:
        """
        Place an unplaced registered brick according to a placement instruction.
        """
        self._get_registered_instance(brick_instance_id)
        self._ensure_unplaced(brick_instance_id)

        if isinstance(placement, AbsolutePlacement):
            self._place_absolute(brick_instance_id, placement)
            return

        if isinstance(placement, RelativePlacement):
            self._place_relative(brick_instance_id, placement)
            return

        if isinstance(placement, ConnectedPlacement):
            self._place_connected(brick_instance_id, placement)
            return

        raise UnsupportedPlacementError(
            f"Unsupported placement type {type(placement).__name__}"
        )

    def get_objects(
        self,
        assembly_part_id: AssemblyPartId | None = None,
    ) -> list[PlacedBrick]:
        """
        Return render-ready placed bricks, optionally filtered by assembly part.
        """
        if assembly_part_id is None:
            brick_instance_ids = [
                brick_instance_id
                for brick_instance_id in self.state.brick_instances
                if brick_instance_id in self.state.brick_instance_transforms
            ]
        else:
            assembly_part = self._get_assembly_part(assembly_part_id)
            brick_instance_ids = [
                brick_instance_id
                for brick_instance_id in self.state.brick_instances
                if brick_instance_id in assembly_part.brick_instance_ids
            ]

        return [
            self._make_placed_brick(brick_instance_id)
            for brick_instance_id in brick_instance_ids
        ]

    def _place_absolute(
        self, brick_instance_id: BrickInstanceId, placement: AbsolutePlacement
    ) -> None:
        self._get_assembly_part(placement.assembly_part_id)
        _ensure_evaluated_geometry(placement.transform)
        self._place(
            brick_instance_id,
            placement.assembly_part_id,
            placement.transform,
        )

    def _place_relative(
        self, brick_instance_id: BrickInstanceId, placement: RelativePlacement
    ) -> None:
        _ensure_evaluated_geometry(placement.transform)
        reference_transform = self._get_placed_transform(
            placement.reference_brick_instance_id
        )
        reference_assembly_part_id = self._get_brick_assembly_part(
            placement.reference_brick_instance_id
        )
        self._place(
            brick_instance_id,
            reference_assembly_part_id,
            _compose_transformations(reference_transform, placement.transform),
        )

    def _place_connected(
        self, brick_instance_id: BrickInstanceId, placement: ConnectedPlacement
    ) -> None:
        moving_instance = self._get_registered_instance(brick_instance_id)
        reference_instance = self._get_registered_instance(
            placement.reference.brick_instance_id
        )
        self._get_placed_transform(placement.reference.brick_instance_id)
        self._get_brick_assembly_part(placement.reference.brick_instance_id)

        moving_reference = BrickConnectionReference(
            brick_instance_id,
            placement.moving_connection_name,
        )
        self._ensure_connection_free(moving_reference)
        self._ensure_connection_free(placement.reference)

        moving_connection = _get_connection(
            moving_instance,
            placement.moving_connection_name,
        )
        reference_connection = _get_connection(
            reference_instance,
            placement.reference.connection_name,
        )
        primitive = _get_compatible_primitive(
            moving_instance,
            moving_connection,
            reference_instance,
            reference_connection,
        )
        _validate_connection_rotation(
            placement.rotation,
            primitive.rotation_symmetry,
        )

        raise UnsupportedPlacementError(
            "Connected placement transform solving is not implemented yet"
        )

    def _place(
        self,
        brick_instance_id: BrickInstanceId,
        assembly_part_id: AssemblyPartId,
        transform: Transformation,
    ) -> None:
        _ensure_evaluated_geometry(transform)
        self.state.assembly_parts[assembly_part_id].brick_instance_ids.add(
            brick_instance_id
        )
        self.state.brick_instance_assembly_parts[brick_instance_id] = assembly_part_id
        self.state.brick_instance_transforms[brick_instance_id] = transform

    def _make_placed_brick(self, brick_instance_id: BrickInstanceId) -> PlacedBrick:
        instance = self._get_registered_instance(brick_instance_id)
        return PlacedBrick(
            brick_instance_id=brick_instance_id,
            model=instance.spec.model,
            materialization=instance.spec.materialization,
            transform=self.state.brick_instance_transforms[brick_instance_id],
        )

    def _get_registered_instance(
        self, brick_instance_id: BrickInstanceId
    ) -> BrickInstance:
        try:
            return self.state.brick_instances[brick_instance_id]
        except KeyError:
            raise UnknownBrickInstanceError(
                f"Unknown brick instance {brick_instance_id.value!r}"
            ) from None

    def _get_assembly_part(self, assembly_part_id: AssemblyPartId) -> AssemblyPart:
        try:
            return self.state.assembly_parts[assembly_part_id]
        except KeyError:
            raise UnknownAssemblyPartError(
                f"Unknown assembly part {assembly_part_id.value!r}"
            ) from None

    def _get_placed_transform(
        self, brick_instance_id: BrickInstanceId
    ) -> Transformation:
        self._get_registered_instance(brick_instance_id)
        try:
            return self.state.brick_instance_transforms[brick_instance_id]
        except KeyError:
            raise UnplacedBrickError(
                f"Brick instance {brick_instance_id.value!r} is not placed"
            ) from None

    def _get_brick_assembly_part(
        self, brick_instance_id: BrickInstanceId
    ) -> AssemblyPartId:
        self._get_registered_instance(brick_instance_id)
        try:
            return self.state.brick_instance_assembly_parts[brick_instance_id]
        except KeyError:
            raise UnplacedBrickError(
                f"Brick instance {brick_instance_id.value!r} is not placed"
            ) from None

    def _ensure_unplaced(self, brick_instance_id: BrickInstanceId) -> None:
        if brick_instance_id in self.state.brick_instance_assembly_parts:
            raise AlreadyPlacedBrickError(
                f"Brick instance {brick_instance_id.value!r} is already placed"
            )

    def _ensure_connection_free(self, reference: BrickConnectionReference) -> None:
        for connection in self.state.connections:
            if reference in (connection.first, connection.second):
                raise OccupiedConnectionError(
                    "Connection "
                    f"{reference.brick_instance_id.value!r}."
                    f"{reference.connection_name.name!r} is already occupied"
                )


def _compose_transformations(
    first: Transformation,
    second: Transformation,
) -> Transformation:
    steps = [*_flatten_transformation(first), *_flatten_transformation(second)]

    if not steps:
        return NullTransformation()

    if len(steps) == 1:
        return steps[0]

    return ComplexTransformation(steps)


def _flatten_transformation(
    transformation: Transformation,
) -> list[BasicTransformation]:
    if isinstance(transformation, NullTransformation):
        return []

    if isinstance(transformation, ComplexTransformation):
        return [
            step
            for transformation_step in transformation.steps
            for step in _flatten_transformation(transformation_step)
        ]

    if isinstance(transformation, BasicTransformation):
        return [transformation]

    raise UnsupportedPlacementError(
        f"Unsupported transformation type {type(transformation).__name__}"
    )


def _ensure_evaluated_geometry(geometry: Geometry) -> None:
    if not geometry.is_evaluated():
        raise UnevaluatedGeometryError(
            f"Geometry {geometry!r} contains unevaluated expressions"
        )


def _get_connection(
    instance: BrickInstance,
    connection_name: BrickConnectionName,
) -> BrickGeometry.OffsetConnection:
    for connection in instance.spec.connections:
        if connection.name == connection_name:
            _ensure_evaluated_geometry(connection.offset)
            return connection

    raise UnknownConnectionError(
        f"Brick instance {instance.id.value!r} has no connection "
        f"{connection_name.name!r}"
    )


def _get_connection_port(
    instance: BrickInstance,
    connection: BrickGeometry.OffsetConnection,
) -> ConnectionPort:
    try:
        return instance.spec.connection_ports[connection.connection_port_id]
    except KeyError:
        raise UnknownConnectionError(
            f"Brick instance {instance.id.value!r} references unknown connection port "
            f"{connection.connection_port_id.value!r}"
        ) from None


def _get_compatible_primitive(
    moving_instance: BrickInstance,
    moving_connection: BrickGeometry.OffsetConnection,
    reference_instance: BrickInstance,
    reference_connection: BrickGeometry.OffsetConnection,
) -> ConnectionPrimitive:
    moving_port = _get_connection_port(moving_instance, moving_connection)
    reference_port = _get_connection_port(reference_instance, reference_connection)

    primitive_id = _find_compatible_primitive_id(
        moving_port.provided_primitives,
        reference_port.accepted_primitives,
    )
    if primitive_id is None:
        primitive_id = _find_compatible_primitive_id(
            moving_port.accepted_primitives,
            reference_port.provided_primitives,
        )

    if primitive_id is None:
        raise IncompatibleConnectionError(
            "No compatible provided/accepted primitive pair found for "
            f"{moving_connection.name.name!r} and {reference_connection.name.name!r}"
        )

    primitive = moving_instance.spec.connection_primitives.get(
        primitive_id
    ) or reference_instance.spec.connection_primitives.get(primitive_id)
    if primitive is None:
        raise IncompatibleConnectionError(
            f"Connection primitive {primitive_id.value!r} is not resolved"
        )

    return primitive


def _find_compatible_primitive_id(
    provided,
    accepted,
) -> ConnectionPrimitiveId | None:
    accepted_ids = {placement.primitive_id for placement in accepted}
    for placement in provided:
        _ensure_evaluated_geometry(placement.axis)
        if not placement.rotation_offset.is_evaluated():
            raise UnevaluatedGeometryError(
                f"Connection primitive {placement.primitive_id.value!r} has "
                "unevaluated rotation offset"
            )

        if placement.primitive_id in accepted_ids:
            for accepted_placement in accepted:
                if accepted_placement.primitive_id == placement.primitive_id:
                    _ensure_evaluated_geometry(accepted_placement.axis)
                    if not accepted_placement.rotation_offset.is_evaluated():
                        raise UnevaluatedGeometryError(
                            "Compatible connection primitive "
                            f"{accepted_placement.primitive_id.value!r} has "
                            "unevaluated rotation offset"
                        )
                    break

            return placement.primitive_id

    return None


def _validate_connection_rotation(
    rotation: ConnectionRotation | None,
    symmetry: RotationSymmetry,
) -> None:
    if rotation is None:
        return

    if isinstance(symmetry, ContinuousRotationSymmetry):
        if not isinstance(rotation, ContinuousConnectionRotation):
            raise InvalidConnectionRotationError(
                "Continuous rotation symmetry requires ContinuousConnectionRotation"
            )

        if rotation.angle.unit not in (Unit.DEGREES, Unit.RADIANS):
            raise InvalidConnectionRotationError(
                "Continuous connection rotation angle must use angular units"
            )
        return

    if isinstance(symmetry, DiscreteRotationSymmetry):
        if not isinstance(rotation, DiscreteConnectionRotation):
            raise InvalidConnectionRotationError(
                "Discrete rotation symmetry requires DiscreteConnectionRotation"
            )

        if rotation.index < 0 or rotation.index >= symmetry.rotation_count:
            raise InvalidConnectionRotationError(
                f"Discrete connection rotation index {rotation.index} is outside "
                f"0..{symmetry.rotation_count - 1}"
            )
        return

    raise InvalidConnectionRotationError(
        f"Unsupported rotation symmetry {type(symmetry).__name__}"
    )
