from __future__ import annotations

import dataclasses
from collections.abc import Callable
from pathlib import Path

from bricklib_application.engines import create_renderer, resolve_project
from bricklib_core.colors.model import RgbaColor
from bricklib_core.ids.project import ManualStyleId
from bricklib_manuals.dsl.parser.lark.parser import LarkManualDslParser
from bricklib_manuals.plan.settings import ManualPlanSettings
from bricklib_manuals.rendering.config import (
    BufferOutputRenderConfig,
    BufferPresentationConfig,
    BufferTileScaleMode,
    CollageBufferPresentationConfig,
    StepOutputRendererConfig,
    SubassemblyOutputRenderConfig,
    SubassemblyRepetitionOutputRenderConfig,
)
from bricklib_manuals.rendering.renderer import (
    DefaultStepOutputRenderer,
    StepOutputRenderer,
)
from bricklib_rendering.composition.composer import ImageComposer
from bricklib_rendering.framing import FitCameraFraming, FrameVisibleObjects
from bricklib_rendering.output import ImageSize, PixelRenderOutput, RenderOutput
from bricklib_rendering.renderer import Renderer
from bricklib_rendering.scene import ScenePreset
from bricklib_workspace.converters.asset_library_to_assembly import (
    ProjectBrickInstantiator,
)
from bricklib_workspace.converters.asset_library_to_manual_rendering import (
    ProjectManualStyleResolver,
    ProjectManualStyleRuntimeConfig,
    ProjectStepRenderAssetResolver,
)
from bricklib_workspace.manual.interpreter.brick_references import (
    ManualBrickReferenceResolver,
)
from bricklib_workspace.manual.interpreter.interpreter import ManualDslInterpreter
from bricklib_workspace.manual.interpreter.runner import ManualDslRunner
from bricklib_workspace.manual.plan.runner import ManualPlanAssembler, ManualPlanRunner
from bricklib_workspace.manual.processor import ManualPlanProcessor
from bricklib_workspace.project.asset_resolver import ProjectAssetResolver
from bricklib_workspace.project.formula_evaluator import ProjectFormulaEvaluator
from bricklib_workspace.project.model.project import Project
from bricklib_workspace.project.render_material_library_builder import (
    ProjectRenderMaterialLibraryBuilder,
)
from bricklib_workspace.project.scene_preset_resolver import ProjectScenePresetResolver

RendererFactory = Callable[[Path, Project], Renderer]
ImageComposerFactory = Callable[[], ImageComposer]


class ManualRuntimeError(Exception):
    """
    Base class for project-backed manual runtime construction errors.
    """


class MissingManualScenePresetError(ManualRuntimeError):
    """
    Raised when a manual runtime needs a scene preset and none is configured.
    """


@dataclasses.dataclass(frozen=True)
class ManualPlanRuntime:
    """
    Project-backed runtime services for running a manual plan.
    """

    runner: ManualPlanRunner
    dsl_runner: ManualDslRunner
    processor: ManualPlanProcessor
    step_output_renderer: StepOutputRenderer


