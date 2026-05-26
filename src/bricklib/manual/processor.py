from __future__ import annotations

from bricklib.assembly.geometry_processor import AssemblyGeometryProcessor
from bricklib.assembly.state import AssemblyState
from bricklib.converters.registry_to_assembly import ProjectRegistryBrickInstantiator
from bricklib.ids.assembly import BrickInstanceId
from bricklib.manual.assembly_parts import AssemblyPartNameResolver
from bricklib.manual.buffer import BrickBuffer
from bricklib.manual.errors import InvalidManualStepError, OccupiedSlotError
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
    InitializeStepRequest,
    TakeBrickRequest,
)
from bricklib.manual.slots import (
    AssemblyPartMultiplicationSlot,
    AssemblyPartSlot,
    EnactmentSlot,
    PendingBrick,
    PendingBrickSlot,
)
from bricklib.rendering.scene import Emphasis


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
        self.emphasis: dict[BrickInstanceId, Emphasis] = {}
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
        self.emphasis.clear()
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

    def _ensure_step_initialized(self) -> None:
        if self.current_step_name is None:
            raise InvalidManualStepError("No manual step has been initialized")

    def _ensure_no_active_enactment(self) -> None:
        if self.enactment_slot.peek_or_none() is not None:
            raise InvalidManualStepError(
                "Only enactment continuation is allowed while an enactment is active"
            )
