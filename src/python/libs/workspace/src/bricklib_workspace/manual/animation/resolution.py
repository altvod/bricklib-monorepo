from __future__ import annotations

import dataclasses

from bricklib_manuals.animation.style import (
    AnimationEasing,
    ConnectionAnimationMotion,
    ManualAnimationStyle,
)
from bricklib_manuals.plan.output import (
    BufferManualStepOutputSpec,
    ComplexManualStepOutputSpec,
    SubassemblyRepetitionManualStepOutputSpec,
)
from bricklib_video.timeline import (
    BufferPopupTimelineEvent,
    CameraTransitionTimelineEvent,
    ManualActionTimelineEvent,
    ManualAnimationActionKind,
    OverlayTextTimelineEvent,
    TimelineEvent,
)
from bricklib_workspace.manual.plan.actions import (
    AllocateBrickAction,
    AllocateBricksAction,
    AssertExhaustedAction,
    ConnectBricksAction,
    ContinueAllEnactmentsAction,
    ContinueEnactmentAction,
    EmphasizeBricksAction,
    EmphasizeEnactmentAction,
    EnactConnectionAction,
    MultiConnectBricksAction,
    MultiEnactConnectionAction,
    RepeatSubassemblyAction,
    RotateSubassemblyAction,
    StartSubassemblyAction,
)
from bricklib_workspace.manual.plan.model import ManualPlanStep

DEFAULT_MANUAL_STEP_HOLD_SECONDS = 0.5


@dataclasses.dataclass(frozen=True)
class ManualAnimationTimelinePlan:
    """
    Renderer-independent timeline events for one manual animation clip.
    """

    events: tuple[TimelineEvent, ...]
    duration_seconds: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "events", tuple(self.events))
        if self.duration_seconds < 0:
            raise ValueError("Manual animation timeline duration cannot be negative")


@dataclasses.dataclass(frozen=True)
class ManualAnimationTimelineRequest:
    """
    Request to create timeline events for selected manual plan steps.
    """

    steps: tuple[ManualPlanStep, ...]
    style: ManualAnimationStyle

    def __post_init__(self) -> None:
        object.__setattr__(self, "steps", tuple(self.steps))


class ManualAnimationTimelineResolver:
    """
    Resolves manual plan steps into renderer-independent timeline events.
    """

    def resolve(
        self,
        request: ManualAnimationTimelineRequest,
    ) -> ManualAnimationTimelinePlan:
        """
        Build a relative clip timeline for selected manual plan steps.
        """
        events: list[TimelineEvent] = []
        offset = 0.0
        for step in request.steps:
            step_events, step_duration = self._step_events(
                step,
                request.style,
                offset,
            )
            events.extend(step_events)
            offset += step_duration
        return ManualAnimationTimelinePlan(
            events=tuple(events),
            duration_seconds=offset,
        )

    def _step_events(
        self,
        step: ManualPlanStep,
        style: ManualAnimationStyle,
        step_offset: float,
    ) -> tuple[tuple[TimelineEvent, ...], float]:
        step_style = _style_for_step(style, step)
        events: list[TimelineEvent] = []
        action_offset = step_offset
        step_end = step_offset
        repetition_offset: float | None = None

        for action_index, action in enumerate(step.actions):
            starts_repetition = (
                isinstance(action, RepeatSubassemblyAction)
                and repetition_offset is None
            )
            if starts_repetition:
                repetition_offset = action_offset
            kind = _action_kind(action)
            duration = _action_duration_seconds(action, step_style)
            events.append(
                ManualActionTimelineEvent(
                    offset_seconds=action_offset,
                    duration_seconds=duration,
                    step_name=step.name,
                    step_tags=step.tags,
                    kind=kind,
                    action_index=action_index,
                    easing=_action_easing(action, step_style),
                    motion=_action_motion(action, step_style),
                )
            )
            action_offset += duration
            if starts_repetition:
                action_offset += _overlay_text_duration_seconds(step_style.overlay_text)
            if isinstance(action, RotateSubassemblyAction):
                pause_seconds = step_style.subassembly_rotation.pause_seconds
                if pause_seconds > 0:
                    events.append(
                        ManualActionTimelineEvent(
                            offset_seconds=action_offset,
                            duration_seconds=pause_seconds,
                            step_name=step.name,
                            step_tags=step.tags,
                            kind=ManualAnimationActionKind.HOLD,
                            action_index=None,
                            easing=AnimationEasing.LINEAR,
                            motion=ConnectionAnimationMotion.STATIC,
                        )
                    )
                    action_offset += pause_seconds
            step_end = max(step_end, action_offset)

        if _has_buffer_output(step):
            duration = step_style.buffer_popup.animation.timing.duration_seconds * 2
            events.append(
                BufferPopupTimelineEvent(
                    offset_seconds=step_offset,
                    duration_seconds=duration,
                    step_name=step.name,
                    popup_style=step_style.buffer_popup,
                )
            )
            step_end = max(step_end, step_offset + duration)

        repetition = _repetition_handle(step)
        if repetition is not None:
            if repetition_offset is None:
                repetition_offset = action_offset
            camera_duration = step_style.camera.timing.duration_seconds
            text_duration = _overlay_text_duration_seconds(step_style.overlay_text)
            events.append(
                CameraTransitionTimelineEvent(
                    offset_seconds=repetition_offset,
                    duration_seconds=camera_duration,
                    step_name=step.name,
                    camera_style=step_style.camera,
                )
            )
            events.append(
                OverlayTextTimelineEvent(
                    offset_seconds=repetition_offset + camera_duration,
                    duration_seconds=text_duration,
                    step_name=step.name,
                    text=f"x {repetition.total_count}",
                    overlay_style=step_style.overlay_text,
                )
            )
            step_end = max(
                step_end,
                repetition_offset + camera_duration + text_duration,
            )

        if step_end == step_offset:
            events.append(
                ManualActionTimelineEvent(
                    offset_seconds=step_offset,
                    duration_seconds=DEFAULT_MANUAL_STEP_HOLD_SECONDS,
                    step_name=step.name,
                    step_tags=step.tags,
                    kind=ManualAnimationActionKind.HOLD,
                    action_index=None,
                    easing=AnimationEasing.LINEAR,
                    motion=ConnectionAnimationMotion.STATIC,
                )
            )
            step_end = step_offset + DEFAULT_MANUAL_STEP_HOLD_SECONDS

        return tuple(events), step_end - step_offset


