from __future__ import annotations

import dataclasses
import decimal
import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from itertools import product

from bricklib_assembly.brick import BrickInstance
from bricklib_assembly.connection import (
    AssemblyConnectionEnactment,
    AssemblyConnectionPort,
    AssemblyConnectionPrimitive,
    AssemblyConnectionPrimitivePlacement,
    AssemblyOffsetConnection,
    AssemblyRotationSymmetry,
    ContinuousAssemblyRotationSymmetry,
    DiscreteAssemblyRotationSymmetry,
)
from bricklib_assembly.connection_rotation import (
    ConnectionRotation,
    ContinuousConnectionRotation,
    DiscreteConnectionRotation,
)
from bricklib_assembly.errors import (
    AlreadyPlacedBrickError,
    DuplicateBrickInstanceError,
    DuplicateEnactmentError,
    DuplicateSubassemblyError,
    IncompatibleConnectionError,
    InvalidConnectionEnactmentMotionError,
    InvalidConnectionRotationError,
    InvalidSubassemblyConnectionError,
    MissingConnectionEnactmentError,
    OccupiedConnectionError,
    UnknownBrickInstanceError,
    UnknownConnectionError,
    UnknownEnactmentError,
    UnknownSubassemblyError,
    UnplacedBrickError,
    UnsupportedPlacementError,
)
from bricklib_assembly.placement import (
    AbsolutePlacement,
    BrickPlacement,
    ConnectedPlacement,
    EnactedConnectedPlacement,
    RelativePlacement,
)
from bricklib_assembly.state import (
    ActiveConnectionEnactment,
    ActiveConnectionEnactmentTransform,
    AssemblyState,
    BrickConnectionReference,
    ConnectionEnactmentProgress,
    ConnectionInstance,
    Subassembly,
)
from bricklib_core.geometry.preprocessing.frame import FrameTransformationPreprocessor
from bricklib_core.geometry.preprocessing.transformation import (
    TransformationPreprocessor,
    transformations_are_close,
)
from bricklib_core.geometry.primitives.axis import Axis
from bricklib_core.geometry.primitives.point import Point
from bricklib_core.geometry.primitives.quantity import (
    Angle,
    AngleUnit,
    Distance,
    DistanceUnit,
    Number,
)
from bricklib_core.geometry.primitives.transformation import (
    RotationStep,
    Transformation,
    TransformationStep,
    TranslationStep,
)
from bricklib_core.geometry.primitives.vector import DirectionVector, DistanceVector
from bricklib_core.ids.assembly import (
    AssemblyEnactmentId,
    BrickInstanceId,
    SubassemblyId,
)
from bricklib_core.ids.asset_library import BrickConnectionName, ConnectionEnactmentName
from bricklib_core.models.connection import ConnectionParticipantRole

_TRANSFORMATION_PREPROCESSOR = TransformationPreprocessor()
_FRAME_TRANSFORMATION_PREPROCESSOR = FrameTransformationPreprocessor()
_GEOMETRY_TOLERANCE = 1e-9
_ANGLE_TOLERANCE_DEGREES = 1e-6


@dataclasses.dataclass(frozen=True)
class ConnectionEnactmentMotionPath:
    """
    Non-mutating motion path resolved from a connection's enactment transform.
    """

    moving_brick_instance_ids: tuple[BrickInstanceId, ...]
    final_transforms: tuple[ActiveConnectionEnactmentTransform, ...]
    scene_steps: tuple[TransformationStep, ...]

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "moving_brick_instance_ids",
            tuple(self.moving_brick_instance_ids),
        )
        object.__setattr__(self, "final_transforms", tuple(self.final_transforms))
        object.__setattr__(self, "scene_steps", tuple(self.scene_steps))
        if not self.moving_brick_instance_ids:
            raise ValueError("Connection enactment motion needs moved bricks")
        if not self.final_transforms:
            raise ValueError("Connection enactment motion needs final transforms")
        if not self.scene_steps:
            raise ValueError("Connection enactment motion needs scene steps")


