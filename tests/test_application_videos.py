import dataclasses
import decimal
import shutil
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest.mock import patch

from bricklib_application.manual import ProjectManualRuntimeFactory
from bricklib_application.video_manual_rendering import (
    adapt_step_output_render_config_for_video,
)
from bricklib_application.videos import (
    ExportVideoDraftSpec,
    ExportVideoSpec,
    ProjectManualAnimationFramePreRendererFactory,
    ProjectVideoBuildService,
    RenderVideoFrameRangeSpec,
    RenderVideoSpec,
    VideoApplicationError,
    _frame_files_from_directory,
    _manual_camera_framing_plan,
    _manual_clip_frame_selection,
    _ManualClipFrameSelection,
    _run_manual_plan_for_animation_sources,
)
from bricklib_assets.asset_library.model import AssetLibrary
from bricklib_core.geometry.primitives.quantity import Distance, DistanceUnit
from bricklib_core.geometry.primitives.transformation import (
    Transformation,
    TranslationStep,
)
from bricklib_core.geometry.primitives.vector import DistanceVector
from bricklib_core.ids.assembly import BrickInstanceId
from bricklib_core.ids.asset_library import MaterializedBrickId
from bricklib_core.ids.project import (
    ManualAnimationStyleId,
    ManualId,
    ManualStyleId,
    ProjectId,
    VideoExportProfileId,
    VideoId,
)
from bricklib_core.models.reference import FileModelReference
from bricklib_core.orchestration.cancellation import (
    CancellationToken,
    TaskCancelledError,
    task_cancellation_context,
)
from bricklib_manuals.animation.style import (
    CameraAnimationStyle,
    CameraFramingTransitionMode,
    CameraFramingTransitionStyle,
    ManualAnimationStyle,
    ManualCameraFramingMode,
    ManualCameraFramingStyle,
)
from bricklib_manuals.output import (
    AssemblyObjectSnapshot,
    ManualPlanProcessorStepResult,
    SubassemblyStepOutput,
)
from bricklib_manuals.plan.errors import ManualPlanExecutionError
from bricklib_manuals.plan.results import ManualPlanResult, ManualPlanStepResult
from bricklib_manuals.rendering.config import FramedTilesBufferPresentationConfig
from bricklib_manuals.rendering.renderer import StepOutputRenderer
from bricklib_manuals.rendering.request import StepOutputRenderRequest
from bricklib_rendering.composition.model import RasterImage
from bricklib_rendering.framing import ResolvedOrthographicCameraFrame
from bricklib_rendering.output import ImageSize, PixelRenderOutput
from bricklib_video.frames import FrameTimelineEvent, VideoFramePlan
from bricklib_video.manual_rendering import (
    ManualAnimatedActionFrameSource,
    ManualAnimatedBrickTransform,
    sample_manual_animated_action_output,
)
from bricklib_video.model import ManualAnimationClip
from bricklib_video.progress import VideoProgress, VideoProgressReporter
from bricklib_video.timeline import (
    ManualActionTimelineEvent,
    ManualAnimationActionKind,
)
from bricklib_workspace.manual.animation.resolution import (
    ManualAnimationTimelineRequest,
    ManualAnimationTimelineResolver,
)
from bricklib_workspace.manual.plan.model import ManualPlan, ManualPlanStep
from bricklib_workspace.manual.plan.runner import ManualPlanRunner
from bricklib_workspace.project.model.project import (
    Project,
    VideoDefinition,
    VideoExportProfileDefinition,
)
from bricklib_workspace.project.project_loader import ProjectLoader
from bricklib_workspace.videos.resolution import (
    ProjectVideoResolver,
    ResolvedManualAnimationClip,
)


