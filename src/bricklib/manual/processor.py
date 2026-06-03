from __future__ import annotations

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
from bricklib.converters.asset_library_to_assembly import (
    AssetLibraryBrickInstantiator,
    ProjectBrickInstantiator,
)
from bricklib.ids.assembly import AssemblyPartId, BrickInstanceId
from bricklib.manual.buffer import BrickBuffer
from bricklib.manual.errors import InvalidManualStepError
from bricklib.manual.handles import (
    AssemblyPartCopyPlan,
    AssemblyPartHandle,
    BrickHandle,
)
from bricklib.manual.output import (
    AssemblyObjectSnapshot,
    AssemblyPartMultiplicationStepOutput,
    AssemblyPartStepOutput,
    BufferStepOutput,
    ManualPlanProcessorStepResult,
    NoStepOutput,
    StepOutput,
)
from bricklib.manual.requests import (
    AllocateBrickRequest,
    AllocateBricksRequest,
    AssemblyPartMultiplicationStepOutputRequest,
    AssemblyPartStepOutputRequest,
    AssertExhaustedRequest,
    BufferStepOutputRequest,
    ConnectBricksRequest,
    ContinueEnactmentRequest,
    EmphasizeBricksRequest,
    EmphasizeEnactmentRequest,
    EnactConnectionRequest,
    FinalizeStepRequest,
    InitializeStepRequest,
    MultiplyAssemblyPartRequest,
    NoStepOutputRequest,
    StartAssemblyPartRequest,
)
from bricklib.models.asset_reference import MaterializedBrickAssetReference
from bricklib.rendering.scene import RenderStyle