class AssemblyGeometryProcessor:
    """
    Mutates assembly state by registering and placing bricks.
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

    def initialize_subassembly(self, subassembly_id: SubassemblyId) -> None:
        """
        Create an empty subassembly.
        """
        if subassembly_id in self.state.subassemblies:
            raise DuplicateSubassemblyError(
                f"Subassembly {subassembly_id.value!r} already exists"
            )

        self.state.subassemblies[subassembly_id] = Subassembly(subassembly_id)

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

        if isinstance(placement, EnactedConnectedPlacement):
            self._place_enacted_connected(brick_instance_id, placement)
            return

        raise UnsupportedPlacementError(
            f"Unsupported placement type {type(placement).__name__}"
        )

    def continue_enactment(
        self,
        enactment_id: AssemblyEnactmentId,
    ) -> ConnectionEnactmentProgress:
        """
        Advance an active connection enactment by one step.
        """
        active_enactment = self._get_active_enactment(enactment_id)
        if not active_enactment.remaining_steps:
            raise UnknownEnactmentError(
                f"Connection enactment {enactment_id.value!r} has no remaining steps"
            )

        played_step = active_enactment.remaining_steps[0]
        remaining_steps = active_enactment.remaining_steps[1:]
        for final_transform in active_enactment.final_transforms:
            self.state.brick_instance_transforms[final_transform.brick_instance_id] = (
                _enactment_transform(
                    final_transform.final_transform,
                    remaining_steps,
                )
            )

        completed = not remaining_steps
        if completed:
            self.state.connections.extend(active_enactment.pending_connections)
            del self.state.active_connection_enactments[enactment_id]
        else:
            self.state.active_connection_enactments[enactment_id] = dataclasses.replace(
                active_enactment,
                remaining_steps=remaining_steps,
            )

        return ConnectionEnactmentProgress(
            id=enactment_id,
            played_step=played_step,
            completed=completed,
        )

    def connect_subassemblies(
        self,
        moving: BrickConnectionReference,
        reference: BrickConnectionReference,
        rotation: ConnectionRotation | None = None,
    ) -> tuple[BrickInstanceId, ...]:
        """
        Move the subassembly containing ``moving`` to connect it to ``reference``.
        """
        resolved = self._resolve_connected_placement(
            brick_instance_id=moving.brick_instance_id,
            moving_connection_name=moving.connection_name,
            reference=reference,
            rotation=rotation,
        )
        moving_subassembly_id = self._get_brick_subassembly(moving.brick_instance_id)
        self._ensure_connectable_subassemblies(
            moving_subassembly_id,
            resolved.reference_subassembly_id,
        )
        moving_brick_instance_ids = self._subassembly_brick_ids(moving_subassembly_id)
        delta_transform = self._subassembly_connection_delta(resolved)
        self._transform_subassembly(moving_brick_instance_ids, delta_transform)
        self.state.brick_instance_transforms[moving.brick_instance_id] = (
            resolved.final_transform
        )
        self._merge_subassemblies(
            moving_subassembly_id,
            resolved.reference_subassembly_id,
            moving_brick_instance_ids,
        )
        self.state.connections.append(resolved.pending_connection)
        return moving_brick_instance_ids

    def connect_subassemblies_many(
        self,
        items: Sequence[
            tuple[
                BrickConnectionReference,
                BrickConnectionReference,
                ConnectionRotation | None,
            ]
        ],
    ) -> tuple[BrickInstanceId, ...]:
        """
        Move one subassembly and connect it through multiple port pairs.
        """
        resolved_items = self._resolve_multi_connected_placements(items)
        resolved_items = self._resolve_automatic_multi_connection_rotations(
            resolved_items
        )
        primary = resolved_items[0]
        moving_subassembly_id = self._get_brick_subassembly(
            primary.moving_reference.brick_instance_id
        )
        moving_brick_instance_ids = self._subassembly_brick_ids(moving_subassembly_id)
        delta_transform = self._subassembly_connection_delta(primary)
        self._validate_multi_secondary_transforms(resolved_items, delta_transform)
        self._transform_subassembly(moving_brick_instance_ids, delta_transform)
        self.state.brick_instance_transforms[
            primary.moving_reference.brick_instance_id
        ] = primary.final_transform
        self._merge_subassemblies(
            moving_subassembly_id,
            primary.reference_subassembly_id,
            moving_brick_instance_ids,
        )
        self.state.connections.extend(
            resolved.pending_connection for resolved in resolved_items
        )
        return moving_brick_instance_ids

    def transform_subassembly(
        self,
        subassembly_id: SubassemblyId,
        transformation: Transformation,
    ) -> tuple[BrickInstanceId, ...]:
        """
        Transform every brick in one subassembly.
        """
        brick_instance_ids = self._subassembly_brick_ids(subassembly_id)
        self._transform_subassembly(brick_instance_ids, transformation)
        return brick_instance_ids

    def rotate_subassembly(
        self,
        subassembly_id: SubassemblyId,
        axis: Axis,
        angle: Angle,
    ) -> tuple[BrickInstanceId, ...]:
        """
        Rotate every brick in one subassembly around a scene axis.
        """
        return self.transform_subassembly(
            subassembly_id,
            Transformation((RotationStep(axis, angle),)),
        )

    def resolve_brick_connection_enactment_motion(
        self,
        brick_instance_id: BrickInstanceId,
        placement: ConnectedPlacement,
        enactment_name: ConnectionEnactmentName | None = None,
    ) -> ConnectionEnactmentMotionPath:
        """
        Resolve transient enactment motion for an unplaced direct brick connection.
        """
        self._get_registered_instance(brick_instance_id)
        self._ensure_unplaced(brick_instance_id)
        resolved = self._resolve_connected_placement(
            brick_instance_id=brick_instance_id,
            moving_connection_name=placement.moving_connection_name,
            reference=placement.reference,
            rotation=placement.rotation,
        )
        resolved_enactment = _resolve_connection_enactment(resolved, enactment_name)
        scene_steps = self._resolve_scene_enactment_steps(
            resolved,
            resolved_enactment,
        )
        _ensure_enactment_motion_steps(resolved, scene_steps)
        return ConnectionEnactmentMotionPath(
            moving_brick_instance_ids=(brick_instance_id,),
            final_transforms=(
                ActiveConnectionEnactmentTransform(
                    brick_instance_id=brick_instance_id,
                    final_transform=resolved.final_transform,
                ),
            ),
            scene_steps=scene_steps,
        )

    def resolve_subassembly_connection_enactment_motion(
        self,
        moving: BrickConnectionReference,
        reference: BrickConnectionReference,
        rotation: ConnectionRotation | None = None,
        enactment_name: ConnectionEnactmentName | None = None,
    ) -> ConnectionEnactmentMotionPath:
        """
        Resolve transient enactment motion for a direct subassembly connection.
        """
        resolved = self._resolve_connected_placement(
            brick_instance_id=moving.brick_instance_id,
            moving_connection_name=moving.connection_name,
            reference=reference,
            rotation=rotation,
        )
        moving_subassembly_id = self._get_brick_subassembly(moving.brick_instance_id)
        self._ensure_connectable_subassemblies(
            moving_subassembly_id,
            resolved.reference_subassembly_id,
        )
        moving_brick_instance_ids = self._subassembly_brick_ids(moving_subassembly_id)
        resolved_enactment = _resolve_connection_enactment(resolved, enactment_name)
        scene_steps = self._resolve_scene_enactment_steps(
            resolved,
            resolved_enactment,
        )
        _ensure_enactment_motion_steps(resolved, scene_steps)
        return ConnectionEnactmentMotionPath(
            moving_brick_instance_ids=moving_brick_instance_ids,
            final_transforms=self._subassembly_final_transforms(
                moving_brick_instance_ids,
                self._subassembly_connection_delta(resolved),
                resolved.moving_reference.brick_instance_id,
                resolved.final_transform,
            ),
            scene_steps=scene_steps,
        )

    def resolve_multi_connection_enactment_motion(
        self,
        items: Sequence[
            tuple[
                BrickConnectionReference,
                BrickConnectionReference,
                ConnectionRotation | None,
            ]
        ],
        enactment_name: ConnectionEnactmentName | None = None,
    ) -> ConnectionEnactmentMotionPath:
        """
        Resolve transient enactment motion for grouped direct subassembly connections.
        """
        resolved_items = self._resolve_multi_connected_placements(items)
        resolved_items = self._resolve_automatic_multi_connection_rotations(
            resolved_items
        )
        primary = resolved_items[0]
        moving_subassembly_id = self._get_brick_subassembly(
            primary.moving_reference.brick_instance_id
        )
        moving_brick_instance_ids = self._subassembly_brick_ids(moving_subassembly_id)
        resolved_enactment = _resolve_connection_enactment(primary, enactment_name)
        scene_steps = self._resolve_scene_enactment_steps(
            primary,
            resolved_enactment,
        )
        _ensure_enactment_motion_steps(primary, scene_steps)
        delta_transform = self._subassembly_connection_delta(primary)
        self._validate_multi_secondary_transforms(resolved_items, delta_transform)
        return ConnectionEnactmentMotionPath(
            moving_brick_instance_ids=moving_brick_instance_ids,
            final_transforms=self._subassembly_final_transforms(
                moving_brick_instance_ids,
                delta_transform,
                primary.moving_reference.brick_instance_id,
                primary.final_transform,
            ),
            scene_steps=scene_steps,
        )

    def enact_subassembly_connection(
        self,
        enactment_id: AssemblyEnactmentId,
        moving: BrickConnectionReference,
        reference: BrickConnectionReference,
        rotation: ConnectionRotation | None = None,
        enactment_name: ConnectionEnactmentName | None = None,
    ) -> tuple[BrickInstanceId, ...]:
        """
        Start an enacted connection by moving an already placed subassembly.
        """
        if enactment_id in self.state.active_connection_enactments:
            raise DuplicateEnactmentError(
                f"Connection enactment {enactment_id.value!r} already exists"
            )

        resolved = self._resolve_connected_placement(
            brick_instance_id=moving.brick_instance_id,
            moving_connection_name=moving.connection_name,
            reference=reference,
            rotation=rotation,
        )
        moving_subassembly_id = self._get_brick_subassembly(moving.brick_instance_id)
        self._ensure_connectable_subassemblies(
            moving_subassembly_id,
            resolved.reference_subassembly_id,
        )
        moving_brick_instance_ids = self._subassembly_brick_ids(moving_subassembly_id)
        resolved_enactment = _resolve_connection_enactment(resolved, enactment_name)
        scene_steps = self._resolve_scene_enactment_steps(
            resolved,
            resolved_enactment,
        )
        final_transforms = self._subassembly_final_transforms(
            moving_brick_instance_ids,
            self._subassembly_connection_delta(resolved),
            resolved.moving_reference.brick_instance_id,
            resolved.final_transform,
        )
        for final_transform in final_transforms:
            self.state.brick_instance_transforms[final_transform.brick_instance_id] = (
                _enactment_transform(final_transform.final_transform, scene_steps)
            )
        self._merge_subassemblies(
            moving_subassembly_id,
            resolved.reference_subassembly_id,
            moving_brick_instance_ids,
        )
        self.state.active_connection_enactments[enactment_id] = (
            ActiveConnectionEnactment(
                id=enactment_id,
                moving=resolved.moving_reference,
                reference=reference,
                pending_connection=resolved.pending_connection,
                subassembly_id=resolved.reference_subassembly_id,
                moving_brick_instance_ids=moving_brick_instance_ids,
                final_transforms=final_transforms,
                remaining_steps=scene_steps,
            )
        )
        return moving_brick_instance_ids

    def enact_subassembly_connections_many(
        self,
        enactment_id: AssemblyEnactmentId,
        items: Sequence[
            tuple[
                BrickConnectionReference,
                BrickConnectionReference,
                ConnectionRotation | None,
            ]
        ],
        enactment_name: ConnectionEnactmentName | None = None,
    ) -> tuple[BrickInstanceId, ...]:
        """
        Start one enacted connection through multiple port pairs.
        """
        if enactment_id in self.state.active_connection_enactments:
            raise DuplicateEnactmentError(
                f"Connection enactment {enactment_id.value!r} already exists"
            )

        resolved_items = self._resolve_multi_connected_placements(items)
        resolved_items = self._resolve_automatic_multi_connection_rotations(
            resolved_items
        )
        primary = resolved_items[0]
        moving_subassembly_id = self._get_brick_subassembly(
            primary.moving_reference.brick_instance_id
        )
        moving_brick_instance_ids = self._subassembly_brick_ids(moving_subassembly_id)
        resolved_enactment = _resolve_connection_enactment(primary, enactment_name)
        scene_steps = self._resolve_scene_enactment_steps(
            primary,
            resolved_enactment,
        )
        delta_transform = self._subassembly_connection_delta(primary)
        self._validate_multi_secondary_transforms(resolved_items, delta_transform)
        final_transforms = self._subassembly_final_transforms(
            moving_brick_instance_ids,
            delta_transform,
            primary.moving_reference.brick_instance_id,
            primary.final_transform,
        )
        for final_transform in final_transforms:
            self.state.brick_instance_transforms[final_transform.brick_instance_id] = (
                _enactment_transform(final_transform.final_transform, scene_steps)
            )
        self._merge_subassemblies(
            moving_subassembly_id,
            primary.reference_subassembly_id,
            moving_brick_instance_ids,
        )
        self.state.active_connection_enactments[enactment_id] = (
            ActiveConnectionEnactment(
                id=enactment_id,
                moving=primary.moving_reference,
                reference=primary.reference,
                pending_connection=primary.pending_connection,
                subassembly_id=primary.reference_subassembly_id,
                moving_brick_instance_ids=moving_brick_instance_ids,
                final_transforms=final_transforms,
                remaining_steps=scene_steps,
                moving_references=tuple(
                    resolved.moving_reference for resolved in resolved_items
                ),
                references=tuple(resolved.reference for resolved in resolved_items),
                pending_connections=tuple(
                    resolved.pending_connection for resolved in resolved_items
                ),
            )
        )
        return moving_brick_instance_ids

    def _place_absolute(
        self, brick_instance_id: BrickInstanceId, placement: AbsolutePlacement
    ) -> None:
        self._get_subassembly(placement.subassembly_id)
        self._place(
            brick_instance_id,
            placement.subassembly_id,
            placement.transform,
        )

    def _place_relative(
        self, brick_instance_id: BrickInstanceId, placement: RelativePlacement
    ) -> None:
        reference_transform = self._get_placed_transform(
            placement.reference_brick_instance_id
        )
        reference_subassembly_id = self._get_brick_subassembly(
            placement.reference_brick_instance_id
        )
        self._place(
            brick_instance_id,
            reference_subassembly_id,
            _compose_transformations(reference_transform, placement.transform),
        )

    def _place_connected(
        self, brick_instance_id: BrickInstanceId, placement: ConnectedPlacement
    ) -> None:
        resolved = self._resolve_connected_placement(
            brick_instance_id=brick_instance_id,
            moving_connection_name=placement.moving_connection_name,
            reference=placement.reference,
            rotation=placement.rotation,
        )
        self._place(
            brick_instance_id,
            resolved.reference_subassembly_id,
            resolved.final_transform,
        )
        self.state.connections.append(resolved.pending_connection)

    def _place_enacted_connected(
        self,
        brick_instance_id: BrickInstanceId,
        placement: EnactedConnectedPlacement,
    ) -> None:
        if placement.enactment_id in self.state.active_connection_enactments:
            raise DuplicateEnactmentError(
                f"Connection enactment {placement.enactment_id.value!r} already exists"
            )

        resolved = self._resolve_connected_placement(
            brick_instance_id=brick_instance_id,
            moving_connection_name=placement.moving_connection_name,
            reference=placement.reference,
            rotation=placement.rotation,
        )
        resolved_enactment = _resolve_connection_enactment(
            resolved,
            placement.enactment_name,
        )
        local_steps = _adapt_enactment_steps(
            resolved_enactment.enactment,
            resolved.compatible.moving_role,
        )
        scene_steps = _transform_enactment_steps_to_scene(
            local_steps,
            _port_frame(
                resolved_enactment.owner_transform,
                resolved_enactment.owner_connection.offset,
            ),
        )
        self._place(
            brick_instance_id,
            resolved.reference_subassembly_id,
            _enactment_transform(resolved.final_transform, scene_steps),
        )
        self.state.active_connection_enactments[placement.enactment_id] = (
            ActiveConnectionEnactment(
                id=placement.enactment_id,
                moving=resolved.moving_reference,
                reference=placement.reference,
                pending_connection=resolved.pending_connection,
                subassembly_id=resolved.reference_subassembly_id,
                moving_brick_instance_ids=(brick_instance_id,),
                final_transforms=(
                    ActiveConnectionEnactmentTransform(
                        brick_instance_id=brick_instance_id,
                        final_transform=resolved.final_transform,
                    ),
                ),
                remaining_steps=scene_steps,
            )
        )

    def _resolve_scene_enactment_steps(
        self,
        resolved: _ResolvedConnectedPlacement,
        resolved_enactment: _ResolvedConnectionEnactment,
    ) -> tuple[TransformationStep, ...]:
        local_steps = _adapt_enactment_steps(
            resolved_enactment.enactment,
            resolved.compatible.moving_role,
        )
        return _transform_enactment_steps_to_scene(
            local_steps,
            _port_frame(
                resolved_enactment.owner_transform,
                resolved_enactment.owner_connection.offset,
            ),
        )

    def _ensure_connectable_subassemblies(
        self,
        moving_subassembly_id: SubassemblyId,
        reference_subassembly_id: SubassemblyId,
    ) -> None:
        if moving_subassembly_id == reference_subassembly_id:
            raise InvalidSubassemblyConnectionError(
                "Cannot connect two ports that already belong to the same subassembly"
            )

    def _subassembly_brick_ids(
        self,
        subassembly_id: SubassemblyId,
    ) -> tuple[BrickInstanceId, ...]:
        return tuple(self._get_subassembly(subassembly_id).brick_instance_ids)

    def _subassembly_connection_delta(
        self,
        resolved: _ResolvedConnectedPlacement,
    ) -> Transformation:
        moving_transform = self._get_placed_transform(
            resolved.moving_reference.brick_instance_id
        )
        return _compose_transformations(
            moving_transform.invert(),
            resolved.final_transform,
        )

    def _subassembly_final_transforms(
        self,
        moving_brick_instance_ids: tuple[BrickInstanceId, ...],
        delta_transform: Transformation,
        selected_brick_instance_id: BrickInstanceId,
        selected_final_transform: Transformation,
    ) -> tuple[ActiveConnectionEnactmentTransform, ...]:
        return tuple(
            ActiveConnectionEnactmentTransform(
                brick_instance_id=brick_instance_id,
                final_transform=(
                    selected_final_transform
                    if brick_instance_id == selected_brick_instance_id
                    else _compose_transformations(
                        self._get_placed_transform(brick_instance_id),
                        delta_transform,
                    )
                ),
            )
            for brick_instance_id in moving_brick_instance_ids
        )

    def _transform_subassembly(
        self,
        brick_instance_ids: tuple[BrickInstanceId, ...],
        delta_transform: Transformation,
    ) -> None:
        for brick_instance_id in brick_instance_ids:
            self.state.brick_instance_transforms[brick_instance_id] = (
                _compose_transformations(
                    self._get_placed_transform(brick_instance_id),
                    delta_transform,
                )
            )

    def _merge_subassemblies(
        self,
        moving_subassembly_id: SubassemblyId,
        reference_subassembly_id: SubassemblyId,
        moving_brick_instance_ids: tuple[BrickInstanceId, ...],
    ) -> None:
        reference_subassembly = self._get_subassembly(reference_subassembly_id)
        for brick_instance_id in moving_brick_instance_ids:
            reference_subassembly.brick_instance_ids.add(brick_instance_id)
            self.state.brick_instance_subassemblies[brick_instance_id] = (
                reference_subassembly_id
            )

        del self.state.subassemblies[moving_subassembly_id]

    def _resolve_connected_placement(
        self,
        brick_instance_id: BrickInstanceId,
        moving_connection_name: BrickConnectionName,
        reference: BrickConnectionReference,
        rotation: ConnectionRotation | None,
    ) -> _ResolvedConnectedPlacement:
        moving_instance = self._get_registered_instance(brick_instance_id)
        reference_instance = self._get_registered_instance(reference.brick_instance_id)
        reference_transform = self._get_placed_transform(reference.brick_instance_id)
        reference_subassembly_id = self._get_brick_subassembly(
            reference.brick_instance_id
        )

        moving_reference = BrickConnectionReference(
            brick_instance_id,
            moving_connection_name,
        )
        self._ensure_connection_free(moving_reference)
        self._ensure_connection_free(reference)

        moving_connection = _get_connection(moving_instance, moving_connection_name)
        reference_connection = _get_connection(
            reference_instance,
            reference.connection_name,
        )
        moving_port = _get_connection_port(moving_instance, moving_connection)
        reference_port = _get_connection_port(reference_instance, reference_connection)
        compatible = resolve_compatible_primitive(
            moving_instance,
            moving_connection,
            reference_instance,
            reference_connection,
        )
        _validate_connection_rotation(rotation, compatible.primitive.rotation_symmetry)
        final_transform = _solve_connected_transform(
            reference_transform=reference_transform,
            reference_connection=reference_connection,
            reference_primitive_placement=compatible.reference_placement,
            moving_connection=moving_connection,
            moving_primitive_placement=compatible.moving_placement,
            rotation=rotation,
            rotation_symmetry=compatible.primitive.rotation_symmetry,
        )
        return _ResolvedConnectedPlacement(
            moving_reference=moving_reference,
            reference=reference,
            pending_connection=ConnectionInstance(
                first=moving_reference,
                second=reference,
                rotation=rotation,
            ),
            reference_subassembly_id=reference_subassembly_id,
            moving_connection=moving_connection,
            reference_connection=reference_connection,
            moving_port=moving_port,
            reference_port=reference_port,
            compatible=compatible,
            reference_transform=reference_transform,
            final_transform=final_transform,
        )

    def matching_connections(
        self,
        references: Sequence[BrickConnectionReference],
        moving: Sequence[BrickConnectionReference],
        final_transforms: Mapping[BrickInstanceId, Transformation],
    ) -> list[ConnectionInstance]:
        """Find free candidate pairs fitting an already determined rigid placement.

        Callers supply eligible endpoints from opposite groups. Resolve against
        the original state, before the proposed merge consumes either endpoint.
        """

        def cells(endpoint, transform):
            instance = self._get_registered_instance(endpoint.brick_instance_id)
            connection = _get_connection(instance, endpoint.connection_name)
            port = _get_connection_port(instance, connection)
            for placement in (*port.provided_primitives, *port.accepted_primitives):
                origin = _primitive_world_frame(connection, placement, transform).origin
                cell = tuple(math.floor(x / _GEOMETRY_TOLERANCE) for x in origin)
                yield placement.primitive_id, cell

        index = defaultdict(set)
        for ref in references:
            for key in cells(ref, self._get_placed_transform(ref.brick_instance_id)):
                index[key].add(ref)

        matches = []
        for end in moving:
            actual = final_transforms[end.brick_instance_id]
            nearby = set()
            for primitive, cell in cells(end, actual):
                # Coincident points may lie on opposite sides of a cell boundary.
                for offset in product((-1, 0, 1), repeat=3):
                    neighbor = tuple(x + d for x, d in zip(cell, offset, strict=True))
                    nearby.update(index.get((primitive, neighbor), ()))
            for ref in sorted(
                nearby,
                key=lambda r: (r.brick_instance_id.value, r.connection_name.name),
            ):
                try:
                    resolved = self._resolve_connected_placement(
                        end.brick_instance_id, end.connection_name, ref, None
                    )
                except IncompatibleConnectionError:
                    continue
                if not transformations_are_close(actual, resolved.final_transform):
                    resolved = self._infer_secondary_multi_connection_rotation(
                        resolved, actual
                    )
                if resolved is not None:
                    matches.append(resolved.pending_connection)
        return matches

    def _resolve_multi_connected_placements(
        self,
        items: Sequence[
            tuple[
                BrickConnectionReference,
                BrickConnectionReference,
                ConnectionRotation | None,
            ]
        ],
    ) -> tuple[_ResolvedConnectedPlacement, ...]:
        if not items:
            raise InvalidSubassemblyConnectionError(
                "Multi-connection needs at least one connection"
            )

        resolved_items = tuple(
            self._resolve_connected_placement(
                brick_instance_id=moving.brick_instance_id,
                moving_connection_name=moving.connection_name,
                reference=reference,
                rotation=rotation,
            )
            for moving, reference, rotation in items
        )
        moving_refs = [resolved.moving_reference for resolved in resolved_items]
        reference_refs = [resolved.reference for resolved in resolved_items]
        if len(set((*moving_refs, *reference_refs))) != len(moving_refs) + len(
            reference_refs
        ):
            raise OccupiedConnectionError(
                "Multi-connection cannot use the same port more than once"
            )

        primary = resolved_items[0]
        moving_subassembly_id = self._get_brick_subassembly(
            primary.moving_reference.brick_instance_id
        )
        self._ensure_connectable_subassemblies(
            moving_subassembly_id,
            primary.reference_subassembly_id,
        )
        for resolved in resolved_items[1:]:
            if (
                self._get_brick_subassembly(resolved.moving_reference.brick_instance_id)
                != moving_subassembly_id
            ):
                raise InvalidSubassemblyConnectionError(
                    "Multi-connection moving ports must belong to the same subassembly"
                )
            if resolved.reference_subassembly_id != primary.reference_subassembly_id:
                raise InvalidSubassemblyConnectionError(
                    "Multi-connection base ports must belong to the same subassembly"
                )

        return resolved_items

    def _resolve_automatic_multi_connection_rotations(
        self,
        resolved_items: tuple[_ResolvedConnectedPlacement, ...],
    ) -> tuple[_ResolvedConnectedPlacement, ...]:
        if len(resolved_items) == 1:
            return resolved_items

        resolved_items = self._resolve_primary_multi_connection_rotation(resolved_items)
        primary = resolved_items[0]
        delta_transform = self._subassembly_connection_delta(primary)
        return self._resolve_secondary_multi_connection_rotations(
            resolved_items,
            delta_transform,
        )

    def _resolve_primary_multi_connection_rotation(
        self,
        resolved_items: tuple[_ResolvedConnectedPlacement, ...],
    ) -> tuple[_ResolvedConnectedPlacement, ...]:
        primary = resolved_items[0]
        if primary.pending_connection.rotation is not None:
            return resolved_items

        candidate_angle = self._infer_primary_multi_connection_angle(resolved_items)
        if candidate_angle is None:
            return resolved_items

        for angle in (candidate_angle, -candidate_angle):
            valid, rotation = _connection_rotation_from_angle_degrees(
                angle,
                primary.compatible.primitive.rotation_symmetry,
            )
            if not valid:
                continue

            candidate_primary = self._resolve_connected_placement_with_rotation(
                primary,
                rotation,
            )
            candidate_delta = self._subassembly_connection_delta(candidate_primary)
            if self._primary_rotation_matches_secondary_positions(
                resolved_items,
                candidate_delta,
            ):
                return (candidate_primary, *resolved_items[1:])

        raise InvalidSubassemblyConnectionError(
            "Multi-connection primary pair requires a coupling rotation that is "
            "outside the port rotation freedom"
        )

    def _infer_primary_multi_connection_angle(
        self,
        resolved_items: tuple[_ResolvedConnectedPlacement, ...],
    ) -> float | None:
        primary = resolved_items[0]
        baseline_delta = self._subassembly_connection_delta(primary)
        primary_frame = _reference_primitive_world_frame(primary)
        inferred_angle: float | None = None

        for resolved in resolved_items[1:]:
            moving_transform = _compose_transformations(
                self._get_placed_transform(resolved.moving_reference.brick_instance_id),
                baseline_delta,
            )
            moving_frame = _moving_primitive_world_frame(resolved, moving_transform)
            reference_frame = _reference_primitive_world_frame(resolved)
            angle = _angle_between_radial_offsets(
                primary_frame.origin,
                primary_frame.direction,
                moving_frame.origin,
                reference_frame.origin,
            )
            if angle is None:
                continue
            if inferred_angle is None:
                inferred_angle = angle
                continue
            if not _angles_are_close_modulo(inferred_angle, angle):
                raise InvalidSubassemblyConnectionError(
                    "Multi-connection secondary pairs require inconsistent primary "
                    "coupling rotations"
                )

        return inferred_angle

    def _primary_rotation_matches_secondary_positions(
        self,
        resolved_items: tuple[_ResolvedConnectedPlacement, ...],
        delta_transform: Transformation,
    ) -> bool:
        for resolved in resolved_items[1:]:
            moving_transform = _compose_transformations(
                self._get_placed_transform(resolved.moving_reference.brick_instance_id),
                delta_transform,
            )
            moving_frame = _moving_primitive_world_frame(resolved, moving_transform)
            reference_frame = _reference_primitive_world_frame(resolved)
            if not _points_are_close(moving_frame.origin, reference_frame.origin):
                return False

        return True

    def _resolve_secondary_multi_connection_rotations(
        self,
        resolved_items: tuple[_ResolvedConnectedPlacement, ...],
        delta_transform: Transformation,
    ) -> tuple[_ResolvedConnectedPlacement, ...]:
        updated_items = [resolved_items[0]]
        for resolved in resolved_items[1:]:
            transformed = _compose_transformations(
                self._get_placed_transform(resolved.moving_reference.brick_instance_id),
                delta_transform,
            )
            if transformations_are_close(transformed, resolved.final_transform):
                updated_items.append(resolved)
                continue
            if resolved.pending_connection.rotation is not None:
                updated_items.append(resolved)
                continue

            inferred = self._infer_secondary_multi_connection_rotation(
                resolved,
                transformed,
            )
            updated_items.append(inferred or resolved)

        return tuple(updated_items)

    def _infer_secondary_multi_connection_rotation(
        self,
        resolved: _ResolvedConnectedPlacement,
        actual_transform: Transformation,
    ) -> _ResolvedConnectedPlacement | None:
        moving_frame = _moving_primitive_world_frame(resolved, actual_transform)
        reference_frame = _reference_primitive_world_frame(resolved)
        if not _points_are_close(moving_frame.origin, reference_frame.origin):
            return None
        if not _directions_are_same(
            moving_frame.direction,
            reference_frame.direction,
        ):
            return None

        angle = _signed_angle_degrees_around_axis(
            moving_frame.reference_direction,
            reference_frame.reference_direction,
            reference_frame.direction,
        )
        for candidate_angle in (angle, -angle):
            valid, rotation = _connection_rotation_from_angle_degrees(
                candidate_angle,
                resolved.compatible.primitive.rotation_symmetry,
            )
            if not valid:
                continue

            candidate = self._resolve_connected_placement_with_rotation(
                resolved,
                rotation,
            )
            if transformations_are_close(actual_transform, candidate.final_transform):
                return candidate

        return None

    def _resolve_connected_placement_with_rotation(
        self,
        resolved: _ResolvedConnectedPlacement,
        rotation: ConnectionRotation | None,
    ) -> _ResolvedConnectedPlacement:
        _validate_connection_rotation(
            rotation,
            resolved.compatible.primitive.rotation_symmetry,
        )
        final_transform = _solve_connected_transform(
            reference_transform=resolved.reference_transform,
            reference_connection=resolved.reference_connection,
            reference_primitive_placement=resolved.compatible.reference_placement,
            moving_connection=resolved.moving_connection,
            moving_primitive_placement=resolved.compatible.moving_placement,
            rotation=rotation,
            rotation_symmetry=resolved.compatible.primitive.rotation_symmetry,
        )
        return dataclasses.replace(
            resolved,
            pending_connection=ConnectionInstance(
                first=resolved.moving_reference,
                second=resolved.reference,
                rotation=rotation,
            ),
            final_transform=final_transform,
        )

    def _validate_multi_secondary_transforms(
        self,
        resolved_items: tuple[_ResolvedConnectedPlacement, ...],
        delta_transform: Transformation,
    ) -> None:
        for resolved in resolved_items[1:]:
            transformed = _compose_transformations(
                self._get_placed_transform(resolved.moving_reference.brick_instance_id),
                delta_transform,
            )
            if not transformations_are_close(transformed, resolved.final_transform):
                raise InvalidSubassemblyConnectionError(
                    "Multi-connection secondary pair is outside the configured "
                    "connection tolerance"
                )

    def _place(
        self,
        brick_instance_id: BrickInstanceId,
        subassembly_id: SubassemblyId,
        transform: Transformation,
    ) -> None:
        self.state.subassemblies[subassembly_id].brick_instance_ids.add(
            brick_instance_id
        )
        self.state.brick_instance_subassemblies[brick_instance_id] = subassembly_id
        self.state.brick_instance_transforms[brick_instance_id] = transform

    def _get_registered_instance(
        self, brick_instance_id: BrickInstanceId
    ) -> BrickInstance:
        try:
            return self.state.brick_instances[brick_instance_id]
        except KeyError:
            raise UnknownBrickInstanceError(
                f"Unknown brick instance {brick_instance_id.value!r}"
            ) from None

    def _get_subassembly(self, subassembly_id: SubassemblyId) -> Subassembly:
        try:
            return self.state.subassemblies[subassembly_id]
        except KeyError:
            raise UnknownSubassemblyError(
                f"Unknown subassembly {subassembly_id.value!r}"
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

    def _get_brick_subassembly(
        self, brick_instance_id: BrickInstanceId
    ) -> SubassemblyId:
        self._get_registered_instance(brick_instance_id)
        try:
            return self.state.brick_instance_subassemblies[brick_instance_id]
        except KeyError:
            raise UnplacedBrickError(
                f"Brick instance {brick_instance_id.value!r} is not placed"
            ) from None

    def _ensure_unplaced(self, brick_instance_id: BrickInstanceId) -> None:
        if brick_instance_id in self.state.brick_instance_subassemblies:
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

        for enactment in self.state.active_connection_enactments.values():
            if reference in (
                *enactment.moving_references,
                *enactment.references,
            ):
                raise OccupiedConnectionError(
                    "Connection "
                    f"{reference.brick_instance_id.value!r}."
                    f"{reference.connection_name.name!r} is already reserved"
                )

    def _get_active_enactment(
        self,
        enactment_id: AssemblyEnactmentId,
    ) -> ActiveConnectionEnactment:
        try:
            return self.state.active_connection_enactments[enactment_id]
        except KeyError:
            raise UnknownEnactmentError(
                f"Unknown connection enactment {enactment_id.value!r}"
            ) from None


def _compose_transformations(
    first: Transformation,
    *others: Transformation,
) -> Transformation:
    return _TRANSFORMATION_PREPROCESSOR.compose(first, *others)


def _enactment_transform(
    final_transform: Transformation,
    remaining_play_steps: tuple[TransformationStep, ...],
) -> Transformation:
    return _compose_transformations(
        final_transform,
        _transformation_from_steps(
            tuple(step.invert() for step in reversed(remaining_play_steps))
        ),
    )


def _resolve_connection_enactment(
    resolved: _ResolvedConnectedPlacement,
    enactment_name: ConnectionEnactmentName | None,
) -> _ResolvedConnectionEnactment:
    participants = (
        (
            resolved.moving_port,
            resolved.moving_connection,
            resolved.final_transform,
        ),
        (
            resolved.reference_port,
            resolved.reference_connection,
            resolved.reference_transform,
        ),
    )
    if resolved.compatible.moving_role == ConnectionParticipantRole.ACCEPTOR:
        participants = tuple(reversed(participants))

    provider, acceptor = participants
    candidates = [provider]
    if acceptor[1].connection_port_id != provider[1].connection_port_id:
        candidates.append(acceptor)

    for port, connection, transform in candidates:
        for enactment in port.enactments:
            if enactment_name is None or enactment.name == enactment_name:
                return _ResolvedConnectionEnactment(
                    enactment=enactment,
                    owner_connection=connection,
                    owner_transform=transform,
                )

    selector = (
        "default connection enactment"
        if enactment_name is None
        else f"connection enactment {enactment_name.value!r}"
    )
    raise MissingConnectionEnactmentError(
        f"No {selector} found for ports "
        f"{resolved.moving_connection.connection_port_id.value!r} and "
        f"{resolved.reference_connection.connection_port_id.value!r}"
    )


def _ensure_enactment_motion_steps(
    resolved: _ResolvedConnectedPlacement,
    scene_steps: tuple[TransformationStep, ...],
) -> None:
    if scene_steps:
        return

    raise InvalidConnectionEnactmentMotionError(
        "Connection enactment for ports "
        f"{resolved.moving_connection.connection_port_id.value!r} and "
        f"{resolved.reference_connection.connection_port_id.value!r} "
        "does not define any transformation steps"
    )


def _adapt_enactment_steps(
    enactment: AssemblyConnectionEnactment,
    moving_role: ConnectionParticipantRole,
) -> tuple[TransformationStep, ...]:
    if enactment.subject_role == moving_role:
        return enactment.steps

    return tuple(step.invert() for step in enactment.steps)


def _transform_enactment_steps_to_scene(
    steps: tuple[TransformationStep, ...],
    port_frame: Transformation,
) -> tuple[TransformationStep, ...]:
    return tuple(
        _FRAME_TRANSFORMATION_PREPROCESSOR.transform_step_to_frame(step, port_frame)
        for step in steps
    )


def _port_frame(
    brick_transform: Transformation,
    connection_offset: Transformation,
) -> Transformation:
    return _compose_transformations(connection_offset, brick_transform)


def _get_connection(
    instance: BrickInstance,
    connection_name: BrickConnectionName,
) -> AssemblyOffsetConnection:
    for connection in instance.spec.connections:
        if connection.name == connection_name:
            return connection

    raise UnknownConnectionError(
        f"Brick instance {instance.id.value!r} has no connection "
        f"{connection_name.name!r}"
    )


def _get_connection_port(
    instance: BrickInstance,
    connection: AssemblyOffsetConnection,
) -> AssemblyConnectionPort:
    try:
        return instance.spec.connection_ports[connection.connection_port_id]
    except KeyError:
        raise UnknownConnectionError(
            f"Brick instance {instance.id.value!r} references unknown connection port "
            f"{connection.connection_port_id.value!r}"
        ) from None


@dataclasses.dataclass(frozen=True)
class CompatiblePrimitive:
    """
    Resolved compatible primitive and placements for a connected placement.
    """

    primitive: AssemblyConnectionPrimitive
    moving_placement: AssemblyConnectionPrimitivePlacement
    reference_placement: AssemblyConnectionPrimitivePlacement
    moving_role: ConnectionParticipantRole
    reference_role: ConnectionParticipantRole


@dataclasses.dataclass(frozen=True)
class _ResolvedConnectedPlacement:
    """
    Fully resolved geometry and metadata for a connected placement.
    """

    moving_reference: BrickConnectionReference
    reference: BrickConnectionReference
    pending_connection: ConnectionInstance
    reference_subassembly_id: SubassemblyId
    moving_connection: AssemblyOffsetConnection
    reference_connection: AssemblyOffsetConnection
    moving_port: AssemblyConnectionPort
    reference_port: AssemblyConnectionPort
    compatible: CompatiblePrimitive
    reference_transform: Transformation
    final_transform: Transformation


@dataclasses.dataclass(frozen=True)
class _PrimitiveWorldFrame:
    """
    Primitive frame resolved in scene coordinates.
    """

    origin: tuple[float, float, float]
    direction: tuple[float, float, float]
    reference_direction: tuple[float, float, float]


@dataclasses.dataclass(frozen=True)
class _ResolvedConnectionEnactment:
    """
    Connection enactment with the frame of the port that defined it.
    """

    enactment: AssemblyConnectionEnactment
    owner_connection: AssemblyOffsetConnection
    owner_transform: Transformation


def reference_port_direction(
    moving: BrickInstance,
    moving_name: BrickConnectionName,
    base: BrickInstance,
    base_name: BrickConnectionName,
) -> tuple[float, float, float]:
    """Return the outward primitive axis in the base brick's local coordinates."""
    reference = _get_connection(base, base_name)
    pair = resolve_compatible_primitive(
        moving, _get_connection(moving, moving_name), base, reference
    )
    return _primitive_world_frame(
        reference, pair.reference_placement, Transformation(())
    ).direction


