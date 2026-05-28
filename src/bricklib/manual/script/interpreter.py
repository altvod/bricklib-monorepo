from __future__ import annotations

import dataclasses

from bricklib.manual.processor import ManualStepProcessor
from bricklib.manual.rendering.renderer import StepOutputRenderer
from bricklib.manual.rendering.request import StepOutputRenderRequest
from bricklib.manual.requests import FinalizeStepRequest, InitializeStepRequest
from bricklib.manual.script.errors import ManualScriptExecutionError
from bricklib.manual.script.model import ManualScript, ManualScriptStep
from bricklib.manual.script.results import (
    ManualScriptRunResult,
    ManualScriptStepResult,
)
from bricklib.manual.script.settings import merge_step_render_overrides


@dataclasses.dataclass(frozen=True)
class ManualScriptExecutionContext:
    """
    Mutable services available to manual script actions during interpretation.
    """

    processor: ManualStepProcessor


class ManualScriptInterpreter:
    """
    Interprets manual scripts through the manual processor and output renderer.
    """

    def __init__(
        self,
        processor: ManualStepProcessor,
        step_output_renderer: StepOutputRenderer,
    ) -> None:
        self._processor = processor
        self._step_output_renderer = step_output_renderer

    def run(self, script: ManualScript) -> ManualScriptRunResult:
        """
        Execute and render every step in a manual script.
        """
        context = ManualScriptExecutionContext(processor=self._processor)
        return ManualScriptRunResult(
            tuple(self._run_step(script, step, context) for step in script.steps)
        )

    def _run_step(
        self,
        script: ManualScript,
        step: ManualScriptStep,
        context: ManualScriptExecutionContext,
    ) -> ManualScriptStepResult:
        try:
            self._processor.initialize_step(InitializeStepRequest(step.name))
            for index, action in enumerate(step.actions):
                try:
                    action.apply(context)
                except Exception as exc:
                    raise ManualScriptExecutionError(
                        message=(
                            f"Manual script action {index} failed in step "
                            f"{step.name!r}: {exc}"
                        ),
                        step_name=step.name,
                        action_index=index,
                    ) from exc

            manual_result = self._processor.finalize_step(
                FinalizeStepRequest(step.output.to_processor_request())
            )
            image = self._step_output_renderer.render(
                StepOutputRenderRequest(
                    output=manual_result.output,
                    overrides=merge_step_render_overrides(
                        script.settings.render_overrides,
                        step.render_overrides,
                    ),
                )
            )
            return ManualScriptStepResult(
                step_name=step.name,
                manual_result=manual_result,
                image=image,
            )
        except ManualScriptExecutionError:
            raise
        except Exception as exc:
            raise ManualScriptExecutionError(
                message=f"Manual script step {step.name!r} failed: {exc}",
                step_name=step.name,
            ) from exc
