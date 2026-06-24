import tempfile
import unittest
from pathlib import Path

from bricklib.geometry.primitives.transformation import IdentityStep
from bricklib.ids.assembly import BrickInstanceId
from bricklib.ids.asset_library import MaterializedBrickId
from bricklib.manual.buffer import BufferedBrickItem
from bricklib.manual.compilation.compiler import (
    ManualCompilationRequest,
    ManualCompiler,
    step_output_kind,
)
from bricklib.manual.compilation.filesystem import FileSystemCompiledManualStore
from bricklib.manual.compilation.model import (
    DEFAULT_MANUAL_MANIFEST_FILENAME,
    CompiledManualBuildInfo,
    StepOutputKind,
)
from bricklib.manual.compilation.store import (
    LoadCompiledManualManifestRequest,
)
from bricklib.manual.output import (
    AssemblyObjectSnapshot,
    BufferStepOutput,
    ComplexStepOutput,
    CountedBrickTypeBufferView,
    HorizontalBufferLayout,
    ManualPlanProcessorStepResult,
    NoStepOutput,
    SubassemblyRepetitionStepOutput,
    SubassemblyStepOutput,
)
from bricklib.manual.plan.results import ManualPlanStepResult
from bricklib.models.reference import FileModelReference
from bricklib.rendering.composition.model import RasterImage
from bricklib.rendering.output import ImageSize


class ManualCompilerTest(unittest.TestCase):
    def test_compiles_source_and_streams_step_images_to_store(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = FileSystemCompiledManualStore(Path(directory))
            plan_runner = FakeStreamingPlanRunner(
                (
                    ManualPlanStepResult(
                        step_name="parts",
                        processor_result=ManualPlanProcessorStepResult(
                            step_name="parts",
                            output=BufferStepOutput(
                                items=(
                                    BufferedBrickItem(MaterializedBrickId("block"), 1),
                                ),
                                view=CountedBrickTypeBufferView(
                                    HorizontalBufferLayout()
                                ),
                            ),
                        ),
                        image=RasterImage(
                            image=b"parts",
                            mime_type="image/png",
                            pixel_size=ImageSize(100, 80),
                        ),
                        tags=("full_page",),
                    ),
                    ManualPlanStepResult(
                        step_name="hidden",
                        processor_result=ManualPlanProcessorStepResult(
                            step_name="hidden",
                            output=NoStepOutput(),
                        ),
                        image=None,
                    ),
                )
            )

            compiler = ManualCompiler(plan_runner=plan_runner, store=store)

            result = compiler.compile_source(
                ManualCompilationRequest(
                    source="""
                    id = $$compiler-test

                    step {
                        block = allocate($$brick-01-default)
                    }

                    step {
                        assert_exhausted()
                    }
                    """,
                    build_info=CompiledManualBuildInfo(source_name="manual.bams"),
                )
            )

            self.assertIs(plan_runner.plan, result.plan)
            self.assertEqual(result.manifest.build_info.source_name, "manual.bams")
            self.assertEqual(
                result.manifest.steps[0].output_kind,
                StepOutputKind.BUFFER,
            )
            self.assertEqual(
                result.manifest.steps[0].image.path,
                "images/0001-parts.png",
            )
            self.assertEqual(result.manifest.steps[0].tags, ("full_page",))
            self.assertEqual(
                result.manifest.steps[1].output_kind,
                StepOutputKind.NO_OUTPUT,
            )
            self.assertFalse(result.manifest.steps[1].visible)
            self.assertIsNone(result.manifest.steps[1].image)
            self.assertEqual(
                (Path(directory) / "images" / "0001-parts.png").read_bytes(),
                b"parts",
            )
            self.assertEqual(
                store.load_manifest(LoadCompiledManualManifestRequest()),
                result.manifest,
            )

    def test_aborts_store_session_when_step_stream_fails(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = FileSystemCompiledManualStore(Path(directory))
            plan_runner = FailingStreamingPlanRunner()

            with self.assertRaises(RuntimeError):
                ManualCompiler(plan_runner=plan_runner, store=store).compile_source(
                    ManualCompilationRequest(
                        source="""
                        id = $$compiler-test

                        step {
                            block = allocate($$brick-01-default)
                        }
                        """
                    )
                )

            self.assertFalse(
                (Path(directory) / DEFAULT_MANUAL_MANIFEST_FILENAME).exists()
            )
            self.assertFalse((Path(directory) / "images" / "0001-first.png").exists())

    def test_maps_step_output_types_to_compiled_kinds(self) -> None:
        snapshot = AssemblyObjectSnapshot(
            brick_instance_id=BrickInstanceId("block-1"),
            materialized_brick_id=MaterializedBrickId("block"),
            model=FileModelReference("block.3mf"),
            transform=IdentityStep(),
        )

        self.assertEqual(step_output_kind(NoStepOutput()), StepOutputKind.NO_OUTPUT)
        self.assertEqual(
            step_output_kind(SubassemblyStepOutput("main", (snapshot,))),
            StepOutputKind.SUBASSEMBLY,
        )
        self.assertEqual(
            step_output_kind(
                SubassemblyRepetitionStepOutput(
                    subassembly_name="main",
                    source_objects=(snapshot,),
                    copy_objects=(snapshot,),
                    copy_count=1,
                )
            ),
            StepOutputKind.SUBASSEMBLY_REPETITION,
        )
        self.assertEqual(
            step_output_kind(
                BufferStepOutput(
                    items=(BufferedBrickItem(MaterializedBrickId("block"), 1),),
                    view=CountedBrickTypeBufferView(HorizontalBufferLayout()),
                )
            ),
            StepOutputKind.BUFFER,
        )
        self.assertEqual(
            step_output_kind(
                ComplexStepOutput(
                    connection=SubassemblyStepOutput("main", (snapshot,)),
                    buffer=BufferStepOutput(
                        items=(BufferedBrickItem(MaterializedBrickId("block"), 1),),
                        view=CountedBrickTypeBufferView(HorizontalBufferLayout()),
                    ),
                )
            ),
            StepOutputKind.COMPLEX,
        )


class FakeStreamingPlanRunner:
    """
    Manual plan runner test double that streams prepared step results.
    """

    def __init__(self, steps: tuple[ManualPlanStepResult, ...]) -> None:
        self.steps = steps
        self.plan = None

    def iter_steps(self, plan):
        """
        Record the plan and yield prepared step results.
        """
        self.plan = plan
        yield from self.steps


class FailingStreamingPlanRunner:
    """
    Manual plan runner test double that fails after one streamed result.
    """

    def iter_steps(self, plan):
        """
        Yield one step result and then fail.
        """
        del plan
        yield ManualPlanStepResult(
            step_name="first",
            processor_result=ManualPlanProcessorStepResult(
                step_name="first",
                output=BufferStepOutput(
                    items=(BufferedBrickItem(MaterializedBrickId("block"), 1),),
                    view=CountedBrickTypeBufferView(HorizontalBufferLayout()),
                ),
            ),
            image=RasterImage(
                image=b"first",
                mime_type="image/png",
                pixel_size=ImageSize(100, 80),
            ),
        )
        raise RuntimeError("stream failed")


if __name__ == "__main__":
    unittest.main()