def resolve_compatible_primitive(
    moving_instance: BrickInstance,
    moving_connection: AssemblyOffsetConnection,
    reference_instance: BrickInstance,
    reference_connection: AssemblyOffsetConnection,
) -> CompatiblePrimitive:
    """Resolve the same primitive and participant roles for placement and editing."""
    moving_port = _get_connection_port(moving_instance, moving_connection)
    reference_port = _get_connection_port(reference_instance, reference_connection)

    placement_pair = _find_compatible_primitive_placements(
        moving_port.provided_primitives,
        reference_port.accepted_primitives,
    )
    moving_role = ConnectionParticipantRole.PROVIDER
    reference_role = ConnectionParticipantRole.ACCEPTOR
    if placement_pair is None:
        placement_pair = _find_compatible_primitive_placements(
            moving_port.accepted_primitives,
            reference_port.provided_primitives,
        )
        moving_role = ConnectionParticipantRole.ACCEPTOR
        reference_role = ConnectionParticipantRole.PROVIDER

    if placement_pair is None:
        raise IncompatibleConnectionError(
            "No compatible provided/accepted primitive pair found for "
            f"{moving_connection.name.name!r} and {reference_connection.name.name!r}"
        )

    moving_placement, reference_placement = placement_pair
    primitive_id = moving_placement.primitive_id
    primitive = moving_instance.spec.connection_primitives.get(
        primitive_id
    ) or reference_instance.spec.connection_primitives.get(primitive_id)
    if primitive is None:
        raise IncompatibleConnectionError(
            f"Connection primitive {primitive_id.value!r} is not resolved"
        )

    return CompatiblePrimitive(
        primitive=primitive,
        moving_placement=moving_placement,
        reference_placement=reference_placement,
        moving_role=moving_role,
        reference_role=reference_role,
    )


