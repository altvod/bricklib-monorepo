from __future__ import annotations

import dataclasses
from collections.abc import Callable
from pathlib import Path

from bricklib.application.rendering import (
    ApplicationRenderOptions,
    RenderAllSpec,
    RenderBrickSpec,
    RenderConnectionSpec,
    RenderEnactmentSpec,
    RenderFileResult,
)
from bricklib.assembly.geometry_processor import AssemblyGeometryProcessor
from bricklib.assembly.placement import (
    AbsolutePlacement,
    ConnectedPlacement,
    EnactedConnectedPlacement,
)
from bricklib.assembly.state import AssemblyState, BrickConnectionReference
from bricklib.converters.assembly_to_rendering import (
    AssemblyRenderSceneBuilder,
    AssemblyRenderSceneSpec,
)
from bricklib.converters.registry_to_assembly import ProjectRegistryBrickInstantiator
from bricklib.geometry.primitives.transformation import NullTransformation
from bricklib.ids.assembly import AssemblyEnactmentId, AssemblyPartId, BrickInstanceId
from bricklib.ids.registry import ScenePresetId
from bricklib.project.model.registry import ProjectRegistry
from bricklib.project.render_material_library_builder import (
    ProjectRenderMaterialLibraryBuilder,
)
from bricklib.project.render_request_builder import (
    ProjectRenderRequestBuilder,
    ProjectRenderRequestSpec,
    ProjectScenePresetFactory,
    ProjectScenePresetSpec,
)
from bricklib.project.scene_preset_resolver import ProjectScenePresetResolver
from bricklib.rendering.renderer import Renderer
from bricklib.rendering.scene import RenderRequest, RenderScene

_MAIN_ASSEMBLY_PART_ID = AssemblyPartId("main")
_BRICK_INSTANCE_ID = BrickInstanceId("brick")
_BASE_INSTANCE_ID = BrickInstanceId("base")
_MOVING_INSTANCE_ID = BrickInstanceId("moving")
_ENACTMENT_ID = AssemblyEnactmentId("enactment")

RendererFactory = Callable[[Path, ProjectRegistry], Renderer]


class BricklibApplicationError(Exception):
    """
    Base class for reusable bricklib application orchestration errors.
    """


class MissingDefaultScenePresetError(BricklibApplicationError):
    """
    Raised when rendering needs a scene preset and none can be inferred.
    """


@dataclasses.dataclass(frozen=True)
class ProjectValidationResult:
    """
    Summary of a successfully validated project registry.
    """

    connection_primitives: int
    connection_ports: int
    brick_geometries: int
    materials: int
    materialized_bricks: int
    camera_presets: int
    lighting_presets: int
    scene_presets: int
    variable_definitions: int


