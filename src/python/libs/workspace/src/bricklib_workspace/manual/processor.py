from __future__ import annotations

from bricklib_assembly.brick import BrickInstance
from bricklib_assembly.geometry_processor import AssemblyGeometryProcessor
from bricklib_assembly.placement import (
    AbsolutePlacement,
    ConnectedPlacement,
    EnactedConnectedPlacement,
)
from bricklib_assembly.state import (
    ActiveConnectionEnactment,
    AssemblyState,
    BrickConnectionReference,
    ConnectionEnactmentProgress,
    ConnectionInstance,
)
from bricklib_core.ids.assembly import BrickInstanceId, SubassemblyId
from bricklib_core.models.asset_reference import MaterializedBrickAssetReference
from bricklib_manuals.buffer import BrickBuffer, BufferedBrickItem
from bricklib_manuals.errors import InvalidManualStepError
from bricklib_manuals.handles import (
    BrickHandle,
    EnactmentHandle,
    SubassemblyCopyPlan,
    SubassemblyHandle,
)
from bricklib_manuals.output import (
    AssemblyObjectSnapshot,
    BufferStepOutput,
    ComplexStepOutput,
    ManualPlanProcessorStepResult,
    NoStepOutput,
    StepOutput,
    SubassemblyRepetitionStepOutput,
    SubassemblyStepOutput,
)
from bricklib_manuals.requests import (
    AllocateBrickRequest,
    AllocateBricksRequest,
    AssertExhaustedRequest,
    BufferStepOutputRequest,
    ComplexStepOutputRequest,
    ConnectBricksRequest,
    ConnectionItemRequest,
    ContinueAllEnactmentsRequest,
    ContinueEnactmentRequest,
    EmphasizeBricksRequest,
    EmphasizeEnactmentRequest,
    EnactConnectionRequest,
    FinalizeStepRequest,
    InitializeStepRequest,
    MultiConnectBricksRequest,
    MultiEnactConnectionRequest,
    NoStepOutputRequest,
    RepeatSubassemblyRequest,
    RotateSubassemblyRequest,
    StartSubassemblyRequest,
    SubassemblyRepetitionStepOutputRequest,
    SubassemblyStepOutputRequest,
)
from bricklib_rendering.scene import RenderStyle
from bricklib_workspace.converters.asset_library_to_assembly import (
    AssetLibraryBrickInstantiator,
    ProjectBrickInstantiator,
)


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
        self.step_allocated_bricks: list[BrickHandle] = []
        self.new_brick_ids: list[BrickInstanceId] = []
        self.styles: dict[BrickInstanceId, RenderStyle] = {}
        self.materialized_brick_ids: dict[
            BrickInstanceId, MaterializedBrickAssetReference
        ] = {}
        self.brick_handles_by_id: dict[BrickInstanceId, BrickHandle] = {}
        self.subassembly_handles: dict[SubassemblyId, SubassemblyHandle] = {}
        self.continued_subassembly: SubassemblyHandle | None = None
        self.current_step_name: str | None = None

    def initialize_step(self, request: InitializeStepRequest) -> None:
        """
        Start collecting manual actions for a new plan step.
        """
        self.continued_subassembly = None
        self.current_step_name = request.step_name
        self.step_allocated_bricks.clear()
        self.new_brick_ids.clear()
        self.styles.clear()

    def allocate_brick(self, request: AllocateBrickRequest) -> BrickHandle:
        """
        Instantiate one concrete brick and put it in the live buffer.
        """
        self._ensure_step_initialized()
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
        for brick in request.bricks:
            self._allocate_brick(brick)

        return request.bricks

    def start_subassembly(
        self,
        request: StartSubassemblyRequest,
    ) -> SubassemblyHandle:
        """
        Start a new subassembly with a buffered brick as its first brick.
        """
        self._ensure_step_initialized()
        self.brick_buffer.ensure_contains(request.brick)
        self.geometry_processor.initialize_subassembly(
            request.subassembly.subassembly_id
        )
        self.geometry_processor.place_brick(
            request.brick.brick_instance_id,
            AbsolutePlacement(
                request.subassembly.subassembly_id,
                request.transform,
            ),
        )
        self.brick_buffer.consume(request.brick)
        self._record_placed_brick(request.brick)
        self.subassembly_handles[request.subassembly.subassembly_id] = (
            request.subassembly
        )
        return request.subassembly

    def connect_bricks(self, request: ConnectBricksRequest) -> BrickHandle:
        """
        Connect a moving brick or subassembly to a placed base brick.
        """
        self._ensure_step_initialized()
        self._ensure_connection_does_not_use_active_motion(request.base, request.moving)
        if not self.brick_buffer.contains(request.moving.brick):
            moving_brick_ids = self.geometry_processor.connect_subassemblies(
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

    def connect_bricks_many(
        self,
        request: MultiConnectBricksRequest,
    ) -> tuple[BrickHandle, ...]:
        """
        Connect subassemblies through multiple connection pairs.
        """
        self._ensure_step_initialized()
        self._ensure_multi_items_are_placed(request.items)
        self._ensure_connection_items_do_not_use_active_motion(request.items)
        moving_brick_ids = self.geometry_processor.connect_subassemblies_many(
            tuple(
                (
                    self._connection_reference(item.moving),
                    self._connection_reference(item.base),
                    item.rotation,
                )
                for item in request.items
            )
        )
        self._record_moved_bricks(moving_brick_ids)
        return tuple(item.moving.brick for item in request.items)

    def enact_connection(self, request: EnactConnectionRequest):
        """
        Start an enacted connection for a moving brick or subassembly.
        """
        self._ensure_step_initialized()
        self._ensure_connection_does_not_use_active_motion(request.base, request.moving)
        if not self.brick_buffer.contains(request.moving.brick):
            moving_brick_ids = self.geometry_processor.enact_subassembly_connection(
                enactment_id=request.enactment.enactment_id,
                moving=self._connection_reference(request.moving),
                reference=self._connection_reference(request.base),
                rotation=request.rotation,
                enactment_name=request.enactment_name,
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
                enactment_name=request.enactment_name,
            ),
        )
        self.brick_buffer.consume(request.moving.brick)
        self._record_placed_brick(request.moving.brick)
        return request.enactment

    def enact_connections_many(self, request: MultiEnactConnectionRequest):
        """
        Start one enacted connection through multiple connection pairs.
        """
        self._ensure_step_initialized()
        self._ensure_multi_items_are_placed(request.items)
        self._ensure_connection_items_do_not_use_active_motion(request.items)
        moving_brick_ids = self.geometry_processor.enact_subassembly_connections_many(
            request.enactment.enactment_id,
            tuple(
                (
                    self._connection_reference(item.moving),
                    self._connection_reference(item.base),
                    item.rotation,
                )
                for item in request.items
            ),
            enactment_name=request.enactment_name,
        )
        self._record_moved_bricks(moving_brick_ids)
        return request.enactment

    def active_enactment_subassembly(self) -> SubassemblyHandle:
        """Resolve the single output before any active enactment completes."""
        groups = {
            m.subassembly_id for m in self.state.active_connection_enactments.values()
        }
        if not groups:
            raise InvalidManualStepError("No active enactments to continue")
        if len(groups) != 1:
            raise InvalidManualStepError(
                "Continue all requires a single subassembly. "
                "Use continue_enactment for separate subassemblies."
            )
        group = groups.pop()
        return self.subassembly_handles.get(group, SubassemblyHandle(group))

    def continue_all_enactments(self, request: ContinueAllEnactmentsRequest) -> None:
        """Continue a snapshot because completion removes active entries."""
        self._ensure_step_initialized()
        self.continued_subassembly = self.active_enactment_subassembly()
        for key in tuple(self.state.active_connection_enactments):
            self.continue_enactment(ContinueEnactmentRequest(EnactmentHandle(key)))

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

        self.emphasize_enactments(
            [active_enactment],
            request.base_style,
            request.moving_style,
            request.other_brick_style,
        )

    def emphasize_enactments(
        self,
        motions: list[ActiveConnectionEnactment],
        base_style: RenderStyle,
        moving_style: RenderStyle,
        other_style: RenderStyle | None,
    ) -> None:
        """Style the union, including motions completed earlier in this step."""
        base_ids = {
            ref.brick_instance_id for motion in motions for ref in motion.references
        }
        moving_ids = {
            bid for motion in motions for bid in motion.moving_brick_instance_ids
        }
        for bid in self._placed_brick_ids():
            if bid in moving_ids:
                self.styles[bid] = moving_style
            elif bid in base_ids:
                self.styles[bid] = base_style
            elif other_style is not None:
                self.styles[bid] = other_style

    def repeat_subassembly(
        self,
        request: RepeatSubassemblyRequest,
    ):
        """
        Create explicit handled copies of one subassembly.
        """
        self._ensure_step_initialized()
        source_subassembly_id = request.repetition.source_subassembly
        self._get_subassembly(source_subassembly_id.subassembly_id)
        self._ensure_subassembly_has_no_active_motion(
            source_subassembly_id.subassembly_id
        )
        for copy in request.repetition.copies:
            self._copy_subassembly(source_subassembly_id, copy)

        return request.repetition

    def rotate_subassembly(
        self,
        request: RotateSubassemblyRequest,
    ) -> SubassemblyHandle:
        """
        Rotate a live subassembly around a scene axis.
        """
        self._ensure_step_initialized()
        self._get_subassembly(request.subassembly.subassembly_id)
        self._ensure_subassembly_has_no_active_motion(
            request.subassembly.subassembly_id
        )
        moved_brick_ids = self.geometry_processor.rotate_subassembly(
            request.subassembly.subassembly_id,
            request.axis,
            request.angle,
        )
        self._record_moved_bricks(moved_brick_ids)
        return request.subassembly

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
        self.step_allocated_bricks.append(brick)

    def _ensure_step_initialized(self) -> None:
        if self.current_step_name is None:
            raise InvalidManualStepError("No manual step has been initialized")

    def _ensure_connection_items_do_not_use_active_motion(
        self,
        items: tuple[ConnectionItemRequest, ...],
    ) -> None:
        for item in items:
            self._ensure_connection_does_not_use_active_motion(item.base, item.moving)

    def _ensure_connection_does_not_use_active_motion(
        self,
        base,
        moving,
    ) -> None:
        self._ensure_brick_is_not_actively_moving(base.brick.brick_instance_id)
        if self.brick_buffer.contains(moving.brick):
            return
        self._ensure_moving_subassembly_has_no_active_motion(moving.brick)

    def _ensure_moving_subassembly_has_no_active_motion(
        self, brick: BrickHandle
    ) -> None:
        try:
            subassembly_id = self.state.brick_instance_subassemblies[
                brick.brick_instance_id
            ]
        except KeyError:
            return
        self._ensure_subassembly_has_no_active_motion(subassembly_id)

    def _ensure_subassembly_has_no_active_motion(
        self,
        subassembly_id: SubassemblyId,
    ) -> None:
        subassembly = self._get_subassembly(subassembly_id)
        active_moving_ids = self._active_moving_brick_ids()
        for brick_instance_id in subassembly.brick_instance_ids:
            if brick_instance_id in active_moving_ids:
                raise InvalidManualStepError(
                    "Cannot move or copy a subassembly containing actively moving "
                    f"brick {brick_instance_id.value!r}"
                )

    def _ensure_brick_is_not_actively_moving(
        self,
        brick_instance_id: BrickInstanceId,
    ) -> None:
        if brick_instance_id in self._active_moving_brick_ids():
            raise InvalidManualStepError(
                f"Cannot use actively moving brick {brick_instance_id.value!r} "
                "as a connection base"
            )

    def _active_moving_brick_ids(self) -> set[BrickInstanceId]:
        return {
            brick_instance_id
            for enactment in self.state.active_connection_enactments.values()
            for brick_instance_id in enactment.moving_brick_instance_ids
        }

    def _connection_reference(self, reference) -> BrickConnectionReference:
        return BrickConnectionReference(
            brick_instance_id=reference.brick.brick_instance_id,
            connection_name=reference.connection_name,
        )

    def _ensure_multi_items_are_placed(
        self,
        items: tuple[ConnectionItemRequest, ...],
    ) -> None:
        for item in items:
            base_is_buffered = self.brick_buffer.contains(item.base.brick)
            moving_is_buffered = self.brick_buffer.contains(item.moving.brick)
            if base_is_buffered or moving_is_buffered:
                raise InvalidManualStepError(
                    "Multi-connection items must reference already placed bricks"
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

    def _copy_subassembly(
        self,
        source_subassembly: SubassemblyHandle,
        copy: SubassemblyCopyPlan,
    ) -> SubassemblyId:
        self.geometry_processor.initialize_subassembly(copy.subassembly.subassembly_id)
        self.subassembly_handles[copy.subassembly.subassembly_id] = copy.subassembly
        source_objects = self.state.get_objects(source_subassembly.subassembly_id)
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
                    copy.subassembly.subassembly_id,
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
        return copy.subassembly.subassembly_id

    def _get_copy_target_handle(
        self,
        copy: SubassemblyCopyPlan,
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
                "Subassembly copy brick handles must preserve materialized brick IDs"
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

        if isinstance(request.output, SubassemblyStepOutputRequest):
            return self._make_subassembly_output(request.output)

        if isinstance(request.output, SubassemblyRepetitionStepOutputRequest):
            return self._make_subassembly_repetition_output(request.output)

        if isinstance(request.output, BufferStepOutputRequest):
            return self._make_buffer_output(request.output)

        if isinstance(request.output, ComplexStepOutputRequest):
            return ComplexStepOutput(
                connection=self._make_subassembly_output(request.output.connection)
                if request.output.connection is not None
                else None,
                buffer=self._make_buffer_output(
                    request.output.buffer,
                    use_allocated_items=True,
                )
                if request.output.buffer is not None
                else None,
                repetition=self._make_subassembly_repetition_output(
                    request.output.repetition
                )
                if request.output.repetition is not None
                else None,
            )

        raise InvalidManualStepError(
            f"Unsupported step output request {type(request.output).__name__}"
        )

    def _make_subassembly_output(
        self,
        request: SubassemblyStepOutputRequest,
    ) -> SubassemblyStepOutput:
        if request.subassembly is None:
            request = SubassemblyStepOutputRequest(
                self.continued_subassembly or self.active_enactment_subassembly(),
                request.use_default_style,
            )
        return SubassemblyStepOutput(
            subassembly_name=request.subassembly.display_name,
            objects=self.snapshot_subassembly_objects(
                request.subassembly.subassembly_id
            ),
            styles={}
            if request.use_default_style
            else self._snapshot_styles(request.subassembly.subassembly_id),
        )

    def _make_buffer_output(
        self,
        request: BufferStepOutputRequest,
        *,
        use_allocated_items: bool = False,
    ) -> BufferStepOutput:
        return BufferStepOutput(
            items=(
                request.items_override
                if request.items_override is not None
                else self._allocated_buffer_items()
                if use_allocated_items
                else self.brick_buffer.items()
            ),
            view=request.view,
        )

    def _allocated_buffer_items(self) -> tuple[BufferedBrickItem, ...]:
        items: dict[MaterializedBrickAssetReference, int] = {}
        for brick in self.step_allocated_bricks:
            items[brick.materialized_brick_id] = (
                items.get(brick.materialized_brick_id, 0) + 1
            )
        return tuple(
            BufferedBrickItem(materialized_brick_id, count)
            for materialized_brick_id, count in items.items()
        )

    def _make_subassembly_repetition_output(
        self,
        request: SubassemblyRepetitionStepOutputRequest,
    ) -> SubassemblyRepetitionStepOutput:
        source_subassembly = request.repetition.source_subassembly
        representative_copy = request.repetition.copies[0].subassembly
        representative_copy_plan = request.repetition.copies[0]
        return SubassemblyRepetitionStepOutput(
            subassembly_name=source_subassembly.display_name,
            source_objects=self._snapshot_repetition_subassembly_objects(
                source_subassembly.subassembly_id,
                tuple(
                    handle.brick_instance_id
                    for handle in representative_copy_plan.brick_handles.keys()
                ),
            ),
            copy_objects=self._snapshot_repetition_subassembly_objects(
                representative_copy.subassembly_id,
                tuple(
                    handle.brick_instance_id
                    for handle in representative_copy_plan.brick_handles.values()
                ),
            ),
            copy_count=len(request.repetition.copies),
        )

    def _snapshot_repetition_subassembly_objects(
        self,
        subassembly_id: SubassemblyId,
        fallback_brick_instance_ids: tuple[BrickInstanceId, ...],
    ) -> tuple[AssemblyObjectSnapshot, ...]:
        try:
            self._get_subassembly(subassembly_id)
        except InvalidManualStepError:
            return self._snapshot_brick_objects(fallback_brick_instance_ids)
        return self.snapshot_subassembly_objects(subassembly_id)

    def snapshot_subassembly_objects(
        self,
        subassembly_id: SubassemblyId,
    ) -> tuple[AssemblyObjectSnapshot, ...]:
        """Capture final placements independently of the visible step output."""
        return self._snapshot_brick_objects(
            tuple(
                placed_brick.brick_instance_id
                for placed_brick in self.state.get_objects(subassembly_id)
            )
        )

    def _snapshot_brick_objects(
        self,
        brick_instance_ids: tuple[BrickInstanceId, ...],
    ) -> tuple[AssemblyObjectSnapshot, ...]:
        placed_by_id = {
            placed_brick.brick_instance_id: placed_brick
            for placed_brick in self.state.get_objects()
        }
        return tuple(
            AssemblyObjectSnapshot(
                brick_instance_id=placed_brick.brick_instance_id,
                materialized_brick_id=self._get_materialized_brick_id(
                    placed_brick.brick_instance_id
                ),
                model=placed_brick.model,
                transform=placed_brick.transform,
            )
            for brick_instance_id in brick_instance_ids
            for placed_brick in (placed_by_id[brick_instance_id],)
        )

    def _snapshot_styles(
        self,
        subassembly_id: SubassemblyId,
    ) -> dict[BrickInstanceId, RenderStyle]:
        subassembly_brick_ids = {
            placed_brick.brick_instance_id
            for placed_brick in self.state.get_objects(subassembly_id)
        }
        return {
            brick_instance_id: style
            for brick_instance_id, style in self.styles.items()
            if brick_instance_id in subassembly_brick_ids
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

    def _get_subassembly(self, subassembly_id: SubassemblyId):
        try:
            return self.state.subassemblies[subassembly_id]
        except KeyError:
            raise InvalidManualStepError(
                f"Unknown subassembly {subassembly_id.value!r}"
            ) from None

    def _clear_step_local_state(self) -> None:
        self.current_step_name = None
        self.step_allocated_bricks.clear()
        self.new_brick_ids.clear()
        self.styles.clear()