def _find_compatible_primitive_placements(
    provided,
    accepted,
) -> (
    tuple[
        AssemblyConnectionPrimitivePlacement,
        AssemblyConnectionPrimitivePlacement,
    ]
    | None
):
    accepted_ids = {placement.primitive_id for placement in accepted}
    for placement in provided:
        if placement.primitive_id in accepted_ids:
            for accepted_placement in accepted:
                if accepted_placement.primitive_id == placement.primitive_id:
                    return placement, accepted_placement

    return None


def _validate_connection_rotation(
    rotation: ConnectionRotation | None,
    symmetry: AssemblyRotationSymmetry,
) -> None:
    if rotation is None:
        return

    if isinstance(symmetry, ContinuousAssemblyRotationSymmetry):
        if not isinstance(rotation, ContinuousConnectionRotation):
            raise InvalidConnectionRotationError(
                "Continuous rotation symmetry requires ContinuousConnectionRotation"
            )
        return

    if isinstance(symmetry, DiscreteAssemblyRotationSymmetry):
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


def _solve_connected_transform(
    reference_transform: Transformation,
    reference_connection: AssemblyOffsetConnection,
    reference_primitive_placement: AssemblyConnectionPrimitivePlacement,
    moving_connection: AssemblyOffsetConnection,
    moving_primitive_placement: AssemblyConnectionPrimitivePlacement,
    rotation: ConnectionRotation | None,
    rotation_symmetry: AssemblyRotationSymmetry,
) -> Transformation:
    _ensure_mating_directions_are_opposite(
        moving_primitive_placement,
        reference_primitive_placement,
    )
    return _TRANSFORMATION_PREPROCESSOR.compose(
        moving_connection.offset.invert(),
        _primitive_placement_frame_transform(moving_primitive_placement).invert(),
        _connection_rotation_transform(rotation, rotation_symmetry),
        _primitive_placement_frame_transform(reference_primitive_placement),
        reference_connection.offset,
        reference_transform,
    )


