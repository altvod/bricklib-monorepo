from __future__ import annotations

from bricklib.assembly.brick import BrickInstance, BrickInstanceId
from bricklib.assembly.errors import (
    AlreadyPlacedBrickError,
    DuplicateAssemblyPartError,
    DuplicateBrickInstanceError,
    UnknownAssemblyPartError,
    UnknownBrickInstanceError,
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
    PlacedBrick,
)
from bricklib.geometry.primitives.transformation import (
    BasicTransformation,
    ComplexTransformation,
    NullTransformation,
    Transformation,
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
            raise UnsupportedPlacementError(
                "Connected placement is not implemented yet"
            )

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
        self._place(
            brick_instance_id,
            placement.assembly_part_id,
            placement.transform,
        )

    def _place_relative(
        self, brick_instance_id: BrickInstanceId, placement: RelativePlacement
    ) -> None:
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

    def _place(
        self,
        brick_instance_id: BrickInstanceId,
        assembly_part_id: AssemblyPartId,
        transform: Transformation,
    ) -> None:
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