class ManualPlanProcessor:
    """
    Mutates manual assembly state and prepares declarative step outputs.
    """

    def __init__(
        self,
        instantiator: ProjectBrickInstantiator | AssetLibraryBrickInstantiator,
        state: AssemblyState | None = None,
    ) -> None:
        self.state = state or AssemblyState.empty()
        self.geometry_processor = AssemblyGeometryProcessor(self.state)
        self.instantiator = instantiator
        self.brick_buffer = BrickBuffer()
        self.new_brick_ids: list[BrickInstanceId] = []
        self.styles: dict[BrickInstanceId, RenderStyle] = {}
        self.materialized_brick_ids: dict[
            BrickInstanceId, MaterializedBrickAssetReference
        ] = {}
        self.brick_handles_by_id: dict[BrickInstanceId, BrickHandle] = {}
        self.current_step_name: str | None = None

    def initialize_step(self, request: InitializeStepRequest) -> None:
        """
        Start collecting manual actions for a new plan step.
        """
        self.current_step_name = request.step_name
        self.new_brick_ids.clear()
        self.styles.clear()

    def allocate_brick(self, request: AllocateBrickRequest) -> BrickHandle:
        """
        Instantiate one concrete brick and put it in the live buffer.
        """
        self._ensure_step_initialized()
        self._ensure_no_active_enactments()
        self._allocate_brick(request.brick)
        return request.brick

    def allocate_bricks(
        self,
        request: AllocateBricksRequest,
    ) -> tuple[BrickHandle, ...]:
        """
        Instantiate concrete bricks and put them in the live buffer.
        """
        self._ensure_step_initialized()
        self._ensure_no_active_enactments()
        for brick in request.bricks:
            self._allocate_brick(brick)

        return request.bricks

    def start_assembly_part(
        self,
        request: StartAssemblyPartRequest,
    ) -> AssemblyPartHandle:
        """
        Start a new assembly part with a buffered brick as its first brick.
        """
        self._ensure_step_initialized()
        self._ensure_no_active_enactments()
        self.brick_buffer.ensure_contains(request.brick)
        self.geometry_processor.initialize_assembly_part(
            request.assembly_part.assembly_part_id
        )
        self.geometry_processor.place_brick(
            request.brick.brick_instance_id,
            AbsolutePlacement(
                request.assembly_part.assembly_part_id,
                request.transform,
            ),
        )
        self.brick_buffer.consume(request.brick)
        self._record_placed_brick(request.brick)
        return request.assembly_part

    def connect_bricks(self, request: ConnectBricksRequest) -> BrickHandle:
        """
        Connect a moving brick or assembly part to a placed base brick.
        """
        self._ensure_step_initialized()
        self._ensure_no_active_enactments()
        if not self.brick_buffer.contains(request.moving.brick):
            moving_brick_ids = self.geometry_processor.connect_assembly_parts(
                moving=self._connection_reference(request.moving),
                reference=self._connection_reference(request.base),
                rotation=request.rotation,
            )
            self._record_moved_bricks(moving_brick_ids)
            return request.moving.brick

        self.geometry_processor.place_brick(
            request.moving.brick.brick_instance_id,
            ConnectedPlacement(
                moving_connection_name=request.moving.connection_name,
                reference=self._connection_reference(request.base),
                rotation=request.rotation,
            ),
        )
        self.brick_buffer.consume(request.moving.brick)
        self._record_placed_brick(request.moving.brick)
        return request.moving.brick

    def enact_connection(self, request: EnactConnectionRequest):
        """
        Start an enacted connection for a moving brick or assembly part.
        """
        self._ensure_step_initialized()
        self._ensure_no_active_enactments()
        if not self.brick_buffer.contains(request.moving.brick):
            moving_brick_ids = self.geometry_processor.enact_assembly_part_connection(
                enactment_id=request.enactment.enactment_id,
                moving=self._connection_reference(request.moving),
                reference=self._connection_reference(request.base),
                rotation=request.rotation,
            )
            self._record_moved_bricks(moving_brick_ids)
            return request.enactment

        self.geometry_processor.place_brick(
            request.moving.brick.brick_instance_id,
            EnactedConnectedPlacement(
                enactment_id=request.enactment.enactment_id,
                moving_connection_name=request.moving.connection_name,
                reference=self._connection_reference(request.base),
                rotation=request.rotation,
            ),
        )
        self.brick_buffer.consume(request.moving.brick)
        self._record_placed_brick(request.moving.brick)
        return request.enactment

    def continue_enactment(
        self,
        request: ContinueEnactmentRequest,
    ) -> ConnectionEnactmentProgress:
        """
        Advance an active connection enactment.
        """
        self._ensure_step_initialized()
        progress = None
        for _ in range(request.step_count):
            progress = self.geometry_processor.continue_enactment(
                request.enactment.enactment_id
            )
            if progress.completed:
                break

        if progress is None:
            raise InvalidManualStepError("No connection enactment was advanced")

        return progress

    def emphasize_bricks(self, request: EmphasizeBricksRequest) -> None:
        """
        Apply render styles to newly placed bricks and optionally to older bricks.
        """
        self._ensure_step_initialized()
        self._ensure_no_active_enactments()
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
            request.enactment.enactment_id
        )
        if active_enactment is None:
            raise InvalidManualStepError("Active connection enactment cannot be found")

        base_id = active_enactment.reference.brick_instance_id
        for brick_instance_id in self._placed_brick_ids():
            if brick_instance_id == base_id:
                self.styles[brick_instance_id] = request.base_style
            elif brick_instance_id in active_enactment.moving_brick_instance_ids:
                self.styles[brick_instance_id] = request.moving_style
            elif request.other_brick_style is not None:
                self.styles[brick_instance_id] = request.other_brick_style

    def multiply_assembly_part(
        self,
        request: MultiplyAssemblyPartRequest,
    ):
        """
        Create explicit handled copies of one assembly part.
        """
        self._ensure_step_initialized()
        self._ensure_no_active_enactments()
        source_assembly_part_id = request.multiplication.source_assembly_part
        self._get_assembly_part(source_assembly_part_id.assembly_part_id)
        for copy in request.multiplication.copies:
            self._copy_assembly_part(source_assembly_part_id, copy)

        return request.multiplication

    def assert_exhausted(self, request: AssertExhaustedRequest) -> None:
        """
        Assert that no allocated bricks remain in the live buffer.
        """
        self._ensure_step_initialized()
        self.brick_buffer.assert_exhausted()

    def finalize_step(
        self,
        request: FinalizeStepRequest,
    ) -> ManualPlanProcessorStepResult:
        """
        Finalize the current manual step and return a declarative output snapshot.
        """
        self._ensure_step_initialized()
        step_name = self.current_step_name
        if step_name is None:
            raise InvalidManualStepError("No manual step has been initialized")

        output = self._make_step_output(request)
        self._clear_step_local_state()
        return ManualPlanProcessorStepResult(step_name=step_name, output=output)

    def _allocate_brick(self, brick: BrickHandle) -> None:
        instance = self.instantiator.instantiate(
            brick.materialized_brick_id,
            brick.brick_instance_id,
        )
        self.geometry_processor.register_brick(instance)
        self.materialized_brick_ids[brick.brick_instance_id] = (
            brick.materialized_brick_id
        )
        self.brick_handles_by_id[brick.brick_instance_id] = brick
        self.brick_buffer.put(brick)

    def _ensure_step_initialized(self) -> None:
        if self.current_step_name is None:
            raise InvalidManualStepError("No manual step has been initialized")

    def _ensure_no_active_enactments(self) -> None:
        if self.state.active_connection_enactments:
            raise InvalidManualStepError(
                "Only enactment continuation and checks are allowed while an "
                "enactment is active"
            )

    def _connection_reference(self, reference) -> BrickConnectionReference:
        return BrickConnectionReference(
            brick_instance_id=reference.brick.brick_instance_id,
            connection_name=reference.connection_name,
        )

    def _placed_brick_ids(self) -> set[BrickInstanceId]:
        return {
            placed_brick.brick_instance_id for placed_brick in self.state.get_objects()
        }

    def _record_placed_brick(self, brick: BrickHandle) -> None:
        self.materialized_brick_ids[brick.brick_instance_id] = (
            brick.materialized_brick_id
        )
        self.brick_handles_by_id[brick.brick_instance_id] = brick
        self.new_brick_ids.append(brick.brick_instance_id)

    def _record_moved_bricks(
        self,
        brick_instance_ids: tuple[BrickInstanceId, ...],
    ) -> None:
        self.new_brick_ids.extend(brick_instance_ids)

    def _copy_assembly_part(
        self,
        source_assembly_part: AssemblyPartHandle,
        copy: AssemblyPartCopyPlan,
    ) -> AssemblyPartId:
        self.geometry_processor.initialize_assembly_part(
            copy.assembly_part.assembly_part_id
        )
        source_objects = self.state.get_objects(source_assembly_part.assembly_part_id)
        brick_id_map: dict[BrickInstanceId, BrickInstanceId] = {}

        for placed_brick in source_objects:
            source_handle = self._get_brick_handle(placed_brick.brick_instance_id)
            target_handle = self._get_copy_target_handle(copy, source_handle)
            self._ensure_copy_handle_matches_source(source_handle, target_handle)
            source_instance = self.state.brick_instances[placed_brick.brick_instance_id]
            target_instance = BrickInstance(
                id=target_handle.brick_instance_id,
                spec=source_instance.spec,
            )
            self.geometry_processor.register_brick(target_instance)
            self.geometry_processor.place_brick(
                target_handle.brick_instance_id,
                AbsolutePlacement(
                    copy.assembly_part.assembly_part_id,
                    placed_brick.transform,
                ),
            )
            self.materialized_brick_ids[target_handle.brick_instance_id] = (
                target_handle.materialized_brick_id
            )
            self.brick_handles_by_id[target_handle.brick_instance_id] = target_handle
            self.new_brick_ids.append(target_handle.brick_instance_id)
            brick_id_map[placed_brick.brick_instance_id] = (
                target_handle.brick_instance_id
            )

        self._copy_internal_connections(brick_id_map)
        return copy.assembly_part.assembly_part_id

    def _get_copy_target_handle(
        self,
        copy: AssemblyPartCopyPlan,
        source_handle: BrickHandle,
    ) -> BrickHandle:
        try:
            return copy.brick_handles[source_handle]
        except KeyError:
            raise InvalidManualStepError(
                f"No copy brick handle supplied for "
                f"{source_handle.brick_instance_id.value!r}"
            ) from None

    def _ensure_copy_handle_matches_source(
        self,
        source_handle: BrickHandle,
        target_handle: BrickHandle,
    ) -> None:
        if target_handle.materialized_brick_id != source_handle.materialized_brick_id:
            raise InvalidManualStepError(
                "Assembly part copy brick handles must preserve materialized brick IDs"
            )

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
            return self._make_assembly_part_multiplication_output(request.output)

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
        return AssemblyPartStepOutput(
            assembly_part_name=request.assembly_part.display_name,
            objects=self._snapshot_assembly_part_objects(
                request.assembly_part.assembly_part_id
            ),
            styles=self._snapshot_styles(request.assembly_part.assembly_part_id),
        )

    def _make_assembly_part_multiplication_output(
        self,
        request: AssemblyPartMultiplicationStepOutputRequest,
    ) -> AssemblyPartMultiplicationStepOutput:
        source_assembly_part = request.multiplication.source_assembly_part
        return AssemblyPartMultiplicationStepOutput(
            assembly_part_name=source_assembly_part.display_name,
            objects=self._snapshot_assembly_part_objects(
                source_assembly_part.assembly_part_id
            ),
            total_count=request.multiplication.total_count,
            styles=self._snapshot_styles(source_assembly_part.assembly_part_id),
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
    ) -> MaterializedBrickAssetReference:
        try:
            return self.materialized_brick_ids[brick_instance_id]
        except KeyError:
            materialized_brick_id = self.instantiator.get_source(brick_instance_id)
            self.materialized_brick_ids[brick_instance_id] = materialized_brick_id
            return materialized_brick_id

    def _get_brick_handle(self, brick_instance_id: BrickInstanceId) -> BrickHandle:
        try:
            return self.brick_handles_by_id[brick_instance_id]
        except KeyError:
            raise InvalidManualStepError(
                f"Unknown manual brick handle for {brick_instance_id.value!r}"
            ) from None

    def _get_assembly_part(self, assembly_part_id: AssemblyPartId):
        try:
            return self.state.assembly_parts[assembly_part_id]
        except KeyError:
            raise InvalidManualStepError(
                f"Unknown assembly part {assembly_part_id.value!r}"
            ) from None

    def _clear_step_local_state(self) -> None:
        self.current_step_name = None
        self.new_brick_ids.clear()
        self.styles.clear()
