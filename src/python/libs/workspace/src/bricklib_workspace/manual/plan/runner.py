from __future__ import annotations

import dataclasses
from collections.abc import Iterator

from bricklib_core.orchestration.cancellation import raise_if_cancelled
from bricklib_manuals.plan.errors import ManualPlanExecutionError
from bricklib_manuals.plan.results import ManualPlanResult, ManualPlanStepResult
from bricklib_manuals.plan.settings import merge_step_render_overrides
from bricklib_manuals.rendering.renderer import (
    StepOutputRenderer,
)
from bricklib_manuals.rendering.request import StepOutputRenderRequest
from bricklib_manuals.requests import (
    EmphasizeBricksRequest,
    FinalizeStepRequest,
    InitializeStepRequest,
)
from bricklib_rendering.scene import RenderStyle
from bricklib_workspace.manual.plan.actions import (
    ConnectBricksAction,
    ContinueAllEnactmentsAction,
    ContinueEnactmentAction,
    EnactConnectionAction,
    MultiConnectBricksAction,
    MultiEnactConnectionAction,
    RepeatSubassemblyAction,
    RotateSubassemblyAction,
    StartSubassemblyAction,
)
from bricklib_workspace.manual.plan.model import ManualPlan, ManualPlanStep
from bricklib_workspace.manual.processor import ManualPlanProcessor


@dataclasses.dataclass(frozen=True)
class ManualPlanExecutionContext:
    """
    Mutable services available to manual plan actions during execution.
    """

    processor: ManualPlanProcessor


class ManualPlanAssembler:
    """Execute logical manual actions with no graphics dependency."""

    def __init__(self, processor: ManualPlanProcessor):
        self._processor = processor

    def iter_prepared(
        self, plan: ManualPlan
    ) -> Iterator[tuple[ManualPlanStepResult, StepOutputRenderRequest]]:
        """Execute assembly and freeze declarative outputs without a renderer."""
        for step in plan.steps:
            raise_if_cancelled()
            yield self.prepare_step(plan, step)

    def prepare_step(
        self,
        plan: ManualPlan,
        step: ManualPlanStep,
        *,
        before_action=None,
        after_action=None,
    ) -> tuple[ManualPlanStepResult, StepOutputRenderRequest]:
        """Apply one step, optionally capturing motion around each action."""
        context = ManualPlanExecutionContext(processor=self._processor)
        try:
            self._processor.initialize_step(InitializeStepRequest(step.name))
            should_emphasize_bricks = False
            has_enactment_action = False
            emphasized = []
            for index, action in enumerate(step.actions):
                try:
                    if isinstance(
                        action, (ContinueAllEnactmentsAction, ContinueEnactmentAction)
                    ):
                        has_enactment_action = True
                        self._apply_default_enactment_styles(plan, action, emphasized)
                    if before_action:
                        before_action(index, action)
                    action.apply(context)
                    if isinstance(
                        action,
                        (EnactConnectionAction, MultiEnactConnectionAction),
                    ):
                        has_enactment_action = True
                        self._apply_default_enactment_styles(plan, action, emphasized)
                    elif isinstance(
                        action,
                        (
                            StartSubassemblyAction,
                            ConnectBricksAction,
                            MultiConnectBricksAction,
                            RepeatSubassemblyAction,
                            RotateSubassemblyAction,
                        ),
                    ):
                        should_emphasize_bricks = True
                    if after_action:
                        after_action(index, action, should_emphasize_bricks)
                except Exception as exc:
                    raise ManualPlanExecutionError(
                        message=(
                            f"Manual plan action {index} failed in step "
                            f"{step.name!r}: {exc}"
                        ),
                        step_name=step.name,
                        action_index=index,
                    ) from exc

            if should_emphasize_bricks and not has_enactment_action:
                self._apply_default_brick_styles(plan)

            processor_result = self._processor.finalize_step(
                FinalizeStepRequest(step.output.to_processor_request())
            )
            render_request = StepOutputRenderRequest(
                output=processor_result.output,
                overrides=merge_step_render_overrides(
                    plan.settings.render_overrides,
                    step.render_overrides,
                ),
            )
            return (
                ManualPlanStepResult(
                    step_name=step.name,
                    processor_result=processor_result,
                    image=None,
                    tags=step.tags,
                ),
                render_request,
            )
        except ManualPlanExecutionError:
            raise
        except Exception as exc:
            raise ManualPlanExecutionError(
                message=f"Manual plan step {step.name!r} failed: {exc}",
                step_name=step.name,
            ) from exc

    def _apply_default_brick_styles(self, plan: ManualPlan) -> None:
        settings = plan.settings
        if settings.new_brick_style is None and settings.old_brick_style is None:
            return

        self._processor.emphasize_bricks(
            EmphasizeBricksRequest(
                new_brick_style=settings.new_brick_style or RenderStyle(),
                other_brick_style=settings.old_brick_style,
            )
        )

    def _apply_default_enactment_styles(
        self,
        plan: ManualPlan,
        action: (
            EnactConnectionAction
            | MultiEnactConnectionAction
            | ContinueEnactmentAction
            | ContinueAllEnactmentsAction
        ),
        emphasized,
    ) -> None:
        settings = plan.settings
        if (
            settings.enactment_base_style is None
            and settings.enactment_moving_style is None
            and settings.old_brick_style is None
        ):
            return

        active = self._processor.state.active_connection_enactments
        if isinstance(action, ContinueAllEnactmentsAction):
            emphasized.extend(active.values())
        elif action.enactment.enactment_id in active:
            emphasized.append(active[action.enactment.enactment_id])
        self._processor.emphasize_enactments(
            emphasized,
            settings.enactment_base_style or RenderStyle(),
            settings.enactment_moving_style or RenderStyle(),
            settings.old_brick_style,
        )

    def require_complete(self, plan: ManualPlan) -> None:
        """Drafts and replay prefixes may end mid-motion."""
        pending = self._processor.state.active_connection_enactments
        if pending:
            name = plan.steps[-1].name
            raise ManualPlanExecutionError(
                f"Step {name!r} ends the manual with unfinished enactments "
                f"({len(pending)}). "
                "Add continue_all_enactments() or continue_enactment() next.",
                step_name=name,
            )


