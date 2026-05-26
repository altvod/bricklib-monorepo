from __future__ import annotations

from collections.abc import Iterable

from bricklib.assembly.brick import BrickInstance
from bricklib.assembly.geometry_processor import AssemblyGeometryProcessor
from bricklib.assembly.placement import (
    AbsolutePlacement,
    ConnectedPlacement,
    EnactedConnectedPlacement,
)
from bricklib.assembly.state import (
    AssemblyState,
    BrickConnectionReference,
    ConnectionEnactmentProgress,
    ConnectionInstance,
)
from bricklib.converters.registry_to_assembly import ProjectRegistryBrickInstantiator
from bricklib.ids.assembly import AssemblyEnactmentId, AssemblyPartId, BrickInstanceId
from bricklib.ids.registry import MaterializedBrickId
from bricklib.manual.assembly_parts import AssemblyPartName, AssemblyPartNameResolver
from bricklib.manual.buffer import BrickBuffer
from bricklib.manual.errors import (
    DuplicateAssemblyPartNameError,
    DuplicateBrickReferenceError,
    EmptySlotError,
    InvalidManualStepError,
    OccupiedSlotError,
)
from bricklib.manual.id_generation import (
    AssemblyEnactmentIdGenerator,
    AssemblyPartIdGenerator,
    BrickInstanceIdGenerator,
    CounterAssemblyEnactmentIdGenerator,
    CounterAssemblyPartIdGenerator,
    CounterBrickInstanceIdGenerator,
)
from bricklib.manual.output import (
    AssemblyObjectSnapshot,
    AssemblyPartMultiplicationStepOutput,
    AssemblyPartStepOutput,
    BufferStepOutput,
    ManualStepResult,
    NoStepOutput,
    StepOutput,
)
from bricklib.manual.references import BrickReferenceResolver
from bricklib.manual.requests import (
    AllocateBricksRequest,
    AssemblyPartMultiplicationStepOutputRequest,
    AssemblyPartStepOutputRequest,
    BufferStepOutputRequest,
    ContinueEnactmentRequest,
    EmphasizeBricksRequest,
    EmphasizeEnactmentRequest,
    FinalizeStepRequest,
    InitializeStepRequest,
    MultiplyAssemblyPartRequest,
    NoStepOutputRequest,
    PlaceBrickRequest,
    PlaceBrickWithEnactmentRequest,
    SelectAssemblyPartRequest,
    StartAssemblyPartRequest,
    TakeBrickRequest,
)
from bricklib.manual.slots import (
    AssemblyPartMultiplication,
    AssemblyPartMultiplicationSlot,
    AssemblyPartSlot,
    EnactmentSlot,
    PendingBrick,
    PendingBrickSlot,
)
from bricklib.rendering.scene import RenderStyle


