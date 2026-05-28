import unittest
from pathlib import Path

from bricklib.application.manual import ProjectManualRuntimeFactory
from bricklib.converters.registry_to_manual_rendering import (
    ProjectRegistryStepRenderAssetResolver,
)
from bricklib.ids.registry import MaterialId, MaterializedBrickId
from bricklib.manual.output import ManualStepResult, NoStepOutput
from bricklib.manual.rendering.config import (
    AssemblyPartOutputRenderOverrides,
)
from bricklib.manual.rendering.renderer import StepOutputRenderer
from bricklib.manual.rendering.request import (
    StepOutputRenderOverrides,
    StepOutputRenderRequest,
)
from bricklib.manual.requests import (
    AllocateBricksRequest,
    BrickAllocation,
    FinalizeStepRequest,
    InitializeStepRequest,
    NoStepOutputRequest,
    TakeBrickRequest,
)
from bricklib.manual.script.actions import (
    AllocateBricksAction,
    ManualAction,
    TakeBrickAction,
)
from bricklib.manual.script.errors import ManualScriptExecutionError
from bricklib.manual.script.interpreter import ManualScriptExecutionContext
from bricklib.manual.script.model import ManualScript, ManualScriptStep
from bricklib.manual.script.output import ManualStepOutputSpec
from bricklib.manual.script.settings import ManualScriptSettings
from bricklib.project.project_loader import ProjectLoader
from bricklib.rendering.composition.composer import ImageComposer
from bricklib.rendering.composition.model import (
    ImageCollageRequest,
    ImageCompositionRequest,
    ImageCompositionResult,
    RasterImage,
)
from bricklib.rendering.material import Color
from bricklib.rendering.materialization import MultiRenderMaterial, SingleRenderMaterial
from bricklib.rendering.output import ImageSize, PixelRenderOutput
from bricklib.rendering.renderer import Renderer
from bricklib.rendering.result import RenderResult
from bricklib.rendering.scene import RenderRequest


class ManualScriptModelTest(unittest.TestCase):
    def test_base_classes_are_abstract(self) -> None:
        for base_type in (ManualAction, ManualStepOutputSpec):
            with self.subTest(base_type=base_type.__name__):
                with self.assertRaises(TypeError):
                    base_type()

    def test_script_validates_and_freezes_step_sequences(self) -> None:
        step = ManualScriptStep(
            name="prepare",
            actions=[
                AllocateBricksAction([BrickAllocation(MaterializedBrickId("a"), 1)])
            ],
        )
        script = ManualScript(steps=[step])

        self.assertEqual(script.steps, (step,))
        self.assertEqual(step.actions[0].allocations[0].count, 1)

        with self.assertRaises(ValueError):
            ManualScriptStep(name="")
        with self.assertRaises(ValueError):
            ManualScript(steps=[])


class ManualScriptInterpreterTest(unittest.TestCase):
    def test_runs_actions_finalizes_output_and_renders_step(self) -> None:
        block_id = MaterializedBrickId("block")
        processor = FakeManualStepProcessor()
        output_renderer = FakeStepOutputRenderer()
        script_background = Color(0.1, 0.2, 0.3)
        step_output = PixelRenderOutput(ImageSize(40, 30))
        script = ManualScript(
            settings=ManualScriptSettings(
                render_overrides=StepOutputRenderOverrides(
                    assembly_part=AssemblyPartOutputRenderOverrides(
                        background=script_background
                    )
                )
            ),
            steps=(
                ManualScriptStep(
                    name="prepare",
                    actions=(
                        AllocateBricksAction((BrickAllocation(block_id, 2),)),
                        TakeBrickAction(block_id, name="base"),
                    ),
                    render_overrides=StepOutputRenderOverrides(
                        assembly_part=AssemblyPartOutputRenderOverrides(
                            output=step_output
                        )
                    ),
                ),
            ),
        )

        result = output_renderer.interpreter(processor).run(script)

        self.assertEqual(
            processor.calls,
            [
                InitializeStepRequest("prepare"),
                AllocateBricksRequest((BrickAllocation(block_id, 2),)),
                TakeBrickRequest(block_id, name="base"),
                FinalizeStepRequest(NoStepOutputRequest()),
            ],
        )
        self.assertEqual(result.steps[0].step_name, "prepare")
        self.assertEqual(result.steps[0].image.image, b"manual-step")
        self.assertEqual(len(output_renderer.requests), 1)
        self.assertEqual(
            output_renderer.requests[0].overrides.assembly_part.background,
            script_background,
        )
        self.assertEqual(
            output_renderer.requests[0].overrides.assembly_part.output,
            step_output,
        )

    def test_wraps_action_errors_with_step_and_action_context(self) -> None:
        processor = FakeManualStepProcessor()
        output_renderer = FakeStepOutputRenderer()
        script = ManualScript(
            steps=(ManualScriptStep(name="broken", actions=(FailingAction(),)),)
        )

        with self.assertRaises(ManualScriptExecutionError) as error:
            output_renderer.interpreter(processor).run(script)

        self.assertEqual(error.exception.step_name, "broken")
        self.assertEqual(error.exception.action_index, 0)


