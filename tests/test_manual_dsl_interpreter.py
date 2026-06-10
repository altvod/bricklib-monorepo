import decimal
import unittest

from bricklib.geometry.primitives.axis import Axis
from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.quantity import (
    Angle,
    AngleUnit,
    Distance,
    DistanceUnit,
    Number,
)
from bricklib.geometry.primitives.transformation import RotationStep, Transformation
from bricklib.geometry.primitives.vector import DirectionVector
from bricklib.ids.assembly import AssemblyEnactmentId, BrickInstanceId, SubassemblyId
from bricklib.ids.asset_library import BrickConnectionName, MaterializedBrickId
from bricklib.manual.dsl.parser.lark.parser import LarkManualDslParser
from bricklib.manual.handles import (
    BrickHandle,
    EnactmentHandle,
    PortReference,
    SubassemblyHandle,
)
from bricklib.manual.interpreter.errors import (
    InvalidManualDslCallError,
    InvalidManualDslValueError,
    UnknownManualDslFunctionError,
    UnknownManualDslVariableError,
)
from bricklib.manual.interpreter.interpreter import ManualDslInterpreter
from bricklib.manual.interpreter.values import ManualDslValue
from bricklib.manual.output import (
    CountedBrickTypeBufferView,
    HorizontalBufferLayout,
)
from bricklib.manual.plan.actions import (
    AllocateBrickAction,
    AllocateBricksAction,
    AssertExhaustedAction,
    ConnectBricksAction,
    ContinueEnactmentAction,
    EnactConnectionAction,
    RepeatSubassemblyAction,
    StartSubassemblyAction,
)
from bricklib.manual.plan.output import (
    BufferManualStepOutputSpec,
    SubassemblyManualStepOutputSpec,
    SubassemblyRepetitionManualStepOutputSpec,
)