def _style_for_step(
    style: ManualAnimationStyle,
    step: ManualPlanStep,
) -> ManualAnimationStyle:
    result = style
    for tag in step.tags:
        override = style.tag_overrides.get(tag)
        if override is None:
            continue
        result = dataclasses.replace(
            result,
            connections=override.connections or result.connections,
            subassembly_rotation=(
                override.subassembly_rotation or result.subassembly_rotation
            ),
            buffer_popup=override.buffer_popup or result.buffer_popup,
            overlay_text=override.overlay_text or result.overlay_text,
            camera=override.camera or result.camera,
        )
    return result


def _action_kind(action) -> ManualAnimationActionKind:
    if isinstance(action, (AllocateBrickAction, AllocateBricksAction)):
        return ManualAnimationActionKind.ALLOCATION
    if isinstance(action, StartSubassemblyAction):
        return ManualAnimationActionKind.START_SUBASSEMBLY
    if isinstance(action, (ConnectBricksAction, MultiConnectBricksAction)):
        return ManualAnimationActionKind.DIRECT_CONNECTION
    if isinstance(action, (EnactConnectionAction, MultiEnactConnectionAction)):
        return ManualAnimationActionKind.ENACTMENT_START
    if isinstance(action, (ContinueAllEnactmentsAction, ContinueEnactmentAction)):
        return ManualAnimationActionKind.ENACTMENT_CONTINUE
    if isinstance(action, (EmphasizeBricksAction, EmphasizeEnactmentAction)):
        return ManualAnimationActionKind.EMPHASIS
    if isinstance(action, RepeatSubassemblyAction):
        return ManualAnimationActionKind.SUBASSEMBLY_REPETITION
    if isinstance(action, RotateSubassemblyAction):
        return ManualAnimationActionKind.SUBASSEMBLY_ROTATION
    if isinstance(action, AssertExhaustedAction):
        return ManualAnimationActionKind.ASSERTION
    return ManualAnimationActionKind.HOLD


def _action_duration_seconds(action, style: ManualAnimationStyle) -> float:
    if isinstance(action, (ConnectBricksAction, MultiConnectBricksAction)):
        return style.connections.direct.timing.duration_seconds
    if isinstance(action, (EnactConnectionAction, MultiEnactConnectionAction)):
        return 0.0
    if isinstance(action, (ContinueAllEnactmentsAction, ContinueEnactmentAction)):
        return style.connections.enacted.timing.duration_seconds * action.step_count
    if isinstance(action, RepeatSubassemblyAction):
        return style.camera.timing.duration_seconds
    if isinstance(action, RotateSubassemblyAction):
        return style.subassembly_rotation.timing.duration_seconds
    return 0.0


def _action_easing(action, style: ManualAnimationStyle) -> AnimationEasing:
    if isinstance(action, (ConnectBricksAction, MultiConnectBricksAction)):
        return style.connections.direct.timing.easing
    if isinstance(
        action,
        (
            EnactConnectionAction,
            MultiEnactConnectionAction,
            ContinueAllEnactmentsAction,
            ContinueEnactmentAction,
        ),
    ):
        return style.connections.enacted.timing.easing
    if isinstance(action, RepeatSubassemblyAction):
        return style.camera.timing.easing
    if isinstance(action, RotateSubassemblyAction):
        return style.subassembly_rotation.timing.easing
    return AnimationEasing.LINEAR


def _action_motion(action, style: ManualAnimationStyle) -> ConnectionAnimationMotion:
    if isinstance(action, (ConnectBricksAction, MultiConnectBricksAction)):
        return style.connections.direct.motion
    if isinstance(
        action,
        (
            EnactConnectionAction,
            MultiEnactConnectionAction,
            ContinueAllEnactmentsAction,
            ContinueEnactmentAction,
        ),
    ):
        return style.connections.enacted.motion
    if isinstance(action, RotateSubassemblyAction):
        return style.subassembly_rotation.motion
    return ConnectionAnimationMotion.STATIC


def _has_buffer_output(step: ManualPlanStep) -> bool:
    output = step.output
    if isinstance(output, BufferManualStepOutputSpec):
        return True
    return isinstance(output, ComplexManualStepOutputSpec) and output.buffer is not None


def _repetition_handle(step: ManualPlanStep):
    for action in step.actions:
        if isinstance(action, RepeatSubassemblyAction):
            return action.repetition

    output = step.output
    if isinstance(output, SubassemblyRepetitionManualStepOutputSpec):
        return output.repetition
    if (
        isinstance(output, ComplexManualStepOutputSpec)
        and output.repetition is not None
    ):
        return output.repetition.repetition
    return None


def _overlay_text_duration_seconds(style) -> float:
    return style.animation.timing.duration_seconds * 2 + style.duration_seconds