def _ensure_mating_directions_are_opposite(
    moving_placement: AssemblyConnectionPrimitivePlacement,
    reference_placement: AssemblyConnectionPrimitivePlacement,
) -> None:
    moving_direction = _normalize(_vector_to_tuple(moving_placement.frame.direction))
    reference_direction = _normalize(
        _vector_to_tuple(reference_placement.frame.direction)
    )
    if math.isclose(
        _dot(moving_direction, reference_direction),
        -1.0,
        abs_tol=1e-9,
    ):
        return

    raise IncompatibleConnectionError(
        "Compatible connection primitive frames must have opposite directions"
    )


def _moving_primitive_world_frame(
    resolved: _ResolvedConnectedPlacement,
    brick_transform: Transformation,
) -> _PrimitiveWorldFrame:
    return _primitive_world_frame(
        resolved.moving_connection,
        resolved.compatible.moving_placement,
        brick_transform,
    )


def _reference_primitive_world_frame(
    resolved: _ResolvedConnectedPlacement,
) -> _PrimitiveWorldFrame:
    return _primitive_world_frame(
        resolved.reference_connection,
        resolved.compatible.reference_placement,
        resolved.reference_transform,
    )


def _primitive_world_frame(
    connection: AssemblyOffsetConnection,
    primitive_placement: AssemblyConnectionPrimitivePlacement,
    brick_transform: Transformation,
) -> _PrimitiveWorldFrame:
    frame_transform = _TRANSFORMATION_PREPROCESSOR.compose(
        _primitive_placement_frame_transform(primitive_placement),
        connection.offset,
        brick_transform,
    )
    return _PrimitiveWorldFrame(
        origin=_transform_point_tuple((0.0, 0.0, 0.0), frame_transform),
        direction=_normalize(
            _transform_direction_tuple((0.0, 0.0, 1.0), frame_transform)
        ),
        reference_direction=_normalize(
            _transform_direction_tuple((1.0, 0.0, 0.0), frame_transform)
        ),
    )