class ProjectManualRuntimeFactory:
    """
    Builds project-backed runtime services for manual plan execution.
    """

    def __init__(
        self,
        project_dir: str | Path,
        registry: Project,
        renderer_factory: RendererFactory | None = None,
        image_composer_factory: ImageComposerFactory | None = None,
        render_config: StepOutputRendererConfig | None = None,
        plan_settings: ManualPlanSettings | None = None,
        manual_style_id: ManualStyleId | None = None,
        brick_reference_resolver: ManualBrickReferenceResolver | None = None,
    ) -> None:
        self.project_dir = Path(project_dir)
        self.registry = registry
        self._renderer_factory = renderer_factory or _make_default_renderer
        self._image_composer_factory = (
            image_composer_factory or _make_default_image_composer
        )
        self._render_config = render_config
        self._plan_settings = plan_settings
        self._manual_style_id = manual_style_id
        self._brick_reference_resolver = brick_reference_resolver

    def _interpreter(self, settings: ManualPlanSettings):
        return ManualDslInterpreter(
            policies=self.registry.policies,
            formula_evaluator=ProjectFormulaEvaluator(
                list(self.registry.asset_library.variable_definitions)
            ),
            settings=settings,
            brick_reference_resolver=(
                self._brick_reference_resolver
                or ManualBrickReferenceResolver(
                    asset_resolver=ProjectAssetResolver(self.registry)
                )
            ),
        )

    def prepare_steps(self, content: str):
        """Interpret and assemble without creating a renderer or composer."""
        interpreter = self._interpreter(self.build_runtime_config().plan_settings)
        plan = interpreter.interpret(LarkManualDslParser().parse(content))
        processor = ManualPlanProcessor(ProjectBrickInstantiator(self.registry))
        return ManualPlanAssembler(processor).iter_prepared(plan)

    def build_runtime(self, *, role="export") -> ManualPlanRuntime:
        """
        Build a complete manual plan runtime.
        """
        instantiator = ProjectBrickInstantiator(self.registry)
        processor = ManualPlanProcessor(instantiator)
        runtime_config = self.build_runtime_config()
        render_config = self._render_config or runtime_config.render_config
        step_output_renderer = DefaultStepOutputRenderer(
            renderer=create_renderer(
                self._renderer_factory(self.project_dir, self.registry),
                resolve_project(self.registry, "manual", role=role),
            ),
            image_composer=self._image_composer_factory(),
            asset_resolver=ProjectStepRenderAssetResolver(self.registry),
            config=render_config,
        )
        plan_runner = ManualPlanRunner(processor, step_output_renderer)
        return ManualPlanRuntime(
            runner=plan_runner,
            dsl_runner=ManualDslRunner(
                plan_runner=plan_runner,
                parser=LarkManualDslParser(),
                interpreter=self._interpreter(runtime_config.plan_settings),
            ),
            processor=processor,
            step_output_renderer=step_output_renderer,
        )

    def build_runtime_config(self) -> ProjectManualStyleRuntimeConfig:
        """
        Resolve the manual plan and render configuration for this factory.
        """
        return self._make_runtime_config()

    def _make_runtime_config(self):
        if self._render_config is not None:
            return ProjectManualStyleRuntimeConfig(
                render_config=self._render_config,
                plan_settings=self._plan_settings or ManualPlanSettings(),
            )

        if self._manual_style_id is not None or self.registry.manual_styles:
            return ProjectManualStyleResolver(self.registry, self.project_dir).resolve(
                self._manual_style_id
            )

        return ProjectManualStyleRuntimeConfig(
            render_config=self._make_default_render_config(),
            plan_settings=ManualPlanSettings(),
        )

    def _make_default_render_config(self) -> StepOutputRendererConfig:
        scene_preset_id = self._default_scene_preset_id()
        scene_resolver = ProjectScenePresetResolver(self.registry.asset_library)
        scene_preset = scene_resolver.resolve_scene_preset(scene_preset_id)
        framing = FitCameraFraming(FrameVisibleObjects(), margin_ratio=0.12)
        subassembly_output = PixelRenderOutput(ImageSize(width_px=1200, height_px=900))
        white = RgbaColor(1.0, 1.0, 1.0, 1.0)
        environment = scene_resolver.resolve_environment(scene_preset_id, white)
        buffer_config = BufferOutputRenderConfig(
            scene_preset=scene_preset,
            tile_background=white,
            tile_framing=framing,
            environment=environment,
            tile_scale_mode=BufferTileScaleMode.SAME_SCALE_STEP,
            presentation=CollageBufferPresentationConfig(
                collage_output=subassembly_output,
                collage_background=white,
            ),
        )
        repetition_config = SubassemblyRepetitionOutputRenderConfig(
            scene_preset=scene_preset,
            tile_output=PixelRenderOutput(ImageSize(width_px=1200, height_px=900)),
            tile_background=white,
            tile_framing=framing,
            environment=environment,
            collage_background=white,
        )
        return StepOutputRendererConfig(
            subassembly=SubassemblyOutputRenderConfig(
                scene_preset=scene_preset,
                output=subassembly_output,
                background=white,
                framing=framing,
                environment=environment,
            ),
            buffer=buffer_config,
            complex_buffer=buffer_config,
            subassembly_repetition=repetition_config,
            complex_subassembly_repetition=repetition_config,
        )

    def _default_scene_preset(self) -> ScenePreset:
        return ProjectScenePresetResolver(
            self.registry.asset_library
        ).resolve_scene_preset(self._default_scene_preset_id())

    def _default_scene_preset_id(self):
        if not self.registry.asset_library.scene_presets:
            raise MissingManualScenePresetError(
                "No scene preset configured for manual rendering"
            )

        from bricklib_workspace.project.studio import operation_scene

        return operation_scene(self.registry, "manual")


