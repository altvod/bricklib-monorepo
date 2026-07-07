import dataclasses
import decimal
import shutil
import tempfile
import textwrap
import unittest
from pathlib import Path

from bricklib.application.manual import ProjectManualRuntimeFactory
from bricklib.application.videos import (
    ExportVideoDraftSpec,
    ExportVideoSpec,
    ProjectVideoBuildService,
    RenderVideoSpec,
    VideoApplicationError,
    _manual_camera_framing_plan,
    _run_manual_plan_for_animation_sources,
)
from bricklib.asset_library.model import AssetLibrary
from bricklib.geometry.primitives.quantity import Distance, DistanceUnit
from bricklib.geometry.primitives.transformation import Transformation, TranslationStep
from bricklib.geometry.primitives.vector import DistanceVector
from bricklib.ids.assembly import BrickInstanceId
from bricklib.ids.asset_library import MaterializedBrickId
from bricklib.ids.project import (
    ManualAnimationStyleId,
    ManualId,
    ProjectId,
    VideoExportProfileId,
    VideoId,
)
from bricklib.manual.animation.style import (
    CameraAnimationStyle,
    CameraFramingTransitionMode,
    CameraFramingTransitionStyle,
    ManualAnimationStyle,
    ManualCameraFramingMode,
    ManualCameraFramingStyle,
)
from bricklib.manual.output import (
    AssemblyObjectSnapshot,
    ManualPlanProcessorStepResult,
    SubassemblyStepOutput,
)
from bricklib.manual.plan.model import ManualPlan, ManualPlanStep
from bricklib.manual.plan.results import ManualPlanResult, ManualPlanStepResult
from bricklib.manual.plan.runner import ManualPlanRunner
from bricklib.manual.rendering.renderer import StepOutputRenderer
from bricklib.manual.rendering.request import StepOutputRenderRequest
from bricklib.models.reference import FileModelReference
from bricklib.project.model.project import (
    Project,
    VideoDefinition,
    VideoExportProfileDefinition,
)
from bricklib.project.project_loader import ProjectLoader
from bricklib.rendering.composition.model import RasterImage
from bricklib.rendering.framing import ResolvedOrthographicCameraFrame
from bricklib.rendering.output import ImageSize
from bricklib.videos.manual_rendering import (
    ManualAnimatedActionFrameSource,
    ManualAnimatedBrickTransform,
)
from bricklib.videos.model import ManualAnimationClip
from bricklib.videos.resolution import ProjectVideoResolver, ResolvedManualAnimationClip
from bricklib.videos.timeline import (
    ManualActionTimelineEvent,
    ManualAnimationActionKind,
)