def _angle_between_radial_offsets(
    center: tuple[float, float, float],
    axis: tuple[float, float, float],
    source_point: tuple[float, float, float],
    target_point: tuple[float, float, float],
) -> float | None:
    source_offset = _subtract(source_point, center)
    target_offset = _subtract(target_point, center)
    source_axial = _dot(source_offset, axis)
    target_axial = _dot(target_offset, axis)
    if not math.isclose(
        source_axial,
        target_axial,
        abs_tol=_GEOMETRY_TOLERANCE,
    ):
        raise InvalidSubassemblyConnectionError(
            "Multi-connection secondary pair is outside the configured connection "
            "tolerance"
        )

    source_radial = _subtract(source_offset, _scale(axis, source_axial))
    target_radial = _subtract(target_offset, _scale(axis, target_axial))
    source_radius = _length(source_radial)
    target_radius = _length(target_radial)
    if not math.isclose(
        source_radius,
        target_radius,
        abs_tol=_GEOMETRY_TOLERANCE,
    ):
        raise InvalidSubassemblyConnectionError(
            "Multi-connection secondary pair is outside the configured connection "
            "tolerance"
        )
    if math.isclose(source_radius, 0.0, abs_tol=_GEOMETRY_TOLERANCE):
        return None

    return _signed_angle_degrees_around_axis(source_radial, target_radial, axis)