class ApplicationVideoTest(unittest.TestCase):
    def test_video_manual_config_resizes_only_main_assembly_output(self) -> None:
        project_dir = Path("projects/at-sets/project")
        registry = ProjectLoader().load_project(project_dir)
        source = (
            ProjectManualRuntimeFactory(
                project_dir,
                registry,
                manual_style_id=ManualStyleId("default-manual"),
            )
            .build_runtime_config()
            .render_config
        )

        video_output = PixelRenderOutput(ImageSize(width_px=1920, height_px=1080))
        adapted = adapt_step_output_render_config_for_video(
            source,
            video_output,
        )

        self.assertEqual(adapted.subassembly.output, video_output)
        self.assertIs(adapted.buffer, source.buffer)
        self.assertIs(adapted.complex_buffer, source.complex_buffer)
        self.assertIs(
            adapted.subassembly_repetition,
            source.subassembly_repetition,
        )
        self.assertIs(
            adapted.complex_subassembly_repetition,
            source.complex_subassembly_repetition,
        )
        self.assertIs(adapted.complex, source.complex)
        self.assertIs(adapted.default_style, source.default_style)

        self.assertEqual(
            adapted.buffer.presentation.count_label.style.font_size_px,
            42,
        )
        assert adapted.complex_buffer is not None
        complex_presentation = adapted.complex_buffer.presentation
        assert isinstance(
            complex_presentation,
            FramedTilesBufferPresentationConfig,
        )
        self.assertEqual(
            complex_presentation.count_label.style.font_size_px,
            35,
        )
        self.assertEqual(
            complex_presentation.tile.frame.corners.size_px,
            30,
        )
        self.assertEqual(
            complex_presentation.tile.frame.border.thickness_px,
            2,
        )
        assert adapted.complex_buffer.tile_output is not None
        self.assertEqual(
            adapted.complex_buffer.tile_output.resolve().pixel_size,
            ImageSize(width_px=200, height_px=200),
        )
        assert complex_presentation.collage_output is not None
        self.assertEqual(
            complex_presentation.collage_output.resolve().pixel_size,
            ImageSize(width_px=1200, height_px=800),
        )

    def test_manual_frame_selection_replays_only_required_prefix(self) -> None:
        steps = tuple(ManualPlanStep(f"step-{index}") for index in range(1, 5))
        clip = _resolved_manual_clip(
            steps,
            ManualAnimationStyle(ManualAnimationStyleId("style")),
        )
        event = ManualActionTimelineEvent(
            offset_seconds=1.0,
            duration_seconds=1.0,
            step_name="step-2",
            step_tags=(),
            kind=ManualAnimationActionKind.HOLD,
        )
        selection = _manual_clip_frame_selection(
            0,
            clip,
            (
                VideoFramePlan(
                    frame_index=0,
                    time_seconds=1.0,
                    duration_seconds=1.0,
                    active_events=(
                        FrameTimelineEvent(
                            event=event,
                            clip_index=0,
                            event_index=0,
                            clip_name=None,
                            start_seconds=1.0,
                            end_seconds=2.0,
                            progress=0.0,
                        ),
                    ),
                ),
            ),
        )

        self.assertIsNotNone(selection)
        assert selection is not None
        self.assertEqual(selection.replay_step_count, 2)
        self.assertEqual(selection.captured_step_names, ("step-1", "step-2"))

    def test_rendered_frame_validation_reports_progress_and_missing_frame(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            frames_directory = Path(temporary_directory)
            (frames_directory / "frame-000000.png").write_bytes(b"frame")
            progress = RecordingVideoProgressReporter()

            with self.assertRaisesRegex(
                VideoApplicationError,
                "Missing rendered video frame 1",
            ):
                _frame_files_from_directory(frames_directory, 2, progress)

        validation = [
            item for item in progress.updates if item.stage_id == "validate_frames"
        ]
        self.assertEqual(validation[0].stage_completed, 0)
        self.assertEqual(validation[-1].stage_completed, 1)
        self.assertEqual(validation[-1].stage_total, 2)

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

    def test_plans_and_renders_process_frame_ranges(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            project_dir = Path(temporary_directory)
            registry = _make_video_project(project_dir)
            (project_dir / "videos" / "guide.yaml").write_text(
                textwrap.dedent(
                    """
                    id: guide
                    clips:
                      - type: composition
                        duration_seconds: 4
                        layers:
                          - type: text
                            text: Build
                    """
                ).strip()
                + "\n",
                encoding="utf-8",
            )

            service = ProjectVideoBuildService(
                project_dir,
                registry,
                video_frame_range_size=2,
            )
            progress = RecordingVideoProgressReporter()
            with patch.object(
                ProjectManualAnimationFramePreRendererFactory,
                "build",
                side_effect=AssertionError("Planning initialized a renderer"),
            ):
                plan = service.plan_video_frame_ranges(
                    ExportVideoSpec(
                        video_id=VideoId("guide"),
                        export_profile_id=VideoExportProfileId("mp4"),
                        output_path=project_dir / "out",
                        progress_reporter=progress,
                    ),
                    project_dir / "frames",
                )
            for frame_range in plan.ranges:
                service.render_video_frame_range(
                    RenderVideoFrameRangeSpec(
                        video_id=VideoId("guide"),
                        export_profile_id=VideoExportProfileId("mp4"),
                        frames_directory=plan.frames_directory,
                        start_index=frame_range.start_index,
                        end_index=frame_range.end_index,
                    )
                )
            frame_names = sorted(
                path.name for path in plan.frames_directory.glob("frame-*.png")
            )

        self.assertEqual(plan.frame_count, 4)
        self.assertEqual(
            [item.stage_id for item in progress.updates],
            [
                "load_video",
                "assemble_timeline",
                "sample_timeline",
                "plan_frame_ranges",
                "plan_frame_ranges",
            ],
        )
        self.assertEqual(progress.updates[-1].overall_total, 4)
        self.assertEqual(
            [(item.start_index, item.end_index) for item in plan.ranges],
            [(0, 2), (2, 4)],
        )
        self.assertEqual(
            frame_names,
            [
                "frame-000000.png",
                "frame-000001.png",
                "frame-000002.png",
                "frame-000003.png",
            ],
        )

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

    def test_continuation_precedes_rotation_and_repetition(self):
        root = Path("examples/basic/project")
        runtime = ProjectManualRuntimeFactory(
            root, ProjectLoader().load_project(root)
        ).build_runtime()
        dsl = runtime.dsl_runner
        plan = dsl.interpreter.interpret(
            dsl.parser.parse("""
id = $$turn
start = step {
    block = allocate($$brick-01-default)
    pin = allocate($$brick-02-default)
    body = new_subassembly(block)
    enact(block@left, pin@bottom)
}
finish = step {
    continue_all_enactments()
    rotate(
        start.body,
        axis=axis(point("0 mm", "0 mm", "0 mm"), direction("0", "0", "1")),
        angle="90 deg",
    )
    copies = repeat(start.body, 1)
}
""")
        )
        style = ManualAnimationStyle(ManualAnimationStyleId("demo"))
        timeline = ManualAnimationTimelineResolver().resolve(
            ManualAnimationTimelineRequest(plan.steps, style)
        )
        continuation, rotation, repetition = [
            event
            for event in timeline.events
            if isinstance(event, ManualActionTimelineEvent)
            and event.step_name == "finish"
            and event.action_index is not None
        ]
        self.assertEqual(
            continuation.kind, ManualAnimationActionKind.ENACTMENT_CONTINUE
        )
        self.assertEqual(rotation.kind, ManualAnimationActionKind.SUBASSEMBLY_ROTATION)
        self.assertEqual(
            repetition.kind, ManualAnimationActionKind.SUBASSEMBLY_REPETITION
        )
        self.assertEqual(
            rotation.offset_seconds,
            continuation.offset_seconds + continuation.duration_seconds,
        )
        self.assertGreaterEqual(
            repetition.offset_seconds,
            rotation.offset_seconds + rotation.duration_seconds,
        )

    def test_continue_all_samples_two_paths_in_one_event(self):
        root = Path("examples/basic/project")
        runtime = ProjectManualRuntimeFactory(
            root, ProjectLoader().load_project(root)
        ).build_runtime()
        dsl = runtime.dsl_runner
        plan = dsl.interpreter.interpret(
            dsl.parser.parse("""
id = $$pins
parts = step {
    block = allocate($$brick-01-default)
    pins = allocate($$brick-02-default, 2)
}
start = step {
    body = new_subassembly(parts.block)
    enact(parts.block@left, parts.pins[0]@bottom)
    enact(parts.block@right, parts.pins[1]@bottom)
}
finish = step { continue_all_enactments() }
""")
        )
        style = ManualAnimationStyle(ManualAnimationStyleId("demo"))
        timeline = ManualAnimationTimelineResolver().resolve(
            ManualAnimationTimelineRequest(plan.steps, style)
        )
        clip = ResolvedManualAnimationClip(
            source=ManualAnimationClip(ManualId("pins")),
            manual_id=ManualId("pins"),
            plan=plan,
            steps=plan.steps,
            animation_style=style,
            manual_style_id=None,
            events=timeline.events,
            layers=(),
            duration_seconds=timeline.duration_seconds,
        )
        result, _, animations = _run_manual_plan_for_animation_sources(clip, runtime)
        (motion,) = animations
        self.assertEqual(
            motion.duration_seconds, style.connections.enacted.timing.duration_seconds
        )
        self.assertEqual(len(motion.final_transforms), 2)
        for step in result.steps[1:]:
            output = step.processor_result.output
            self.assertEqual(
                output.styles[output.objects[0].brick_instance_id],
                plan.settings.enactment_base_style,
            )
            for transform in motion.final_transforms:
                self.assertEqual(
                    output.styles[transform.brick_instance_id],
                    plan.settings.enactment_moving_style,
                )
        start = sample_manual_animated_action_output(motion, 0)
        middle = sample_manual_animated_action_output(motion, 0.5)
        end = sample_manual_animated_action_output(motion, 1)
        self.assertEqual(end.objects, result.steps[-1].processor_result.output.objects)
        for before, during, after in zip(
            start.objects[1:], middle.objects[1:], end.objects[1:], strict=True
        ):
            self.assertNotEqual(before.transform, during.transform)
            self.assertNotEqual(during.transform, after.transform)

        # A draft can stop mid-motion. A finished manual cannot.
        runtime = ProjectManualRuntimeFactory(
            root, ProjectLoader().load_project(root)
        ).build_runtime()
        prefix = dataclasses.replace(plan, steps=plan.steps[:-1])
        list(runtime.runner.iter_prepared(prefix))
        with self.assertRaisesRegex(ManualPlanExecutionError, "unfinished enactments"):
            runtime.runner.require_complete(prefix)
        active = runtime.processor.state.active_connection_enactments
        key = next(iter(active))
        active[key] = dataclasses.replace(
            active[key], remaining_steps=active[key].remaining_steps * 2
        )
        runtime.runner.prepare_step(plan, plan.steps[-1])
        self.assertEqual(list(active), [key])
        runtime.runner.prepare_step(plan, plan.steps[-1])
        self.assertFalse(active)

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
            source = Path(__file__).resolve().parents[1] / "examples/basic"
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
            resolution_progress = RecordingVideoProgressReporter()
            resolved = ProjectVideoResolver(
                project_dir,
                registry,
                progress_reporter=resolution_progress,
            ).resolve_video(VideoId("range-replay"))
            clip = resolved.clips[0]
            self.assertIsInstance(clip, ResolvedManualAnimationClip)
            assert isinstance(clip, ResolvedManualAnimationClip)
            renderer = RecordingNullStepOutputRenderer()
            progress = RecordingVideoProgressReporter()
            runtime = ProjectManualRuntimeFactory(project_dir, registry).build_runtime()
            runtime = dataclasses.replace(
                runtime,
                runner=ManualPlanRunner(runtime.processor, renderer),
                step_output_renderer=renderer,
            )

            plan_result, action_sources, _ = _run_manual_plan_for_animation_sources(
                clip,
                runtime,
                progress_reporter=progress,
            )

            source_renderer = RecordingNullStepOutputRenderer()
            source_runtime_factory = ProjectManualRuntimeFactory(project_dir, registry)
            source_runtime_config = source_runtime_factory.build_runtime_config()
            source_runtime = source_runtime_factory.build_runtime()
            source_runtime = dataclasses.replace(
                source_runtime,
                runner=ManualPlanRunner(source_runtime.processor, source_renderer),
                step_output_renderer=source_renderer,
            )
            source_progress = RecordingVideoProgressReporter()
            frame_factory = ProjectManualAnimationFramePreRendererFactory(
                project_dir,
                registry,
            )
            with patch(
                "bricklib_application.videos.ProjectManualRuntimeFactory",
                return_value=_StubManualRuntimeFactory(
                    source_runtime_config,
                    source_runtime,
                ),
            ):
                frame_factory._compile_manual_clip(
                    0,
                    clip,
                    _ManualClipFrameSelection(
                        replay_step_count=2,
                        captured_step_names=("visible",),
                        buffer_overlay_events=(),
                    ),
                    ImageSize(96, 54),
                    progress_reporter=source_progress,
                    progress_context="frames 1-2",
                    replay_total=2,
                )

            cancelled_runtime = ProjectManualRuntimeFactory(
                project_dir,
                registry,
            ).build_runtime()
            cancellation_token = CancellationToken()
            cancellation_token.cancel()
            with (
                task_cancellation_context(cancellation_token),
                self.assertRaises(TaskCancelledError),
            ):
                _run_manual_plan_for_animation_sources(
                    clip,
                    cancelled_runtime,
                    progress_reporter=RecordingVideoProgressReporter(),
                )

        self.assertEqual([step.name for step in clip.steps], ["visible"])
        compilation = [
            item
            for item in resolution_progress.updates
            if item.stage_id == "compile_manuals"
        ]
        self.assertEqual(compilation[-1].stage_completed, 1)
        self.assertEqual(compilation[-1].stage_total, 1)
        self.assertEqual(
            [result.step_name for result in plan_result.steps],
            [
                "setup",
                "visible",
            ],
        )
        self.assertEqual(renderer.render_count, 0)
        self.assertEqual(source_renderer.render_count, 0)
        replay = [item for item in progress.updates if item.stage_id == "replay_manual"]
        self.assertEqual(replay[-1].stage_completed, 2)
        self.assertEqual(replay[-1].stage_total, 2)
        source_stage_ids = [item.stage_id for item in source_progress.updates]
        self.assertLess(
            source_stage_ids.index("initialize_range"),
            source_stage_ids.index("replay_manual"),
        )
        self.assertLess(
            source_stage_ids.index("replay_manual"),
            source_stage_ids.index("prepare_camera"),
        )
        self.assertLess(
            source_stage_ids.index("prepare_camera"),
            source_stage_ids.index("compile_manual_animation"),
        )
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


class RecordingVideoProgressReporter(VideoProgressReporter):
    """Collects video progress updates for application service tests."""

    def __init__(self) -> None:
        self.updates: list[VideoProgress] = []

    def update(self, progress: VideoProgress) -> None:
        """Retain one progress update."""
        self.updates.append(progress)


class _StubManualRuntimeFactory:
    """Returns deterministic runtime objects for progress-boundary tests."""

    def __init__(self, runtime_config, runtime) -> None:
        self._runtime_config = runtime_config
        self._runtime = runtime

    def build_runtime_config(self):
        return self._runtime_config

    def build_runtime(self):
        return self._runtime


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
    (project_dir / "video-export-profiles" / "mp4.yaml").write_text(
        textwrap.dedent(
            """
            id: mp4
            frame_size:
              type: fixed
              width_px: 96
              height_px: 54
            frame_rate: 1
            container: mp4
            codec: h264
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
            VideoExportProfileDefinition(
                id=VideoExportProfileId("mp4"),
                path=Path("video-export-profiles") / "mp4.yaml",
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