class ManualStepProcessor:
    """
    Mutates manual assembly state and prepares declarative step outputs.
    """

    def __init__(
        self,
        instantiator: ProjectRegistryBrickInstantiator,
        state: AssemblyState | None = None,
        brick_instance_id_generator: BrickInstanceIdGenerator | None = None,
        assembly_part_id_generator: AssemblyPartIdGenerator | None = None,
        assembly_enactment_id_generator: AssemblyEnactmentIdGenerator | None = None,
    ) -> None:
        self.state = state or AssemblyState.empty()
        self.geometry_processor = AssemblyGeometryProcessor(self.state)
        self.instantiator = instantiator
        self.brick_buffer = BrickBuffer()
        self.pending_brick_slot = PendingBrickSlot()
        self.enactment_slot = EnactmentSlot()
        self.assembly_part_slot = AssemblyPartSlot()
        self.assembly_part_multiplication_slot = AssemblyPartMultiplicationSlot()
        self.brick_references = BrickReferenceResolver()
        self.assembly_parts = AssemblyPartNameResolver()
        self.new_brick_ids: list[BrickInstanceId] = []
        self.styles: dict[BrickInstanceId, RenderStyle] = {}
        self.materialized_brick_ids: dict[BrickInstanceId, MaterializedBrickId] = {}
        self.current_step_name: str | None = None
        self._brick_instance_id_generator = (
            brick_instance_id_generator or CounterBrickInstanceIdGenerator()
        )
        self._assembly_part_id_generator = (
            assembly_part_id_generator or CounterAssemblyPartIdGenerator()
        )
        self._assembly_enactment_id_generator = (
            assembly_enactment_id_generator or CounterAssemblyEnactmentIdGenerator()
        )

    def initialize_step(self, request: InitializeStepRequest) -> None:
        """
        Start collecting manual actions for a new step.
        """
        self.current_step_name = request.step_name
        self.new_brick_ids.clear()
        self.styles.clear()
        self.assembly_part_multiplication_slot.clear()

    def allocate_bricks(self, request: AllocateBricksRequest) -> None:
        """
        Allocate materialized bricks into the manual brick buffer.
        """
        self._ensure_step_initialized()
        self._ensure_no_active_enactment()
        for allocation in request.allocations:
            self.brick_buffer.put_brick(
                allocation.materialized_brick_id,
                count=allocation.count,
            )

    def take_brick(self, request: TakeBrickRequest) -> PendingBrick:
        """
        Take one brick from the buffer and prepare it as the pending brick.
        """
        self._ensure_step_initialized()
        self._ensure_no_active_enactment()
        if not self.pending_brick_slot.is_empty():
            raise OccupiedSlotError("A pending brick is already waiting for placement")
        if self.brick_buffer.count(request.materialized_brick_id) <= 0:
            self.brick_buffer.take_brick(request.materialized_brick_id)

        brick_instance_id = self._brick_instance_id_generator.generate(
            request.materialized_brick_id,
            name=request.name,
        )
        instance = self.instantiator.instantiate(
            request.materialized_brick_id,
            brick_instance_id,
        )
        self.geometry_processor.register_brick(instance)
        self.brick_buffer.take_brick(request.materialized_brick_id)

        pending_brick = PendingBrick(
            materialized_brick_id=request.materialized_brick_id,
            brick_instance_id=brick_instance_id,
            name=request.name,
        )
        self.pending_brick_slot.put(pending_brick)
        return pending_brick

    def start_assembly_part(self, request: StartAssemblyPartRequest) -> None:
        """
        Start a new assembly part with the pending brick as its first brick.
        """
        self._ensure_step_initialized()
        self._ensure_no_active_enactment()
        pending_brick = self.pending_brick_slot.peek()
        self._ensure_brick_name_available(pending_brick)
        if request.assembly_part_name in self.assembly_parts.names:
            raise DuplicateAssemblyPartNameError(
                f"Assembly part name {request.assembly_part_name.value!r} "
                "is already bound"
            )

        assembly_part_id = self._assembly_part_id_generator.generate(
            request.assembly_part_name
        )
        self.geometry_processor.initialize_assembly_part(assembly_part_id)
        self.assembly_parts.bind_name(request.assembly_part_name, assembly_part_id)
        self._select_assembly_part(assembly_part_id)
        self.geometry_processor.place_brick(
            pending_brick.brick_instance_id,
            AbsolutePlacement(assembly_part_id, request.transform),
        )
        self.pending_brick_slot.clear()
        self._record_placed_brick(pending_brick)

    def select_assembly_part(self, request: SelectAssemblyPartRequest) -> None:
        """
        Select an existing assembly part for later manual operations.
        """
        self._ensure_step_initialized()
        self._ensure_no_active_enactment()
        self._select_assembly_part(
            self.assembly_parts.resolve_name(request.assembly_part_name)
        )

    def place_brick(self, request: PlaceBrickRequest) -> None:
        """
        Connect the pending brick to a referenced brick in the assembly.
        """
        self._ensure_step_initialized()
        self._ensure_no_active_enactment()
        pending_brick = self.pending_brick_slot.peek()
        self._ensure_brick_name_available(pending_brick)
        self.geometry_processor.place_brick(
            pending_brick.brick_instance_id,
            ConnectedPlacement(
                moving_connection_name=request.moving_connection_name,
                reference=self._connection_reference(request),
                rotation=request.rotation,
            ),
        )
        self.pending_brick_slot.clear()
        self._record_placed_brick(pending_brick)

    def place_brick_with_enactment(
        self,
        request: PlaceBrickWithEnactmentRequest,
    ) -> None:
        """
        Start an enacted connection for the pending brick.
        """
        self._ensure_step_initialized()
        self._ensure_no_active_enactment()
        pending_brick = self.pending_brick_slot.peek()
        self._ensure_brick_name_available(pending_brick)
        enactment_id = self._assembly_enactment_id_generator.generate()
        self.geometry_processor.place_brick(
            pending_brick.brick_instance_id,
            EnactedConnectedPlacement(
                enactment_id=enactment_id,
                moving_connection_name=request.moving_connection_name,
                reference=self._connection_reference(request),
                rotation=request.rotation,
            ),
        )
        self.enactment_slot.put(enactment_id)
        self.pending_brick_slot.clear()
        self._record_placed_brick(pending_brick)

    def continue_enactment(
        self,
        request: ContinueEnactmentRequest,
    ) -> ConnectionEnactmentProgress:
        """
        Advance the active connection enactment.
        """
        self._ensure_step_initialized()
        progress = None
        for _ in range(request.step_count):
            enactment_id = self._active_enactment_id()
            progress = self.geometry_processor.continue_enactment(enactment_id)
            if progress.completed:
                self.enactment_slot.clear()
                break

        if progress is None:
            raise InvalidManualStepError("No connection enactment was advanced")

        return progress

    def emphasize_bricks(self, request: EmphasizeBricksRequest) -> None:
        """
        Apply render styles to newly placed bricks and optionally to older bricks.
        """
        self._ensure_step_initialized()
        self._ensure_no_active_enactment()
        new_brick_ids = set(self.new_brick_ids)
        for brick_instance_id in self._placed_brick_ids():
            if brick_instance_id in new_brick_ids:
                self.styles[brick_instance_id] = request.new_brick_style
            elif request.other_brick_style is not None:
                self.styles[brick_instance_id] = request.other_brick_style

    def emphasize_enactment(self, request: EmphasizeEnactmentRequest) -> None:
        """
        Apply render styles to active-enactment bricks and optionally to others.
        """
        self._ensure_step_initialized()
        active_enactment = self.state.active_connection_enactments.get(
            self._active_enactment_id()
        )
        if active_enactment is None:
            raise InvalidManualStepError("Active connection enactment cannot be found")

        subject_ids = {
            active_enactment.moving.brick_instance_id,
            active_enactment.reference.brick_instance_id,
        }
        for brick_instance_id in self._placed_brick_ids():
            if brick_instance_id in subject_ids:
                self.styles[brick_instance_id] = request.subject_style
            elif request.other_brick_style is not None:
                self.styles[brick_instance_id] = request.other_brick_style

    def multiply_assembly_part(self, request: MultiplyAssemblyPartRequest) -> None:
        """
        Create named internal copies of an assembly part for manual multiplication.
        """
        self._ensure_step_initialized()
        self._ensure_no_active_enactment()
        if not self.assembly_part_multiplication_slot.is_empty():
            raise OccupiedSlotError("An assembly part multiplication is already active")

        source_assembly_part_id = self.assembly_parts.resolve_name(
            request.source_assembly_part_name
        )
        self._ensure_new_assembly_part_names_available(request.new_assembly_part_names)
        new_assembly_part_ids = tuple(
            self._copy_assembly_part(request.source_assembly_part_name, target_name)
            for target_name in request.new_assembly_part_names
        )
        self.assembly_part_multiplication_slot.put(
            AssemblyPartMultiplication(
                source_assembly_part_id=source_assembly_part_id,
                new_assembly_part_ids=new_assembly_part_ids,
            )
        )

    def finalize_step(self, request: FinalizeStepRequest) -> ManualStepResult:
        """
        Finalize the current manual step and return a declarative output snapshot.
        """
        self._ensure_step_initialized()
        self._ensure_no_pending_brick()
        step_name = self.current_step_name
        if step_name is None:
            raise InvalidManualStepError("No manual step has been initialized")

        output = self._make_step_output(request)
        self._clear_step_local_state()
        return ManualStepResult(step_name=step_name, output=output)

    def _ensure_step_initialized(self) -> None:
        if self.current_step_name is None:
            raise InvalidManualStepError("No manual step has been initialized")

    def _ensure_no_active_enactment(self) -> None:
        if self.enactment_slot.peek_or_none() is not None:
            raise InvalidManualStepError(
                "Only enactment continuation is allowed while an enactment is active"
            )

    def _active_enactment_id(self) -> AssemblyEnactmentId:
        try:
            return self.enactment_slot.peek()
        except EmptySlotError:
            raise InvalidManualStepError(
                "No active connection enactment to continue"
            ) from None

    def _connection_reference(
        self,
        request: PlaceBrickRequest | PlaceBrickWithEnactmentRequest,
    ) -> BrickConnectionReference:
        return BrickConnectionReference(
            brick_instance_id=self.brick_references.resolve(request.base_brick),
            connection_name=request.base_connection_name,
        )

    def _select_assembly_part(self, assembly_part_id: AssemblyPartId) -> None:
        self.assembly_part_slot.clear()
        self.assembly_part_slot.put(assembly_part_id)

    def _placed_brick_ids(self) -> set[BrickInstanceId]:
        return {
            placed_brick.brick_instance_id for placed_brick in self.state.get_objects()
        }

    def _record_placed_brick(self, pending_brick: PendingBrick) -> None:
        self.materialized_brick_ids[pending_brick.brick_instance_id] = (
            pending_brick.materialized_brick_id
        )
        if pending_brick.name is not None:
            self.brick_references.bind_name(
                pending_brick.name,
                pending_brick.brick_instance_id,
            )
        self.brick_references.remember(pending_brick.brick_instance_id)
        self.new_brick_ids.append(pending_brick.brick_instance_id)

    def _ensure_brick_name_available(self, pending_brick: PendingBrick) -> None:
        if (
            pending_brick.name is not None
            and pending_brick.name in self.brick_references.names
        ):
            raise DuplicateBrickReferenceError(
                f"Brick reference name {pending_brick.name!r} is already bound"
            )

    def _ensure_no_pending_brick(self) -> None:
        if not self.pending_brick_slot.is_empty():
            raise InvalidManualStepError(
                "Cannot finalize a step while a pending brick is unplaced"
            )

    def _ensure_new_assembly_part_names_available(
        self,
        assembly_part_names: Iterable[AssemblyPartName],
    ) -> None:
        seen_names = set()
        for assembly_part_name in assembly_part_names:
            if assembly_part_name in seen_names:
                raise DuplicateAssemblyPartNameError(
                    f"Assembly part name {assembly_part_name.value!r} is duplicated"
                )
            seen_names.add(assembly_part_name)
            if assembly_part_name in self.assembly_parts.names:
                raise DuplicateAssemblyPartNameError(
                    f"Assembly part name {assembly_part_name.value!r} is already bound"
                )

    def _copy_assembly_part(
        self,
        source_assembly_part_name: AssemblyPartName,
        target_assembly_part_name: AssemblyPartName,
    ) -> AssemblyPartId:
        source_assembly_part_id = self.assembly_parts.resolve_name(
            source_assembly_part_name
        )
        target_assembly_part_id = self._assembly_part_id_generator.generate(
            target_assembly_part_name
        )
        source_objects = self.state.get_objects(source_assembly_part_id)
        brick_id_map: dict[BrickInstanceId, BrickInstanceId] = {}

        self.geometry_processor.initialize_assembly_part(target_assembly_part_id)
        self.assembly_parts.bind_name(
            target_assembly_part_name,
            target_assembly_part_id,
        )
        for placed_brick in source_objects:
            source_instance = self.state.brick_instances[placed_brick.brick_instance_id]
            materialized_brick_id = self._get_materialized_brick_id(
                placed_brick.brick_instance_id
            )
            target_brick_instance_id = self._brick_instance_id_generator.generate(
                materialized_brick_id
            )
            target_instance = BrickInstance(
                id=target_brick_instance_id,
                spec=source_instance.spec,
            )
            self.geometry_processor.register_brick(target_instance)
            self.geometry_processor.place_brick(
                target_brick_instance_id,
                AbsolutePlacement(target_assembly_part_id, placed_brick.transform),
            )
            self.materialized_brick_ids[target_brick_instance_id] = (
                materialized_brick_id
            )
            brick_id_map[placed_brick.brick_instance_id] = target_brick_instance_id

        self._copy_internal_connections(brick_id_map)
        return target_assembly_part_id

    def _copy_internal_connections(
        self,
        brick_id_map: dict[BrickInstanceId, BrickInstanceId],
    ) -> None:
        for connection in tuple(self.state.connections):
            if (
                connection.first.brick_instance_id in brick_id_map
                and connection.second.brick_instance_id in brick_id_map
            ):
                self.state.connections.append(
                    ConnectionInstance(
                        first=BrickConnectionReference(
                            brick_instance_id=brick_id_map[
                                connection.first.brick_instance_id
                            ],
                            connection_name=connection.first.connection_name,
                        ),
                        second=BrickConnectionReference(
                            brick_instance_id=brick_id_map[
                                connection.second.brick_instance_id
                            ],
                            connection_name=connection.second.connection_name,
                        ),
                        rotation=connection.rotation,
                    )
                )

    def _make_step_output(self, request: FinalizeStepRequest) -> StepOutput:
        if isinstance(request.output, NoStepOutputRequest):
            return NoStepOutput()

        if isinstance(request.output, AssemblyPartStepOutputRequest):
            return self._make_assembly_part_output(request.output)

        if isinstance(request.output, AssemblyPartMultiplicationStepOutputRequest):
            return self._make_assembly_part_multiplication_output()

        if isinstance(request.output, BufferStepOutputRequest):
            return BufferStepOutput(
                items=(
                    request.output.items_override
                    if request.output.items_override is not None
                    else self.brick_buffer.items()
                ),
                view=request.output.view,
            )

        raise InvalidManualStepError(
            f"Unsupported step output request {type(request.output).__name__}"
        )

    def _make_assembly_part_output(
        self,
        request: AssemblyPartStepOutputRequest,
    ) -> AssemblyPartStepOutput:
        assembly_part_id = self.assembly_parts.resolve_name(request.assembly_part_name)
        return AssemblyPartStepOutput(
            assembly_part_name=request.assembly_part_name.value,
            objects=self._snapshot_assembly_part_objects(assembly_part_id),
            styles=self._snapshot_styles(assembly_part_id),
        )

    def _make_assembly_part_multiplication_output(
        self,
    ) -> AssemblyPartMultiplicationStepOutput:
        try:
            multiplication = self.assembly_part_multiplication_slot.peek()
        except EmptySlotError:
            raise InvalidManualStepError(
                "No assembly part multiplication is active"
            ) from None
        source_name = self._assembly_part_name_for_id(
            multiplication.source_assembly_part_id
        )
        return AssemblyPartMultiplicationStepOutput(
            assembly_part_name=source_name.value,
            objects=self._snapshot_assembly_part_objects(
                multiplication.source_assembly_part_id
            ),
            total_count=multiplication.total_count,
            styles=self._snapshot_styles(multiplication.source_assembly_part_id),
        )

    def _snapshot_assembly_part_objects(
        self,
        assembly_part_id: AssemblyPartId,
    ) -> tuple[AssemblyObjectSnapshot, ...]:
        return tuple(
            AssemblyObjectSnapshot(
                brick_instance_id=placed_brick.brick_instance_id,
                materialized_brick_id=self._get_materialized_brick_id(
                    placed_brick.brick_instance_id
                ),
                model=placed_brick.model,
                transform=placed_brick.transform,
            )
            for placed_brick in self.state.get_objects(assembly_part_id)
        )

    def _snapshot_styles(
        self,
        assembly_part_id: AssemblyPartId,
    ) -> dict[BrickInstanceId, RenderStyle]:
        assembly_part_brick_ids = {
            placed_brick.brick_instance_id
            for placed_brick in self.state.get_objects(assembly_part_id)
        }
        return {
            brick_instance_id: style
            for brick_instance_id, style in self.styles.items()
            if brick_instance_id in assembly_part_brick_ids
        }

    def _get_materialized_brick_id(
        self,
        brick_instance_id: BrickInstanceId,
    ) -> MaterializedBrickId:
        try:
            return self.materialized_brick_ids[brick_instance_id]
        except KeyError:
            materialized_brick_id = self.instantiator.get_source(brick_instance_id)
            self.materialized_brick_ids[brick_instance_id] = materialized_brick_id
            return materialized_brick_id

    def _assembly_part_name_for_id(
        self,
        assembly_part_id: AssemblyPartId,
    ) -> AssemblyPartName:
        for (
            assembly_part_name,
            known_assembly_part_id,
        ) in self.assembly_parts.names.items():
            if known_assembly_part_id == assembly_part_id:
                return assembly_part_name

        raise InvalidManualStepError(
            f"Assembly part ID {assembly_part_id.value!r} has no manual name"
        )

    def _clear_step_local_state(self) -> None:
        self.current_step_name = None
        self.new_brick_ids.clear()
        self.styles.clear()
        self.assembly_part_multiplication_slot.clear()