def _connection_rotation_from_angle_degrees(
    angle_degrees: float,
    symmetry: AssemblyRotationSymmetry,
) -> tuple[bool, ConnectionRotation | None]:
    if _angle_is_zero_modulo(angle_degrees):
        return True, None

    if isinstance(symmetry, ContinuousAssemblyRotationSymmetry):
        return (
            True,
            ContinuousConnectionRotation(
                Angle(
                    decimal.Decimal(str(_normalize_signed_degrees(angle_degrees))),
                    AngleUnit.DEGREES,
                )
            ),
        )

    if isinstance(symmetry, DiscreteAssemblyRotationSymmetry):
        step_degrees = 360.0 / symmetry.rotation_count
        normalized = angle_degrees % 360.0
        index = round(normalized / step_degrees) % symmetry.rotation_count
        if not math.isclose(
            _angular_distance_degrees(normalized, index * step_degrees),
            0.0,
            abs_tol=_ANGLE_TOLERANCE_DEGREES,
        ):
            return False, None
        if index == 0:
            return True, None
        return True, DiscreteConnectionRotation(index)

    raise InvalidConnectionRotationError(
        f"Unsupported rotation symmetry {type(symmetry).__name__}"
    )


def _primitive_placement_frame_transform(
    placement: AssemblyConnectionPrimitivePlacement,
) -> Transformation:
    return _TRANSFORMATION_PREPROCESSOR.compose(
        _frame_orientation_transform(
            placement.frame.direction,
            placement.frame.reference_direction,
        ),
        _rotation_around_axis(placement.frame.direction, placement.rotation_offset),
        _translation_from_point(placement.frame.origin),
    )


def _frame_orientation_transform(
    direction: DirectionVector,
    reference_direction: DirectionVector,
) -> Transformation:
    direction_tuple = _normalize(_vector_to_tuple(direction))
    reference_tuple = _normalize(_vector_to_tuple(reference_direction))
    _ensure_frame_reference_is_perpendicular(direction_tuple, reference_tuple)
    alignment = _rotation_between_vectors(_z_axis_vector(), direction)
    aligned_reference = _transform_direction(
        _x_axis_vector(),
        alignment,
    )
    reference_rotation_angle = _signed_angle_around_axis(
        _normalize(_vector_to_tuple(aligned_reference)),
        reference_tuple,
        direction_tuple,
    )
    return _TRANSFORMATION_PREPROCESSOR.compose(
        alignment,
        _rotation_around_axis(direction, reference_rotation_angle),
    )


def _ensure_frame_reference_is_perpendicular(
    direction: tuple[float, float, float],
    reference_direction: tuple[float, float, float],
) -> None:
    if math.isclose(_dot(direction, reference_direction), 0.0, abs_tol=1e-9):
        return

    raise IncompatibleConnectionError(
        "Connection primitive frame direction and reference_direction "
        "must be perpendicular"
    )


def _signed_angle_around_axis(
    source: tuple[float, float, float],
    target: tuple[float, float, float],
    axis: tuple[float, float, float],
) -> Angle:
    cross = _cross(source, target)
    radians = math.atan2(_dot(axis, cross), _dot(source, target))
    return Angle(decimal.Decimal(str(math.degrees(radians))), AngleUnit.DEGREES)


def _transform_direction(
    direction: DirectionVector,
    transformation: Transformation,
) -> DirectionVector:
    values = _vector_to_tuple(direction)
    for step in transformation.steps:
        if isinstance(step, RotationStep):
            values = _rotate_tuple_around_axis(
                values,
                _normalize(_vector_to_tuple(step.axis.direction)),
                _angle_to_radians(step.angle),
            )
    return _tuple_to_vector(values)


def _transform_point_tuple(
    point: tuple[float, float, float],
    transformation: Transformation,
) -> tuple[float, float, float]:
    values = point
    for step in transformation.steps:
        if isinstance(step, TranslationStep):
            offset = _distance_vector_to_tuple(step.vector)
            values = _add(values, offset)
        if isinstance(step, RotationStep):
            origin = _point_to_tuple(step.axis.origin)
            values = _add(
                origin,
                _rotate_tuple_around_axis(
                    _subtract(values, origin),
                    _normalize(_vector_to_tuple(step.axis.direction)),
                    _angle_to_radians(step.angle),
                ),
            )
    return values


def _transform_direction_tuple(
    direction: tuple[float, float, float],
    transformation: Transformation,
) -> tuple[float, float, float]:
    values = direction
    for step in transformation.steps:
        if isinstance(step, RotationStep):
            values = _rotate_tuple_around_axis(
                values,
                _normalize(_vector_to_tuple(step.axis.direction)),
                _angle_to_radians(step.angle),
            )
    return values


def _rotate_tuple_around_axis(
    values: tuple[float, float, float],
    axis: tuple[float, float, float],
    radians: float,
) -> tuple[float, float, float]:
    cos_value = math.cos(radians)
    sin_value = math.sin(radians)
    axis_dot = _dot(axis, values)
    cross = _cross(axis, values)
    return (
        values[0] * cos_value
        + cross[0] * sin_value
        + axis[0] * axis_dot * (1 - cos_value),
        values[1] * cos_value
        + cross[1] * sin_value
        + axis[1] * axis_dot * (1 - cos_value),
        values[2] * cos_value
        + cross[2] * sin_value
        + axis[2] * axis_dot * (1 - cos_value),
    )


