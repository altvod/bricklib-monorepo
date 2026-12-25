import decimal
import unittest
from pathlib import Path

from bricklib_application.manual import ProjectManualRuntimeFactory
from bricklib_assembly.state import AssemblyState
from bricklib_core.colors.model import RgbaColor
from bricklib_core.geometry.primitives.quantity import Distance, DistanceUnit
from bricklib_core.geometry.primitives.transformation import (
    Transformation,
    TranslationStep,
)
from bricklib_core.geometry.primitives.vector import DistanceVector
from bricklib_core.ids.assembly import BrickInstanceId
from bricklib_core.ids.asset_library import MaterialId, MaterializedBrickId
from bricklib_manuals.handles import BrickHandle
from bricklib_manuals.output import (
    CountedBrickTypeBufferView,
    ManualPlanProcessorStepResult,
    NoStepOutput,
)
from bricklib_manuals.plan.errors import ManualPlanExecutionError
from bricklib_manuals.plan.output import ManualStepOutputSpec
from bricklib_manuals.plan.settings import ManualPlanSettings
from bricklib_manuals.rendering.config import (
    BufferTileScaleMode,
    CollageBufferPresentationConfig,
    CountLabelMode,
    SubassemblyOutputRenderOverrides,
)
from bricklib_manuals.rendering.renderer import (
    StepOutputRenderer,
    StepOutputRenderSession,
)
from bricklib_manuals.rendering.request import (
    StepOutputRenderOverrides,
    StepOutputRenderRequest,
)
from bricklib_manuals.requests import (
    AllocateBrickRequest,
    FinalizeStepRequest,
    InitializeStepRequest,
    NoStepOutputRequest,
)
from bricklib_rendering.composition.composer import ImageComposer
from bricklib_rendering.composition.model import (
    CollageContentFitMode,
    ImageCollageRequest,
    ImageCompositionRequest,
    ImageCompositionResult,
    RasterImage,
)
from bricklib_rendering.materialization import MultiRenderMaterial, SingleRenderMaterial
from bricklib_rendering.output import ImageSize, PixelRenderOutput
from bricklib_rendering.renderer import Renderer
from bricklib_rendering.result import RenderResult
from bricklib_rendering.scene import RenderRequest
from bricklib_workspace.converters.asset_library_to_manual_rendering import (
    AssetLibraryStepRenderAssetResolver,
)
from bricklib_workspace.manual.plan.actions import (
    AllocateBrickAction,
    ManualStepAction,
)
from bricklib_workspace.manual.plan.model import ManualPlan, ManualPlanStep
from bricklib_workspace.manual.plan.runner import (
    ManualPlanExecutionContext,
    ManualPlanRunner,
)
from bricklib_workspace.project.project_loader import ProjectLoader


class ManualPlanModelTest(unittest.TestCase):
    def test_base_classes_are_abstract(self) -> None:
        for base_type in (ManualStepAction, ManualStepOutputSpec):
            with self.subTest(base_type=base_type.__name__):
                with self.assertRaises(TypeError):
                    base_type()

    def test_plan_validates_and_freezes_step_sequences(self) -> None:
        block = MaterializedBrickId("block")
        brick = BrickHandle(block, BrickInstanceId("block-1"))
        step = ManualPlanStep(
            name="prepare",
            actions=[AllocateBrickAction(brick)],
            tags=["full_page"],
        )
        plan = ManualPlan(steps=[step])

        self.assertEqual(plan.steps, (step,))
        self.assertEqual(step.actions[0].brick, brick)
        self.assertEqual(step.tags, ("full_page",))

        with self.assertRaises(ValueError):
            ManualPlanStep(name="")
        with self.assertRaises(ValueError):
            ManualPlan(steps=[])