class ApplicationVideoTest(unittest.TestCase):
    def test_renders_configured_composition_video_to_image_sequence_manifest(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            project_dir = Path(temporary_directory)
            registry = _make_video_project(project_dir)

            result = ProjectVideoBuildService(project_dir, registry).render_video(
                RenderVideoSpec(
                    video_id=VideoId("guide"),
                    export_profile_id=VideoExportProfileId("frames"),
                    output_path=project_dir / "out",
                )
            )

            self.assertEqual(result.video_id, VideoId("guide"))
            self.assertEqual(result.output_path, project_dir / "out")
            self.assertEqual(result.frame_count, 1)
            self.assertEqual(result.container, "image-sequence")
            self.assertEqual(result.codec, "manifest")
            self.assertTrue((project_dir / "out" / "manifest.yaml").exists())

    def test_rejects_image_sequence_draft_as_single_file_export(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            project_dir = Path(temporary_directory)
            registry = _make_video_project(project_dir)
            content = (project_dir / "videos" / "guide.yaml").read_text(
                encoding="utf-8"
            )

            with self.assertRaisesRegex(VideoApplicationError, "single-file"):
                ProjectVideoBuildService(project_dir, registry).export_video_draft(
                    ExportVideoDraftSpec(
                        video_id=VideoId("guide"),
                        content=content,
                        export_profile_id=VideoExportProfileId("frames"),
                    )
                )

    def test_rejects_image_sequence_saved_video_as_single_file_export(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            project_dir = Path(temporary_directory)
            registry = _make_video_project(project_dir)

            with self.assertRaisesRegex(VideoApplicationError, "single-file"):
                ProjectVideoBuildService(project_dir, registry).export_video(
                    ExportVideoSpec(
                        video_id=VideoId("guide"),
                        export_profile_id=VideoExportProfileId("frames"),
                        output_directory=project_dir / "operation",
                    )
                )

    def test_rejects_frames_directory_without_keep_frames(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            project_dir = Path(temporary_directory)
            registry = _make_video_project(project_dir)
            frames_directory = project_dir / "user-frames"
            frames_directory.mkdir()
            sentinel = frames_directory / "keep.txt"
            sentinel.write_text("keep me\n", encoding="utf-8")

            with self.assertRaisesRegex(VideoApplicationError, "keep_frames"):
                ProjectVideoBuildService(project_dir, registry).render_video(
                    RenderVideoSpec(
                        video_id=VideoId("guide"),
                        export_profile_id=VideoExportProfileId("frames"),
                        output_path=project_dir / "out",
                        frames_directory=frames_directory,
                    )
                )

            self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep me\n")

    def test_house_video_enactment_final_sources_are_timed_after_motion(self) -> None:
        project_dir = Path("projects/at-sets/project")
        registry = ProjectLoader().load_project(project_dir)
        resolved = ProjectVideoResolver(project_dir, registry).resolve_video(
            VideoId("set-001-house-video")
        )
        clip = resolved.clips[0]
        self.assertIsInstance(clip, ResolvedManualAnimationClip)
        assert isinstance(clip, ResolvedManualAnimationClip)
        runtime = ProjectManualRuntimeFactory(
            project_dir,
            registry,
            manual_style_id=clip.manual_style_id,
        ).build_runtime()
        renderer = NullStepOutputRenderer()
        runtime = dataclasses.replace(
            runtime,
            runner=ManualPlanRunner(runtime.processor, renderer),
            step_output_renderer=renderer,
        )

        _, action_sources, animated_actions = _run_manual_plan_for_animation_sources(
            clip,
            runtime,
        )

        start_events = [
            event
            for event in clip.events
            if isinstance(event, ManualActionTimelineEvent)
            and event.kind == ManualAnimationActionKind.ENACTMENT_START
        ]
        continuation = _manual_action_event(clip, "step-6", 0)
        continuation_sources = [
            source
            for source in action_sources
            if source.step_name == "step-6" and source.action_index == 0
        ]
        continuation_animation = [
            source
            for source in animated_actions
            if source.step_name == "step-6" and source.action_index == 0
        ][0]

        self.assertTrue(start_events)
        self.assertTrue(all(event.duration_seconds == 0.0 for event in start_events))
        self.assertEqual(
            [source.offset_seconds for source in continuation_sources],
            [
                continuation.offset_seconds,
                continuation.offset_seconds + continuation.duration_seconds,
            ],
        )
        self.assertEqual(
            continuation_animation.offset_seconds,
            continuation.offset_seconds,
        )
        self.assertEqual(
            continuation_animation.duration_seconds,
            continuation.duration_seconds,
        )

    def test_manual_clip_step_range_replays_prior_steps_without_rendering_them(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            project_dir = Path(temporary_directory) / "example" / "project"
            source = Path(__file__).resolve().parents[1] / "example"
            target = Path(temporary_directory) / "example"

            shutil.copytree(source, target)
            (project_dir / "videos").mkdir(exist_ok=True)
            (project_dir / "manuals" / "range-replay.bams").write_text(
                textwrap.dedent(
                    """
                    id = $$range-replay

                    setup = step {
                        block = allocate($$brick-01-default)
                    }

                    visible = step {
                        subassembly = new_subassembly(setup.block)
                    }
                    """
                ).strip()
                + "\n",
                encoding="utf-8",
            )
            (project_dir / "videos" / "range-replay.yaml").write_text(
                textwrap.dedent(
                    """
                    id: range-replay
                    clips:
                      - type: manual
                        manual: range-replay
                        step_range:
                          from: 2
                          to: 2
                    """
                ).strip()
                + "\n",
                encoding="utf-8",
            )
            registry = ProjectLoader().load_project(project_dir)
            resolved = ProjectVideoResolver(project_dir, registry).resolve_video(
                VideoId("range-replay")
            )
            clip = resolved.clips[0]
            self.assertIsInstance(clip, ResolvedManualAnimationClip)
            assert isinstance(clip, ResolvedManualAnimationClip)
            renderer = RecordingNullStepOutputRenderer()
            runtime = ProjectManualRuntimeFactory(project_dir, registry).build_runtime()
            runtime = dataclasses.replace(
                runtime,
                runner=ManualPlanRunner(runtime.processor, renderer),
                step_output_renderer=renderer,
            )

            plan_result, action_sources, _ = _run_manual_plan_for_animation_sources(
                clip,
                runtime,
            )

        self.assertEqual([step.name for step in clip.steps], ["visible"])
        self.assertEqual(
            [result.step_name for result in plan_result.steps],
            [
                "setup",
                "visible",
            ],
        )
        self.assertEqual(renderer.render_count, 1)
        self.assertEqual(
            [source.step_name for source in action_sources],
            ["visible"],
        )

    def test_key_step_camera_framing_uses_lane_final_step_without_explicit_key(
        self,
    ) -> None:
        steps = (
            ManualPlanStep("first"),
            ManualPlanStep("last"),
        )
        first = _subassembly_output("main", "first")
        last = _subassembly_output("main", "last")

        plan = _manual_camera_framing_plan(
            _resolved_manual_clip(steps, _key_step_style()),
            _plan_result(
                {
                    "first": first,
                    "last": last,
                }
            ),
            (),
        )

        self.assertEqual(
            plan.objects_by_step_subassembly[("first", "main")],
            last.objects,
        )
        self.assertEqual(
            plan.objects_by_step_subassembly[("last", "main")],
            last.objects,
        )

    def test_key_step_camera_framing_keeps_subassembly_lanes_separate(self) -> None:
        steps = (
            ManualPlanStep("a1", tags=("key_step",)),
            ManualPlanStep("b1"),
            ManualPlanStep("a2"),
            ManualPlanStep("b2"),
        )
        a1 = _subassembly_output("alpha", "a1")
        b1 = _subassembly_output("beta", "b1")
        a2 = _subassembly_output("alpha", "a2")
        b2 = _subassembly_output("beta", "b2")

        plan = _manual_camera_framing_plan(
            _resolved_manual_clip(steps, _key_step_style()),
            _plan_result({"a1": a1, "b1": b1, "a2": a2, "b2": b2}),
            (),
        )

        self.assertEqual(
            plan.objects_by_step_subassembly[("a1", "alpha")],
            a1.objects,
        )
        self.assertEqual(
            plan.objects_by_step_subassembly[("a2", "alpha")],
            a2.objects,
        )
        self.assertEqual(
            plan.objects_by_step_subassembly[("b1", "beta")],
            b2.objects,
        )
        self.assertEqual(
            plan.objects_by_step_subassembly[("b2", "beta")],
            b2.objects,
        )

    def test_camera_motion_extents_are_scoped_to_action_subassembly(self) -> None:
        steps = (
            ManualPlanStep("a1"),
            ManualPlanStep("b1"),
            ManualPlanStep("a2"),
            ManualPlanStep("b2"),
        )
        a2 = _subassembly_output("alpha", "a2")
        b2 = _subassembly_output("beta", "b2")
        action = _animated_action_source("b1", "beta")

        plan = _manual_camera_framing_plan(
            _resolved_manual_clip(steps, _key_step_style()),
            _plan_result(
                {
                    "a1": _subassembly_output("alpha", "a1"),
                    "b1": _subassembly_output("beta", "b1"),
                    "a2": a2,
                    "b2": b2,
                }
            ),
            (action,),
        )

        self.assertEqual(
            plan.objects_by_step_subassembly[("a1", "alpha")],
            a2.objects,
        )
        self.assertEqual(
            len(plan.objects_by_step_subassembly[("b1", "beta")]),
            len(b2.objects) + 2,
        )

    def test_linear_camera_framing_builds_transition_segments(self) -> None:
        steps = (
            ManualPlanStep("first", tags=("key_step",)),
            ManualPlanStep("last", tags=("key_step",)),
        )
        first = _subassembly_output("main", "first")
        last = _subassembly_output("main", "last")
        renderer = RecordingCameraFrameRenderer(
            {
                "first": _camera_frame(10),
                "last": _camera_frame(20),
            }
        )

        plan = _manual_camera_framing_plan(
            _resolved_manual_clip(
                steps,
                _key_step_style(linear=True),
                events=(
                    _manual_event("first", 0.0),
                    _manual_event("last", 5.0),
                ),
            ),
            _plan_result({"first": first, "last": last}),
            (),
            renderer,
            {"first": None, "last": None},
        )

        self.assertEqual(len(plan.transition_segments), 1)
        segment = plan.transition_segments[0]
        self.assertEqual(segment.subassembly_name, "main")
        self.assertEqual(segment.start_seconds, 4.5)
        self.assertEqual(segment.end_seconds, 6.5)
        self.assertEqual(segment.from_frame.xmag, 10)
        self.assertEqual(segment.to_frame.xmag, 20)
        self.assertEqual(len(renderer.requests), 2)


def _key_step_style(linear: bool = False) -> ManualAnimationStyle:
    transition = (
        CameraFramingTransitionStyle(
            mode=CameraFramingTransitionMode.LINEAR,
            duration_seconds=2.0,
            lead_seconds=0.5,
        )
        if linear
        else CameraFramingTransitionStyle()
    )
    return ManualAnimationStyle(
        id=ManualAnimationStyleId("motion"),
        camera=CameraAnimationStyle(
            framing=ManualCameraFramingStyle(
                mode=ManualCameraFramingMode.KEY_STEP,
                key_tags=("key_step",),
                transition=transition,
            )
        ),
    )


def _resolved_manual_clip(
    steps: tuple[ManualPlanStep, ...],
    style: ManualAnimationStyle,
    events=(),
) -> ResolvedManualAnimationClip:
    return ResolvedManualAnimationClip(
        source=ManualAnimationClip(manual_id=ManualId("manual")),
        manual_id=ManualId("manual"),
        plan=ManualPlan(steps),
        steps=steps,
        animation_style=style,
        manual_style_id=None,
        events=events,
        layers=(),
        duration_seconds=1.0,
    )


def _plan_result(outputs_by_step: dict[str, SubassemblyStepOutput]) -> ManualPlanResult:
    return ManualPlanResult(
        tuple(
            ManualPlanStepResult(
                step_name=step_name,
                processor_result=ManualPlanProcessorStepResult(step_name, output),
            )
            for step_name, output in outputs_by_step.items()
        )
    )


def _subassembly_output(
    subassembly_name: str,
    brick_id: str,
) -> SubassemblyStepOutput:
    return SubassemblyStepOutput(
        subassembly_name=subassembly_name,
        objects=(
            AssemblyObjectSnapshot(
                brick_instance_id=BrickInstanceId(brick_id),
                materialized_brick_id=MaterializedBrickId("brick"),
                model=FileModelReference("brick.obj"),
                transform=Transformation(()),
            ),
        ),
    )


def _animated_action_source(
    step_name: str,
    subassembly_name: str,
) -> ManualAnimatedActionFrameSource:
    moving_id = BrickInstanceId("moving")
    return ManualAnimatedActionFrameSource(
        step_name=step_name,
        action_index=0,
        offset_seconds=0.0,
        duration_seconds=1.0,
        output=SubassemblyStepOutput(
            subassembly_name=subassembly_name,
            objects=(
                AssemblyObjectSnapshot(
                    brick_instance_id=moving_id,
                    materialized_brick_id=MaterializedBrickId("brick"),
                    model=FileModelReference("brick.obj"),
                    transform=Transformation(
                        (
                            TranslationStep(
                                DistanceVector(_mm("0"), _mm("0"), _mm("10"))
                            ),
                        )
                    ),
                ),
            ),
        ),
        final_transforms=(
            ManualAnimatedBrickTransform(
                brick_instance_id=moving_id,
                final_transform=Transformation(()),
            ),
        ),
        remaining_steps=(
            TranslationStep(DistanceVector(_mm("0"), _mm("0"), _mm("-10"))),
        ),
        consumed_step_count=1,
    )


def _manual_event(step_name: str, offset_seconds: float) -> ManualActionTimelineEvent:
    return ManualActionTimelineEvent(
        offset_seconds=offset_seconds,
        duration_seconds=1.0,
        step_name=step_name,
        step_tags=(),
        kind=ManualAnimationActionKind.HOLD,
    )


def _camera_frame(xmag: float) -> ResolvedOrthographicCameraFrame:
    return ResolvedOrthographicCameraFrame(
        eye=(0, -100, 50),
        target=(0, 0, 0),
        up=(0, 0, 1),
        xmag=xmag,
        ymag=8,
        znear=0.01,
        zfar=1000,
    )


class RecordingCameraFrameRenderer(StepOutputRenderer):
    def __init__(self, frames_by_brick_id: dict[str, ResolvedOrthographicCameraFrame]):
        self.frames_by_brick_id = dict(frames_by_brick_id)
        self.requests: list[StepOutputRenderRequest] = []

    def render(self, request: StepOutputRenderRequest) -> RasterImage | None:
        return None

    def resolve_camera_frame(
        self,
        request: StepOutputRenderRequest,
    ) -> ResolvedOrthographicCameraFrame | None:
        self.requests.append(request)
        if not isinstance(request.output, SubassemblyStepOutput):
            return None
        brick_id = request.output.objects[0].brick_instance_id.value
        return self.frames_by_brick_id[brick_id]


class NullStepOutputRenderer(StepOutputRenderer):
    def render(self, request: StepOutputRenderRequest) -> RasterImage | None:
        return RasterImage(
            image=b"x",
            mime_type="image/png",
            pixel_size=ImageSize(1, 1),
        )


class RecordingNullStepOutputRenderer(NullStepOutputRenderer):
    def __init__(self) -> None:
        self.render_count = 0

    def render(self, request: StepOutputRenderRequest) -> RasterImage | None:
        self.render_count += 1
        return super().render(request)


def _manual_action_event(
    clip: ResolvedManualAnimationClip,
    step_name: str,
    action_index: int,
) -> ManualActionTimelineEvent:
    for event in clip.events:
        if (
            isinstance(event, ManualActionTimelineEvent)
            and event.step_name == step_name
            and event.action_index == action_index
        ):
            return event
    raise AssertionError(f"Missing manual action event {step_name}:{action_index}")


def _mm(value: str) -> Distance:
    return Distance(decimal.Decimal(value), DistanceUnit.MILLIMETERS)


def _make_video_project(project_dir: Path) -> Project:
    (project_dir / "video-export-profiles").mkdir()
    (project_dir / "videos").mkdir()
    (project_dir / "video-export-profiles" / "frames.yaml").write_text(
        textwrap.dedent(
            """
            id: frames
            frame_size:
              type: fixed
              width_px: 96
              height_px: 54
            frame_rate: 1
            container: image-sequence
            codec: manifest
            """
        ).strip()
        + "\n",
        encoding="utf-8",
    )
    (project_dir / "videos" / "guide.yaml").write_text(
        textwrap.dedent(
            """
            id: guide
            clips:
              - type: composition
                duration_seconds: 1
                layers:
                  - type: text
                    text: Build
            """
        ).strip()
        + "\n",
        encoding="utf-8",
    )
    return Project(
        id=ProjectId("video-test"),
        asset_library=AssetLibrary(
            connection_primitives=(),
            connection_ports=(),
            brick_geometries=(),
            materials=(),
            materialized_bricks=(),
            camera_presets=(),
            lighting_presets=(),
            variable_definitions=(),
        ),
        library_references=(),
        asset_libraries=(),
        video_export_profiles=(
            VideoExportProfileDefinition(
                id=VideoExportProfileId("frames"),
                path=Path("video-export-profiles") / "frames.yaml",
            ),
        ),
        videos=(
            VideoDefinition(
                id=VideoId("guide"),
                path=Path("videos") / "guide.yaml",
            ),
        ),
    )


if __name__ == "__main__":
    unittest.main()