def _connection_rotation_transform(
    rotation: ConnectionRotation | None,
    symmetry: AssemblyRotationSymmetry,
) -> Transformation:
    if rotation is None:
        return _identity_transform()

    if isinstance(rotation, ContinuousConnectionRotation):
        return _rotation_around_axis(_z_axis_vector(), rotation.angle)

    if isinstance(rotation, DiscreteConnectionRotation) and isinstance(
        symmetry, DiscreteAssemblyRotationSymmetry
    ):
        return _rotation_around_axis(
            _z_axis_vector(),
            Angle(
                decimal.Decimal(rotation.index)
                * decimal.Decimal("360")
                / decimal.Decimal(symmetry.rotation_count),
                AngleUnit.DEGREES,
            ),
        )

    raise InvalidConnectionRotationError(
        f"Unsupported connection rotation {type(rotation).__name__}"
    )


def _rotation_between_vectors(
    source: DirectionVector, target: DirectionVector
) -> Transformation:
    source_tuple = _normalize(_vector_to_tuple(source))
    target_tuple = _normalize(_vector_to_tuple(target))
    dot = _clamp(_dot(source_tuple, target_tuple), -1.0, 1.0)

    if math.isclose(dot, 1.0, abs_tol=1e-12):
        return _identity_transform()

    if math.isclose(dot, -1.0, abs_tol=1e-12):
        axis = _perpendicular_axis(source_tuple)
        return _rotation_around_axis(
            _tuple_to_vector(axis),
            Angle(decimal.Decimal("180"), AngleUnit.DEGREES),
        )

    axis = _cross(source_tuple, target_tuple)
    angle = math.degrees(math.acos(dot))
    return _rotation_around_axis(
        _tuple_to_vector(axis),
        Angle(decimal.Decimal(str(angle)), AngleUnit.DEGREES),
    )


def _rotation_around_axis(axis_vector: DirectionVector, angle: Angle) -> Transformation:
    if _is_zero_angle(angle):
        return _identity_transform()

    return _transformation_from_step(
        RotationStep(Axis(_zero_point(), axis_vector), angle)
    )


def _translation_from_point(point: Point) -> Transformation:
    if (
        _is_zero_distance(point.x)
        and _is_zero_distance(point.y)
        and _is_zero_distance(point.z)
    ):
        return _identity_transform()

    return _transformation_from_step(
        TranslationStep(DistanceVector(point.x, point.y, point.z))
    )


def _identity_transform() -> Transformation:
    return Transformation(())


def _transformation_from_step(step: TransformationStep) -> Transformation:
    return Transformation((step,))


def _transformation_from_steps(steps: tuple[TransformationStep, ...]) -> Transformation:
    return Transformation(steps)


def _is_zero_angle(angle: Angle) -> bool:
    return angle.value == 0


def _is_zero_distance(value: Distance) -> bool:
    return value.value == 0


def _zero_point() -> Point:
    zero = Distance(decimal.Decimal("0"), DistanceUnit.MILLIMETERS)
    return Point(zero, zero, zero)


def _x_axis_vector() -> DirectionVector:
    return DirectionVector(_number("1"), _number("0"), _number("0"))


def _z_axis_vector() -> DirectionVector:
    return DirectionVector(_number("0"), _number("0"), _number("1"))


def _number(value: str) -> Number:
    return Number(decimal.Decimal(value))


def _tuple_to_vector(values: tuple[float, float, float]) -> DirectionVector:
    return DirectionVector(
        _number_from_float(values[0]),
        _number_from_float(values[1]),
        _number_from_float(values[2]),
    )


def _number_from_float(value: float) -> Number:
    return Number(decimal.Decimal(str(value)))


def _vector_to_tuple(vector: DirectionVector) -> tuple[float, float, float]:
    return (
        _number_to_float(vector.dx),
        _number_to_float(vector.dy),
        _number_to_float(vector.dz),
    )


def _distance_vector_to_tuple(vector: DistanceVector) -> tuple[float, float, float]:
    return (
        _distance_to_float(vector.dx),
        _distance_to_float(vector.dy),
        _distance_to_float(vector.dz),
    )


def _point_to_tuple(point: Point) -> tuple[float, float, float]:
    return (
        _distance_to_float(point.x),
        _distance_to_float(point.y),
        _distance_to_float(point.z),
    )


def _distance_to_float(distance: Distance) -> float:
    return float(distance.value)


def _number_to_float(number: Number) -> float:
    return float(number.value)


def _angle_to_radians(angle: Angle) -> float:
    if angle.unit == AngleUnit.RADIANS:
        return float(angle.value)

    if angle.unit == AngleUnit.DEGREES:
        return math.radians(float(angle.value))

    raise InvalidConnectionRotationError(f"Unsupported angle unit {angle.unit.name}")


def _normalize(values: tuple[float, float, float]) -> tuple[float, float, float]:
    length = math.sqrt(_dot(values, values))
    if math.isclose(length, 0.0, abs_tol=1e-12):
        raise IncompatibleConnectionError("Cannot use zero-length vector as an axis")

    return (values[0] / length, values[1] / length, values[2] / length)


def _points_are_close(
    left: tuple[float, float, float],
    right: tuple[float, float, float],
) -> bool:
    return _length(_subtract(left, right)) <= _GEOMETRY_TOLERANCE


def _directions_are_opposite(
    left: tuple[float, float, float],
    right: tuple[float, float, float],
) -> bool:
    return math.isclose(
        _dot(_normalize(left), _normalize(right)),
        -1.0,
        abs_tol=_GEOMETRY_TOLERANCE,
    )


def _directions_are_same(
    left: tuple[float, float, float],
    right: tuple[float, float, float],
) -> bool:
    return math.isclose(
        _dot(_normalize(left), _normalize(right)),
        1.0,
        abs_tol=_GEOMETRY_TOLERANCE,
    )


def _signed_angle_degrees_around_axis(
    source: tuple[float, float, float],
    target: tuple[float, float, float],
    axis: tuple[float, float, float],
) -> float:
    source_normalized = _normalize(source)
    target_normalized = _normalize(target)
    axis_normalized = _normalize(axis)
    cross = _cross(source_normalized, target_normalized)
    return math.degrees(
        math.atan2(
            _dot(axis_normalized, cross),
            _dot(source_normalized, target_normalized),
        )
    )


def _angles_are_close_modulo(left: float, right: float) -> bool:
    return math.isclose(
        _angular_distance_degrees(left, right),
        0.0,
        abs_tol=_ANGLE_TOLERANCE_DEGREES,
    )


def _angle_is_zero_modulo(angle_degrees: float) -> bool:
    return math.isclose(
        _angular_distance_degrees(angle_degrees, 0.0),
        0.0,
        abs_tol=_ANGLE_TOLERANCE_DEGREES,
    )


def _angular_distance_degrees(left: float, right: float) -> float:
    return abs((left - right + 180.0) % 360.0 - 180.0)


def _normalize_signed_degrees(angle_degrees: float) -> float:
    return (angle_degrees + 180.0) % 360.0 - 180.0


def _length(values: tuple[float, float, float]) -> float:
    return math.sqrt(_dot(values, values))


def _add(
    left: tuple[float, float, float],
    right: tuple[float, float, float],
) -> tuple[float, float, float]:
    return (left[0] + right[0], left[1] + right[1], left[2] + right[2])


def _subtract(
    left: tuple[float, float, float],
    right: tuple[float, float, float],
) -> tuple[float, float, float]:
    return (left[0] - right[0], left[1] - right[1], left[2] - right[2])


def _scale(
    values: tuple[float, float, float],
    factor: float,
) -> tuple[float, float, float]:
    return (values[0] * factor, values[1] * factor, values[2] * factor)


def _perpendicular_axis(
    values: tuple[float, float, float],
) -> tuple[float, float, float]:
    if abs(values[0]) < 0.9:
        candidate = (1.0, 0.0, 0.0)
    else:
        candidate = (0.0, 1.0, 0.0)

    projection = _dot(candidate, values)
    return _normalize(
        (
            candidate[0] - projection * values[0],
            candidate[1] - projection * values[1],
            candidate[2] - projection * values[2],
        )
    )


def _dot(
    left: tuple[float, float, float],
    right: tuple[float, float, float],
) -> float:
    return left[0] * right[0] + left[1] * right[1] + left[2] * right[2]


def _cross(
    left: tuple[float, float, float],
    right: tuple[float, float, float],
) -> tuple[float, float, float]:
    return (
        left[1] * right[2] - left[2] * right[1],
        left[2] * right[0] - left[0] * right[2],
        left[0] * right[1] - left[1] * right[0],
    )


def _clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))
