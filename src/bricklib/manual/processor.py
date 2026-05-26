from __future__ import annotations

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
)
from bricklib.converters.registry_to_assembly import ProjectRegistryBrickInstantiator
from bricklib.ids.assembly import AssemblyEnactmentId, AssemblyPartId, BrickInstanceId
from bricklib.manual.assembly_parts import AssemblyPartNameResolver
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
from bricklib.manual.references import BrickReferenceResolver
from bricklib.manual.requests import (
    AllocateBricksRequest,
    ContinueEnactmentRequest,
    EmphasizeBricksRequest,
    EmphasizeEnactmentRequest,
    InitializeStepRequest,
    PlaceBrickRequest,
    PlaceBrickWithEnactmentRequest,
    SelectAssemblyPartRequest,
    StartAssemblyPartRequest,
    TakeBrickRequest,
)
from bricklib.manual.slots import (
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