class ManualPlanRunnerTest(unittest.TestCase):
    def test_runs_actions_finalizes_output_and_renders_step(self) -> None:
        block_id = MaterializedBrickId("block")
        brick = BrickHandle(block_id, BrickInstanceId("block-1"))
        processor = FakeManualPlanProcessor()
        output_renderer = FakeStepOutputRenderer()
        script_background = RgbaColor(0.1, 0.2, 0.3)
        step_output = PixelRenderOutput(ImageSize(40, 30))
        plan = ManualPlan(
            settings=ManualPlanSettings(
                render_overrides=StepOutputRenderOverrides(
                    subassembly=SubassemblyOutputRenderOverrides(
                        background=script_background
                    )
                )
            ),
            steps=(
                ManualPlanStep(
                    name="prepare",
                    actions=(AllocateBrickAction(brick),),
                    render_overrides=StepOutputRenderOverrides(
                        subassembly=SubassemblyOutputRenderOverrides(output=step_output)
                    ),
                    tags=("important",),
                ),
            ),
        )

        result = ManualPlanRunner(processor, output_renderer).run(plan)

        self.assertEqual(
            processor.calls,
            [
                InitializeStepRequest("prepare"),
                AllocateBrickRequest(brick),
                FinalizeStepRequest(NoStepOutputRequest()),
            ],
        )
        self.assertEqual(result.steps[0].step_name, "prepare")
        self.assertEqual(result.steps[0].tags, ("important",))
        self.assertEqual(result.steps[0].image.image, b"manual-step")
        self.assertEqual(len(output_renderer.requests), 1)
        self.assertEqual(
            output_renderer.requests[0].overrides.subassembly.background,
            script_background,
        )
        self.assertEqual(
            output_renderer.requests[0].overrides.subassembly.output,
            step_output,
        )

    def test_iter_steps_streams_steps_without_collecting_full_result(self) -> None:
        first = BrickHandle(MaterializedBrickId("first"), BrickInstanceId("first-1"))
        second = BrickHandle(MaterializedBrickId("second"), BrickInstanceId("second-1"))
        processor = FakeManualPlanProcessor()
        output_renderer = FakeStepOutputRenderer()
        plan = ManualPlan(
            steps=(
                ManualPlanStep(
                    name="first",
                    actions=(AllocateBrickAction(first),),
                ),
                ManualPlanStep(
                    name="second",
                    actions=(AllocateBrickAction(second),),
                ),
            )
        )

        iterator = ManualPlanRunner(processor, output_renderer).iter_steps(plan)
        first_result = next(iterator)

        self.assertEqual(first_result.step_name, "first")
        self.assertEqual(
            processor.calls,
            [
                InitializeStepRequest("first"),
                AllocateBrickRequest(first),
                FinalizeStepRequest(NoStepOutputRequest()),
            ],
        )

        second_result = next(iterator)

        self.assertEqual(second_result.step_name, "second")
        self.assertEqual(processor.calls[3], InitializeStepRequest("second"))
        with self.assertRaises(StopIteration):
            next(iterator)

    def test_reuses_render_session_across_steps(self) -> None:
        processor = FakeManualPlanProcessor()
        output_renderer = SessionCapableStepOutputRenderer()
        plan = ManualPlan(
            steps=(
                ManualPlanStep(name="first"),
                ManualPlanStep(name="second"),
            )
        )

        result = ManualPlanRunner(processor, output_renderer).run(plan)

        self.assertEqual([step.step_name for step in result.steps], ["first", "second"])
        self.assertEqual(len(output_renderer.begin_requests), 1)
        self.assertEqual(output_renderer.requests, [])
        self.assertEqual(len(output_renderer.sessions), 1)
        self.assertEqual(len(output_renderer.sessions[0].requests), 2)
        self.assertTrue(output_renderer.sessions[0].closed)

    def test_closes_render_session_when_later_step_fails(self) -> None:
        processor = FakeManualPlanProcessor()
        output_renderer = SessionCapableStepOutputRenderer()
        plan = ManualPlan(
            steps=(
                ManualPlanStep(name="first"),
                ManualPlanStep(name="broken", actions=(FailingAction(),)),
            )
        )

        with self.assertRaises(ManualPlanExecutionError):
            ManualPlanRunner(processor, output_renderer).run(plan)

        self.assertEqual(len(output_renderer.sessions), 1)
        self.assertTrue(output_renderer.sessions[0].closed)

    def test_wraps_action_errors_with_step_and_action_context(self) -> None:
        processor = FakeManualPlanProcessor()
        output_renderer = FakeStepOutputRenderer()
        plan = ManualPlan(
            steps=(ManualPlanStep(name="broken", actions=(FailingAction(),)),)
        )

        with self.assertRaises(ManualPlanExecutionError) as error:
            ManualPlanRunner(processor, output_renderer).run(plan)

        self.assertEqual(error.exception.step_name, "broken")
        self.assertEqual(error.exception.action_index, 0)