class ManualPlanRunner(ManualPlanAssembler):
    """
    Runs manual plans through the manual processor and step output renderer.
    """

    def __init__(
        self,
        processor: ManualPlanProcessor,
        step_output_renderer: StepOutputRenderer,
    ) -> None:
        super().__init__(processor)
        self._step_output_renderer = step_output_renderer

    def run(self, plan: ManualPlan) -> ManualPlanResult:
        """
        Execute and render every step in a manual plan.
        """
        return ManualPlanResult(tuple(self.iter_steps(plan)))

    def iter_steps(self, plan: ManualPlan) -> Iterator[ManualPlanStepResult]:
        """
        Execute and render each manual plan step as soon as it is available.
        """
        for result, image in self.render_prepared(self.iter_prepared(plan)):
            yield dataclasses.replace(result, image=image)
        self.require_complete(plan)

    def render_prepared(self, steps):
        """Render a sequence of (metadata, request) pairs in a bounded session."""
        session = None
        try:
            for metadata, request in steps:
                raise_if_cancelled()
                try:
                    if (
                        session is None
                        and self._step_output_renderer.supports_render_session(request)
                    ):
                        session = self._step_output_renderer.begin_session(request)
                    image = (session or self._step_output_renderer).render(request)
                except Exception as exc:
                    if not isinstance(metadata, ManualPlanStepResult):
                        raise
                    name = metadata.step_name
                    raise ManualPlanExecutionError(
                        message=f"Manual plan step {name!r} failed: {exc}",
                        step_name=metadata.step_name,
                    ) from exc
                yield metadata, image
        finally:
            if session is not None:
                session.close()
