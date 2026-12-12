from __future__ import annotations

import dataclasses
from collections.abc import Iterator

from bricklib_manuals.plan.errors import ManualPlanExecutionError
from bricklib_manuals.plan.results import ManualPlanResult, ManualPlanStepResult
from bricklib_manuals.plan.settings import merge_step_render_overrides
from bricklib_manuals.rendering.renderer import (
    StepOutputRenderer,
    StepOutputRenderSession,
)
from bricklib_manuals.rendering.request import StepOutputRenderRequest
from bricklib_manuals.requests import (
    EmphasizeBricksRequest,
    EmphasizeEnactmentRequest,
    FinalizeStepRequest,
    InitializeStepRequest,
)
from bricklib_rendering.composition.model import RasterImage
from bricklib_rendering.scene import RenderStyle
from bricklib_workspace.manual.plan.actions import (
    ConnectBricksAction,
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


class ManualPlanRunner:
    """
    Runs manual plans through the manual processor and step output renderer.
    """

    def __init__(
        self,
        processor: ManualPlanProcessor,
        step_output_renderer: StepOutputRenderer,
    ) -> None:
        self._processor = processor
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
        context = ManualPlanExecutionContext(processor=self._processor)
        render_session: StepOutputRenderSession | None = None
        try:
            for step in plan.steps:
                step_result, render_session = self._run_step(
                    plan,
                    step,
                    context,
                    render_session,
                )
                yield step_result
        finally:
            if render_session is not None:
                render_session.close()

    def _run_step(
        self,
        plan: ManualPlan,
        step: ManualPlanStep,
        context: ManualPlanExecutionContext,
        render_session: StepOutputRenderSession | None = None,
    ) -> tuple[ManualPlanStepResult, StepOutputRenderSession | None]:
        try:
            self._processor.initialize_step(InitializeStepRequest(step.name))
            should_emphasize_bricks = False
            has_enactment_action = False
            for index, action in enumerate(step.actions):
                try:
                    if isinstance(action, ContinueEnactmentAction):
                        has_enactment_action = True
                        self._apply_default_enactment_styles(plan, action)
                    action.apply(context)
                    if isinstance(
                        action,
                        (EnactConnectionAction, MultiEnactConnectionAction),
                    ):
                        has_enactment_action = True
                        self._apply_default_enactment_styles(plan, action)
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
            image, render_session = self._render_step_output(
                render_request,
                render_session,
            )
            return (
                ManualPlanStepResult(
                    step_name=step.name,
                    processor_result=processor_result,
                    image=image,
                    tags=step.tags,
                ),
                render_session,
            )
        except ManualPlanExecutionError:
            raise
        except Exception as exc:
            raise ManualPlanExecutionError(
                message=f"Manual plan step {step.name!r} failed: {exc}",
                step_name=step.name,
            ) from exc

    def _render_step_output(
        self,
        request: StepOutputRenderRequest,
        render_session: StepOutputRenderSession | None,
    ) -> tuple[RasterImage | None, StepOutputRenderSession | None]:
        if render_session is None:
            if self._step_output_renderer.supports_render_session(request):
                render_session = self._step_output_renderer.begin_session(request)
            else:
                return self._step_output_renderer.render(request), None

        return render_session.render(request), render_session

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
            EnactConnectionAction | MultiEnactConnectionAction | ContinueEnactmentAction
        ),
    ) -> None:
        settings = plan.settings
        if (
            settings.enactment_base_style is None
            and settings.enactment_moving_style is None
            and settings.old_brick_style is None
        ):
            return

        self._processor.emphasize_enactment(
            EmphasizeEnactmentRequest(
                enactment=action.enactment,
                base_style=settings.enactment_base_style or RenderStyle(),
                moving_style=settings.enactment_moving_style or RenderStyle(),
                other_brick_style=settings.old_brick_style,
            )
        )