class ProjectManualRuntimeTest(unittest.TestCase):
    def test_resolves_step_render_assets_from_project_registry(self) -> None:
        project_path = (
            Path(__file__).resolve().parents[1] / "examples/basic" / "project"
        )
        registry = ProjectLoader().load_project(str(project_path))

        block_asset = AssetLibraryStepRenderAssetResolver(
            registry.asset_library
        ).resolve_asset(MaterializedBrickId("brick-01-default"))
        two_color_asset = AssetLibraryStepRenderAssetResolver(
            registry.asset_library
        ).resolve_asset(MaterializedBrickId("brick-03-two-color"))

        self.assertEqual(
            block_asset.model.filename,
            "../asset-library/bricks/block.3mf",
        )
        self.assertEqual(
            block_asset.materialization,
            SingleRenderMaterial(MaterialId("example-material")),
        )
        self.assertIsInstance(two_color_asset.materialization, MultiRenderMaterial)

    def test_builds_project_backed_manual_runtime(self) -> None:
        project_path = (
            Path(__file__).resolve().parents[1] / "examples/basic" / "project"
        )
        registry = ProjectLoader().load_project(str(project_path))
        renderer = FakeRenderer()
        composer = FakeImageComposer()

        runtime = ProjectManualRuntimeFactory(
            project_dir=project_path,
            registry=registry,
            renderer_factory=lambda _project_dir, _registry: renderer,
            image_composer_factory=lambda: composer,
        ).build_runtime()

        self.assertIsNotNone(runtime.runner)
        self.assertIsNotNone(runtime.dsl_runner)
        self.assertIsNotNone(runtime.processor)
        self.assertIsNotNone(runtime.step_output_renderer)
        config = runtime.step_output_renderer._config
        self.assertEqual(
            config.buffer.presentation.collage_output.resolve().pixel_size,
            config.subassembly.output.resolve().pixel_size,
        )
        self.assertIsInstance(
            config.buffer.presentation,
            CollageBufferPresentationConfig,
        )
        self.assertIsNotNone(config.complex_buffer)
        self.assertIsInstance(
            config.complex_buffer.presentation,
            CollageBufferPresentationConfig,
        )
        self.assertIsNotNone(config.complex_subassembly_repetition)
        self.assertIsNone(config.buffer.tile_output)
        self.assertEqual(
            config.buffer.tile_scale_mode,
            BufferTileScaleMode.SAME_SCALE_STEP,
        )
        self.assertEqual(
            config.buffer.presentation.collage_content_fit,
            CollageContentFitMode.SHRINK_TO_FIT,
        )
        buffer_view = runtime.dsl_runner.interpreter.settings.default_buffer_view
        self.assertIsInstance(buffer_view, CountedBrickTypeBufferView)
        complex_buffer_view = (
            runtime.dsl_runner.interpreter.settings.complex_buffer_view
        )
        self.assertIsInstance(complex_buffer_view, CountedBrickTypeBufferView)
        self.assertEqual(
            config.buffer.presentation.count_label.mode,
            CountLabelMode.ONLY_MULTIPLE,
        )

    def test_project_backed_manual_runtime_compiles_dsl_with_project_variables(
        self,
    ) -> None:
        project_path = (
            Path(__file__).resolve().parents[1] / "examples/basic" / "project"
        )
        registry = ProjectLoader().load_project(str(project_path))
        runtime = ProjectManualRuntimeFactory(
            project_dir=project_path,
            registry=registry,
            renderer_factory=lambda _project_dir, _registry: FakeRenderer(),
            image_composer_factory=FakeImageComposer,
        ).build_runtime()

        compilation = runtime.dsl_runner.compile_source(
            """
            id = $$runtime-test

            step {
                block = allocate($$brick-01-default)
                subassembly = new_subassembly(
                    block,
                    translate(dx="[block_size]", dy="0", dz="0"),
                )
            }
            """
        )

        self.assertEqual(
            compilation.plan.steps[0].actions[1].transform,
            Transformation(
                (
                    TranslationStep(
                        DistanceVector(
                            Distance(decimal.Decimal("20"), DistanceUnit.MILLIMETERS),
                            Distance(decimal.Decimal("0"), DistanceUnit.MILLIMETERS),
                            Distance(decimal.Decimal("0"), DistanceUnit.MILLIMETERS),
                        )
                    ),
                )
            ),
        )