class ProjectManualRuntimeTest(unittest.TestCase):
    def test_resolves_step_render_assets_from_project_registry(self) -> None:
        project_path = Path(__file__).resolve().parents[1] / "example"
        registry = ProjectLoader().load_project(str(project_path))

        block_asset = ProjectRegistryStepRenderAssetResolver(registry).resolve_asset(
            MaterializedBrickId("brick-01-default")
        )
        two_color_asset = ProjectRegistryStepRenderAssetResolver(
            registry
        ).resolve_asset(MaterializedBrickId("brick-03-two-color"))

        self.assertEqual(block_asset.model.filename, "bricks/block.3mf")
        self.assertEqual(
            block_asset.materialization,
            SingleRenderMaterial(MaterialId("example-material")),
        )
        self.assertIsInstance(two_color_asset.materialization, MultiRenderMaterial)

    def test_builds_project_backed_manual_runtime(self) -> None:
        project_path = Path(__file__).resolve().parents[1] / "example"
        registry = ProjectLoader().load_project(str(project_path))
        renderer = FakeRenderer()
        composer = FakeImageComposer()

        runtime = ProjectManualRuntimeFactory(
            project_dir=project_path,
            registry=registry,
            renderer_factory=lambda _project_dir, _registry: renderer,
            image_composer_factory=lambda: composer,
        ).build_runtime()

        self.assertIsNotNone(runtime.interpreter)
        self.assertIsNotNone(runtime.processor)
        self.assertIsNotNone(runtime.step_output_renderer)


class FakeManualStepProcessor:
    """
    Manual step processor test double that records request DTOs.
    """

    def __init__(self) -> None:
        self.calls = []
        self.current_step_name = None

    def initialize_step(self, request: InitializeStepRequest) -> None:
        """
        Record step initialization.
        """
        self.calls.append(request)
        self.current_step_name = request.step_name

    def allocate_bricks(self, request: AllocateBricksRequest) -> None:
        """
        Record brick allocation.
        """
        self.calls.append(request)

    def take_brick(self, request: TakeBrickRequest) -> None:
        """
        Record pending-brick selection.
        """
        self.calls.append(request)

    def finalize_step(self, request: FinalizeStepRequest) -> ManualStepResult:
        """
        Record finalization and produce a no-output step result.
        """
        self.calls.append(request)
        return ManualStepResult(
            step_name=self.current_step_name,
            output=NoStepOutput(),
        )


class FakeStepOutputRenderer(StepOutputRenderer):
    """
    Step output renderer test double that records render requests.
    """

    def __init__(self) -> None:
        self.requests: list[StepOutputRenderRequest] = []

    def interpreter(self, processor):
        """
        Build an interpreter around this fake renderer.
        """
        from bricklib.manual.script.interpreter import ManualScriptInterpreter

        return ManualScriptInterpreter(processor, self)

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


class FailingAction(ManualAction):
    """
    Manual action test double that always fails.
    """

    def apply(self, context: ManualScriptExecutionContext) -> None:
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
