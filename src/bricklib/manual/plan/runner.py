from __future__ import annotations

import dataclasses
from collections.abc import Iterator

from bricklib.manual.plan.errors import ManualPlanExecutionError
from bricklib.manual.plan.model import ManualPlan, ManualPlanStep
from bricklib.manual.plan.results import ManualPlanResult, ManualPlanStepResult
from bricklib.manual.plan.settings import merge_step_render_overrides
from bricklib.manual.processor import ManualPlanProcessor
from bricklib.manual.rendering.renderer import StepOutputRenderer
from bricklib.manual.rendering.request import StepOutputRenderRequest
from bricklib.manual.requests import FinalizeStepRequest, InitializeStepRequest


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
        for step in plan.steps:
            yield self._run_step(plan, step, context)

    def _run_step(
        self,
        plan: ManualPlan,
        step: ManualPlanStep,
        context: ManualPlanExecutionContext,
    ) -> ManualPlanStepResult:
        try:
            self._processor.initialize_step(InitializeStepRequest(step.name))
            for index, action in enumerate(step.actions):
                try:
                    action.apply(context)
                except Exception as exc:
                    raise ManualPlanExecutionError(
                        message=(
                            f"Manual plan action {index} failed in step "
                            f"{step.name!r}: {exc}"
                        ),
                        step_name=step.name,
                        action_index=index,
                    ) from exc

            processor_result = self._processor.finalize_step(
                FinalizeStepRequest(step.output.to_processor_request())
            )
            image = self._step_output_renderer.render(
                StepOutputRenderRequest(
                    output=processor_result.output,
                    overrides=merge_step_render_overrides(
                        plan.settings.render_overrides,
                        step.render_overrides,
                    ),
                )
            )
            return ManualPlanStepResult(
                step_name=step.name,
                processor_result=processor_result,
                image=image,
            )
        except ManualPlanExecutionError:
            raise
        except Exception as exc:
            raise ManualPlanExecutionError(
                message=f"Manual plan step {step.name!r} failed: {exc}",
                step_name=step.name,
            ) from exc