class FakeManualPlanProcessor:
    """
    Manual plan processor test double that records request DTOs.
    """

    def __init__(self) -> None:
        self.calls = []
        self.state = AssemblyState.empty()
        self.current_step_name = None

    def initialize_step(self, request: InitializeStepRequest) -> None:
        """
        Record step initialization.
        """
        self.calls.append(request)
        self.current_step_name = request.step_name

    def allocate_brick(self, request: AllocateBrickRequest) -> None:
        """
        Record brick allocation.
        """
        self.calls.append(request)

    def finalize_step(
        self,
        request: FinalizeStepRequest,
    ) -> ManualPlanProcessorStepResult:
        """
        Record finalization and produce a no-output step result.
        """
        self.calls.append(request)
        return ManualPlanProcessorStepResult(
            step_name=self.current_step_name,
            output=NoStepOutput(),
        )


class FakeStepOutputRenderer(StepOutputRenderer):
    """
    Step output renderer test double that records render requests.
    """

    def __init__(self) -> None:
        self.requests: list[StepOutputRenderRequest] = []

    def render(self, request: StepOutputRenderRequest) -> RasterImage | None:
        """
        Record the render request and return fake image bytes.
        """
        self.requests.append(request)
        return RasterImage(
            image=b"manual-step",
            mime_type="image/png",
            pixel_size=ImageSize(10, 10),
        )


class SessionCapableStepOutputRenderer(FakeStepOutputRenderer):
    """
    Step output renderer test double with a stateful session.
    """

    def __init__(self) -> None:
        super().__init__()
        self.begin_requests: list[StepOutputRenderRequest] = []
        self.sessions: list[FakeStepOutputRenderSession] = []

    def supports_render_session(self, request: StepOutputRenderRequest) -> bool:
        """
        Claim session support for every request so the runner path is exercised.
        """
        del request
        return True

    def begin_session(
        self,
        request: StepOutputRenderRequest,
    ) -> StepOutputRenderSession:
        """
        Record the initial request and return a fake render session.
        """
        self.begin_requests.append(request)
        session = FakeStepOutputRenderSession()
        self.sessions.append(session)
        return session


class FakeStepOutputRenderSession(StepOutputRenderSession):
    """
    Stateful manual step-output render session test double.
    """

    def __init__(self) -> None:
        self.requests: list[StepOutputRenderRequest] = []
        self.closed = False

    def render(self, request: StepOutputRenderRequest) -> RasterImage | None:
        """
        Record a session render request and return fake image bytes.
        """
        self.requests.append(request)
        return RasterImage(
            image=f"manual-session-{len(self.requests)}".encode(),
            mime_type="image/png",
            pixel_size=ImageSize(10, 10),
        )

    def close(self) -> None:
        """
        Record session closure.
        """
        self.closed = True


class FailingAction(ManualStepAction):
    """
    Manual action test double that always fails.
    """

    def apply(self, context: ManualPlanExecutionContext) -> None:
        """
        Raise a deterministic failure.
        """
        raise ValueError("boom")


class FakeRenderer(Renderer):
    """
    Renderer test double for runtime construction tests.
    """

    def render(self, request: RenderRequest) -> RenderResult:
        """
        Return fake image bytes.
        """
        resolved_output = request.output.resolve()
        return RenderResult(
            image=b"render",
            mime_type="image/png",
            pixel_size=resolved_output.pixel_size,
        )


class FakeImageComposer(ImageComposer):
    """
    Image composer test double for runtime construction tests.
    """

    def compose(
        self,
        request: ImageCompositionRequest,
    ) -> ImageCompositionResult:
        """
        Return fake composed image bytes.
        """
        return ImageCompositionResult(
            image=b"compose",
            mime_type="image/png",
            pixel_size=request.canvas.size,
        )

    def compose_collage(
        self,
        request: ImageCollageRequest,
    ) -> ImageCompositionResult:
        """
        Return fake collage image bytes.
        """
        return ImageCompositionResult(
            image=b"collage",
            mime_type="image/png",
            pixel_size=ImageSize(10, 10),
        )
