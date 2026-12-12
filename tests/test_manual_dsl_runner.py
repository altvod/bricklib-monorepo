import unittest

from bricklib_core.ids.assembly import BrickInstanceId
from bricklib_core.ids.asset_library import MaterializedBrickId
from bricklib_manuals.handles import BrickHandle
from bricklib_manuals.output import ManualPlanProcessorStepResult, NoStepOutput
from bricklib_manuals.plan.results import ManualPlanResult, ManualPlanStepResult
from bricklib_workspace.manual.interpreter.runner import ManualDslRunner
from bricklib_workspace.manual.plan.actions import AllocateBrickAction


class ManualDslRunnerTest(unittest.TestCase):
    def test_compiles_source_to_plan(self) -> None:
        runner = ManualDslRunner(RecordingManualPlanRunner())

        compilation = runner.compile_source(
            """
            id = $$runner-test

            step {
                block = allocate($$brick-01-default)
            }
            """
        )

        block = BrickHandle(
            MaterializedBrickId("brick-01-default"),
            BrickInstanceId("block-1"),
        )
        self.assertEqual(len(compilation.document.steps), 1)
        self.assertEqual(
            compilation.plan.steps[0].actions,
            (AllocateBrickAction(block),),
        )

    def test_runs_compiled_plan(self) -> None:
        plan_runner = RecordingManualPlanRunner()
        runner = ManualDslRunner(plan_runner)

        result = runner.run_source(
            """
            id = $$runner-test

            step {
                block = allocate($$brick-01-default)
            }
            """
        )

        self.assertIs(plan_runner.plan, result.plan)
        self.assertEqual(result.result.steps[0].step_name, "recorded")


class RecordingManualPlanRunner:
    """
    Manual plan runner test double that records the executed plan.
    """

    def __init__(self) -> None:
        self.plan = None

    def run(self, plan) -> ManualPlanResult:
        """
        Record the plan and return a deterministic result.
        """
        self.plan = plan
        return ManualPlanResult(
            (
                ManualPlanStepResult(
                    step_name="recorded",
                    processor_result=ManualPlanProcessorStepResult(
                        step_name="recorded",
                        output=NoStepOutput(),
                    ),
                ),
            )
        )


if __name__ == "__main__":
    unittest.main()