class BricklibApplication:
    """
    Project-scoped orchestration entry point used by CLI and future frontends.
    """

    def __init__(
        self,
        project_dir: str | Path,
        registry: ProjectRegistry,
        renderer_factory: RendererFactory | None = None,
    ) -> None:
        self.project_dir = Path(project_dir)
        self.registry = registry
        self._renderer_factory = renderer_factory or _make_default_renderer
        self._renderer: Renderer | None = None

    def get_default_scene_preset_id(self) -> ScenePresetId:
        """
        Return the first configured scene preset ID.
        """
        if not self.registry.scene_presets:
            raise MissingDefaultScenePresetError(
                "No scene preset configured; pass --scene-preset "
                "or add one to the project"
            )

        return self.registry.scene_presets[0].id

    def validate_project(self) -> ProjectValidationResult:
        """
        Validate the loaded project by resolving reusable render and brick data.
        """
        ProjectRenderMaterialLibraryBuilder(self.registry).build_library()
        scene_resolver = ProjectScenePresetResolver(self.registry)
        for scene_preset in self.registry.scene_presets:
            scene_resolver.resolve_scene_preset(scene_preset.id)

        instantiator = ProjectRegistryBrickInstantiator(self.registry)
        for index, materialized_brick in enumerate(self.registry.materialized_bricks):
            instantiator.instantiate(
                materialized_brick.id,
                BrickInstanceId(f"validation-{index}"),
            )

        return ProjectValidationResult(
            connection_primitives=len(self.registry.connection_primitives),
            connection_ports=len(self.registry.connection_ports),
            brick_geometries=len(self.registry.brick_geometries),
            materials=len(self.registry.materials),
            materialized_bricks=len(self.registry.materialized_bricks),
            camera_presets=len(self.registry.camera_presets),
            lighting_presets=len(self.registry.lighting_presets),
            scene_presets=len(self.registry.scene_presets),
            variable_definitions=len(self.registry.variable_definitions),
        )

    def render_brick(self, spec: RenderBrickSpec) -> RenderFileResult:
        """
        Render one materialized brick in its initial orientation.
        """
        state, instantiator = self._make_processor_with_brick(
            spec.materialized_brick_id,
            _BRICK_INSTANCE_ID,
        )
        scene = self._build_scene(state, instantiator, spec.options)
        return self._render_scene_to_file(scene, spec.options, spec.output_file)

    def render_connection(self, spec: RenderConnectionSpec) -> RenderFileResult:
        """
        Render two materialized bricks in their connected placement.
        """
        state, instantiator = self._make_connected_state(spec)
        scene = self._build_scene(state, instantiator, spec.options)
        return self._render_scene_to_file(scene, spec.options, spec.output_file)

    def render_enactment(self, spec: RenderEnactmentSpec) -> RenderFileResult:
        """
        Render a selected step of an explicit connection enactment.
        """
        state, instantiator = self._make_enacted_state(spec)
        scene = self._build_scene(state, instantiator, spec.options)
        return self._render_scene_to_file(scene, spec.options, spec.output_file)

    def render_all(self, spec: RenderAllSpec) -> tuple[RenderFileResult, ...]:
        """
        Render every materialized brick in the project registry.
        """
        return tuple(
            self.render_brick(
                RenderBrickSpec(
                    materialized_brick_id=materialized_brick.id,
                    output_file=spec.output_dir / f"{materialized_brick.id.value}.png",
                    options=spec.options,
                )
            )
            for materialized_brick in self.registry.materialized_bricks
        )

    def _make_processor_with_brick(
        self,
        materialized_brick_id,
        brick_instance_id: BrickInstanceId,
    ) -> tuple[AssemblyState, ProjectRegistryBrickInstantiator]:
        state = AssemblyState.empty()
        processor = AssemblyGeometryProcessor(state)
        processor.initialize_assembly_part(_MAIN_ASSEMBLY_PART_ID)
        instantiator = ProjectRegistryBrickInstantiator(self.registry)
        instance = instantiator.instantiate(materialized_brick_id, brick_instance_id)
        processor.register_brick(instance)
        processor.place_brick(
            brick_instance_id,
            AbsolutePlacement(_MAIN_ASSEMBLY_PART_ID, NullTransformation()),
        )
        return state, instantiator

    def _make_connected_state(
        self,
        spec: RenderConnectionSpec,
    ) -> tuple[AssemblyState, ProjectRegistryBrickInstantiator]:
        state, processor, instantiator = self._make_pair_processor(spec)
        processor.place_brick(
            _MOVING_INSTANCE_ID,
            ConnectedPlacement(
                moving_connection_name=spec.moving.connection_name,
                reference=BrickConnectionReference(
                    _BASE_INSTANCE_ID,
                    spec.base.connection_name,
                ),
                rotation=spec.rotation,
            ),
        )
        return state, instantiator

    def _make_enacted_state(
        self,
        spec: RenderEnactmentSpec,
    ) -> tuple[AssemblyState, ProjectRegistryBrickInstantiator]:
        state, processor, instantiator = self._make_pair_processor(spec)
        processor.place_brick(
            _MOVING_INSTANCE_ID,
            EnactedConnectedPlacement(
                enactment_id=_ENACTMENT_ID,
                moving_connection_name=spec.moving.connection_name,
                reference=BrickConnectionReference(
                    _BASE_INSTANCE_ID,
                    spec.base.connection_name,
                ),
                rotation=spec.rotation,
            ),
        )
        for _ in range(spec.step_index):
            processor.continue_enactment(_ENACTMENT_ID)

        return state, instantiator

    def _make_pair_processor(
        self,
        spec: RenderConnectionSpec | RenderEnactmentSpec,
    ) -> tuple[
        AssemblyState,
        AssemblyGeometryProcessor,
        ProjectRegistryBrickInstantiator,
    ]:
        state = AssemblyState.empty()
        processor = AssemblyGeometryProcessor(state)
        processor.initialize_assembly_part(_MAIN_ASSEMBLY_PART_ID)
        instantiator = ProjectRegistryBrickInstantiator(self.registry)

        base = instantiator.instantiate(
            spec.base.materialized_brick_id,
            _BASE_INSTANCE_ID,
        )
        moving = instantiator.instantiate(
            spec.moving.materialized_brick_id,
            _MOVING_INSTANCE_ID,
        )
        processor.register_brick(base)
        processor.register_brick(moving)
        processor.place_brick(
            _BASE_INSTANCE_ID,
            AbsolutePlacement(_MAIN_ASSEMBLY_PART_ID, NullTransformation()),
        )
        return state, processor, instantiator

    def _build_scene(
        self,
        state: AssemblyState,
        instantiator: ProjectRegistryBrickInstantiator,
        options: ApplicationRenderOptions,
    ) -> RenderScene:
        return AssemblyRenderSceneBuilder().build_scene(
            state,
            AssemblyRenderSceneSpec(
                background=options.background,
                render_references=instantiator.get_render_references(),
            ),
        )

    def _render_scene_to_file(
        self,
        scene: RenderScene,
        options: ApplicationRenderOptions,
        output_file: Path,
    ) -> RenderFileResult:
        request = self._build_request(scene, options)
        result = self._renderer_instance().render(request)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_bytes(result.image)
        return RenderFileResult(
            output_file=output_file,
            mime_type=result.mime_type,
            pixel_size=result.pixel_size,
            physical_size=result.physical_size,
            resolution=result.resolution,
        )

    def _build_request(
        self,
        scene: RenderScene,
        options: ApplicationRenderOptions,
    ) -> RenderRequest:
        return ProjectRenderRequestBuilder(
            ProjectScenePresetFactory(ProjectScenePresetResolver(self.registry))
        ).build_request(
            ProjectRenderRequestSpec(
                scene=scene,
                scene_preset=ProjectScenePresetSpec(
                    scene_preset_id=options.scene_preset_id,
                    camera_preset_id=options.camera_preset_id,
                    lighting_preset_id=options.lighting_preset_id,
                ),
                output=options.output,
                framing=options.framing,
            )
        )

    def _renderer_instance(self) -> Renderer:
        if self._renderer is None:
            self._renderer = self._renderer_factory(self.project_dir, self.registry)

        return self._renderer


def _make_default_renderer(project_dir: Path, registry: ProjectRegistry) -> Renderer:
    material_library = ProjectRenderMaterialLibraryBuilder(registry).build_library()

    from bricklib.rendering.backends.trimesh_pyrender import TrimeshPyrenderRenderer

    return TrimeshPyrenderRenderer(
        model_base_path=project_dir,
        material_library=material_library,
    )