class ManualDslInterpreterTest(unittest.TestCase):
    def setUp(self) -> None:
        self.parser = LarkManualDslParser()
        self.interpreter = ManualDslInterpreter()

    def test_value_base_class_is_abstract(self) -> None:
        with self.assertRaises(TypeError):
            ManualDslValue()

    def test_interprets_allocation_subassembly_enactment_and_continuation(self) -> None:
        plan = self._interpret(
            """
            step_1 = step {
                block = allocate($$brick-03-two-color)
                connector = allocate($$brick-02-default)

                subassembly_1 = new_subassembly(block)
                enactment = enact_connection(block@right, connector@bottom)

                assert_exhausted()
            }

            step {
                continue_enactment(step_1.enactment)
            }
            """
        )

        block = BrickHandle(
            MaterializedBrickId("brick-03-two-color"),
            BrickInstanceId("block"),
        )
        connector = BrickHandle(
            MaterializedBrickId("brick-02-default"),
            BrickInstanceId("connector"),
        )
        subassembly = SubassemblyHandle(SubassemblyId("subassembly_1"), "subassembly_1")
        enactment = EnactmentHandle(AssemblyEnactmentId("enactment-1"))

        self.assertEqual(len(plan.steps), 2)
        self.assertEqual(plan.steps[0].name, "step_1")
        self.assertEqual(plan.steps[1].name, "step-2")
        self.assertEqual(
            plan.steps[0].actions,
            (
                AllocateBrickAction(block),
                AllocateBrickAction(connector),
                StartSubassemblyAction(
                    subassembly=subassembly,
                    brick=block,
                    transform=Transformation(()),
                ),
                EnactConnectionAction(
                    enactment=enactment,
                    base=PortReference(block, BrickConnectionName("right")),
                    moving=PortReference(connector, BrickConnectionName("bottom")),
                ),
                AssertExhaustedAction(),
            ),
        )
        self.assertEqual(
            plan.steps[0].output,
            SubassemblyManualStepOutputSpec(subassembly),
        )
        self.assertEqual(
            plan.steps[1].actions,
            (ContinueEnactmentAction(enactment),),
        )
        self.assertEqual(
            plan.steps[1].output,
            SubassemblyManualStepOutputSpec(subassembly),
        )

    def test_interprets_previous_step_values_sequences_next_and_last(self) -> None:
        plan = self._interpret(
            """
            step {
                blocks = allocate($$brick-03-two-color, 2)
            }

            step {
                blocks = .steps[-1].blocks
                subassembly = new_subassembly(next(blocks))
                connect(.last@right, next(blocks)@left)
                assert_exhausted()
            }
            """
        )

        block_1 = BrickHandle(
            MaterializedBrickId("brick-03-two-color"),
            BrickInstanceId("blocks-1"),
        )
        block_2 = BrickHandle(
            MaterializedBrickId("brick-03-two-color"),
            BrickInstanceId("blocks-2"),
        )
        subassembly = SubassemblyHandle(SubassemblyId("subassembly"), "subassembly")

        self.assertEqual(
            plan.steps[0].actions,
            (AllocateBricksAction((block_1, block_2)),),
        )
        self.assertEqual(
            plan.steps[0].output,
            BufferManualStepOutputSpec(
                CountedBrickTypeBufferView(HorizontalBufferLayout())
            ),
        )
        self.assertEqual(
            plan.steps[1].actions,
            (
                StartSubassemblyAction(subassembly, block_1, Transformation(())),
                ConnectBricksAction(
                    base=PortReference(block_1, BrickConnectionName("right")),
                    moving=PortReference(block_2, BrickConnectionName("left")),
                ),
                AssertExhaustedAction(),
            ),
        )
        self.assertEqual(
            plan.steps[1].output,
            SubassemblyManualStepOutputSpec(subassembly),
        )

    def test_interprets_rotation_helper_for_start_transform(self) -> None:
        plan = self._interpret(
            """
            step {
                block = allocate($$brick-03-two-color)
                subassembly = new_subassembly(
                    block,
                    rotate(
                        axis=axis(
                            origin=point("0", "0", "0"),
                            direction=direction("0", "0", "1"),
                        ),
                        angle="15 deg",
                    ),
                )
            }
            """
        )

        expected_transform = Transformation(
            (
                RotationStep(
                    Axis(
                        Point(self._mm("0"), self._mm("0"), self._mm("0")),
                        DirectionVector(
                            Number(decimal.Decimal("0")),
                            Number(decimal.Decimal("0")),
                            Number(decimal.Decimal("1")),
                        ),
                    ),
                    Angle(decimal.Decimal("15"), AngleUnit.DEGREES),
                ),
            ),
        )

        self.assertEqual(
            plan.steps[0].actions[1],
            StartSubassemblyAction(
                SubassemblyHandle(SubassemblyId("subassembly"), "subassembly"),
                BrickHandle(
                    MaterializedBrickId("brick-03-two-color"),
                    BrickInstanceId("block"),
                ),
                expected_transform,
            ),
        )

    def test_step_local_variables_do_not_leak_into_later_steps(self) -> None:
        with self.assertRaises(UnknownManualDslVariableError):
            self._interpret(
                """
                step {
                    block = allocate($$brick-03-two-color)
                }

                step {
                    new_subassembly(block)
                }
                """
            )

    def test_interprets_global_alias_bindings_and_repeat_results(self) -> None:
        plan = self._interpret(
            """
            built = step {
                block = allocate($$brick-03-two-color)
                connector = allocate($$brick-02-default)
                original = new_subassembly(block)
                connect(block@right, connector@bottom)
                original {
                    block = block
                    connector = connector
                }
            }
            original = built.original

            repeated = step {
                copies = repeat(original, 2)
            }

            step {
                connect(original.block@left, repeated.copies[0].connector@top)
            }
            """
        )

        repetition_action = plan.steps[1].actions[0]
        self.assertIsInstance(repetition_action, RepeatSubassemblyAction)
        self.assertEqual(len(repetition_action.repetition.copies), 2)
        self.assertEqual(
            plan.steps[1].output,
            SubassemblyRepetitionManualStepOutputSpec(repetition_action.repetition),
        )
        connection = plan.steps[2].actions[0]
        self.assertIsInstance(connection, ConnectBricksAction)
        self.assertEqual(
            connection.moving.brick,
            repetition_action.repetition.copies[0].brick_handles[
                BrickHandle(
                    MaterializedBrickId("brick-02-default"),
                    BrickInstanceId("connector"),
                )
            ],
        )

    def test_repeat_single_copy_returns_repeatable_subassembly(self) -> None:
        plan = self._interpret(
            """
            built = step {
                block = allocate($$brick-03-two-color)
                original = new_subassembly(block)
            }
            original = built.original
            first = step { copy = repeat(original) }
            second = step { copy = repeat(first.copy) }
            """
        )

        self.assertIsInstance(plan.steps[1].actions[0], RepeatSubassemblyAction)
        self.assertIsInstance(plan.steps[2].actions[0], RepeatSubassemblyAction)

    def test_repeat_rejects_merged_subassembly_and_non_alias_global_call(self) -> None:
        with self.assertRaises(InvalidManualDslValueError):
            self._interpret(
                """
                built = step {
                    first = allocate($$brick-03-two-color)
                    second = allocate($$brick-03-two-color)
                    original = new_subassembly(first)
                    merged = new_subassembly(second)
                    connect(first@right, second@left)
                }
                step { repeat(built.merged) }
                """
            )

        with self.assertRaises(InvalidManualDslCallError):
            self._interpret(
                """
                step { block = allocate($$brick-03-two-color) }
                invalid = allocate($$brick-03-two-color)
                """
            )

        with self.assertRaises(InvalidManualDslCallError):
            self._interpret(
                """
                step {
                    block = allocate($$brick-03-two-color)
                    original = new_subassembly(block)
                    original {
                        invalid = allocate($$brick-03-two-color)
                    }
                }
                """
            )

    def test_unknown_function_raises_clear_error(self) -> None:
        with self.assertRaises(UnknownManualDslFunctionError):
            self._interpret(
                """
                step {
                    unknown_builtin()
                }
                """
            )

    def _interpret(self, source: str):
        return self.interpreter.interpret(
            self.parser.parse(f"id = $$test-manual\n{source}")
        )

    def _mm(self, value: str) -> Distance:
        return Distance(decimal.Decimal(value), DistanceUnit.MILLIMETERS)


if __name__ == "__main__":
    unittest.main()