def _make_default_renderer(project_dir: Path, registry: Project) -> Renderer:
    material_library = ProjectRenderMaterialLibraryBuilder(
        registry.asset_library
    ).build_library()

    from bricklib_rendering_pyrender.renderer import TrimeshPyrenderRenderer

    return TrimeshPyrenderRenderer(
        model_base_path=project_dir,
        material_library=material_library,
    )


def _make_default_image_composer() -> ImageComposer:
    from bricklib_rendering.composition.pillow import (
        PillowImageComposer,
        import_pillow_image_composer_dependencies,
    )

    return PillowImageComposer(import_pillow_image_composer_dependencies())


def resize_step_output_render_config(
    config: StepOutputRendererConfig,
    output: RenderOutput,
) -> StepOutputRendererConfig:
    """
    Return a manual render config resized to one output target.
    """
    return StepOutputRendererConfig(
        subassembly=dataclasses.replace(
            config.subassembly,
            output=output,
        ),
        buffer=dataclasses.replace(
            config.buffer,
            tile_output=_resize_optional_tile_output(
                config.buffer.tile_output,
                output,
            ),
            presentation=_resize_buffer_presentation(config.buffer, output),
        ),
        complex_buffer=(
            dataclasses.replace(
                config.complex_buffer,
                tile_output=_resize_optional_tile_output(
                    config.complex_buffer.tile_output,
                    output,
                ),
                presentation=_resize_buffer_presentation(
                    config.complex_buffer,
                    output,
                ),
            )
            if config.complex_buffer is not None
            else None
        ),
        subassembly_repetition=dataclasses.replace(
            config.subassembly_repetition,
            tile_output=_resize_defaulted_tile_output(
                config.subassembly_repetition.tile_output,
                config.subassembly.output,
                output,
            ),
            collage_output=output,
        ),
        complex_subassembly_repetition=(
            dataclasses.replace(
                config.complex_subassembly_repetition,
                tile_output=_resize_defaulted_tile_output(
                    config.complex_subassembly_repetition.tile_output,
                    config.subassembly.output,
                    output,
                ),
                collage_output=output,
            )
            if config.complex_subassembly_repetition is not None
            else None
        ),
        complex=config.complex,
        default_style=config.default_style,
    )


def _resize_optional_tile_output(
    tile_output: RenderOutput | None,
    output: RenderOutput,
) -> RenderOutput:
    return tile_output or output


def _resize_buffer_presentation(
    config: BufferOutputRenderConfig,
    output: RenderOutput,
) -> BufferPresentationConfig:
    if config.tile_output is not None and config.presentation.collage_output is None:
        return config.presentation
    return dataclasses.replace(config.presentation, collage_output=output)


def _resize_defaulted_tile_output(
    tile_output: RenderOutput,
    default_output: RenderOutput,
    output: RenderOutput,
) -> RenderOutput:
    if tile_output == default_output:
        return output
    return tile_output
