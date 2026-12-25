import decimal
import unittest

from bricklib_assembly.connection_rotation import DiscreteConnectionRotation
from bricklib_core.geometry.primitives.axis import Axis
from bricklib_core.geometry.primitives.point import Point
from bricklib_core.geometry.primitives.quantity import (
    Angle,
    AngleUnit,
    Distance,
    DistanceUnit,
    Number,
)
from bricklib_core.geometry.primitives.transformation import (
    RotationStep,
    Transformation,
    TranslationStep,
)
from bricklib_core.geometry.primitives.vector import DirectionVector, DistanceVector
from bricklib_core.ids.assembly import (
    AssemblyEnactmentId,
    BrickInstanceId,
    SubassemblyId,
)
from bricklib_core.ids.asset_library import (
    BrickConnectionName,
    ConnectionEnactmentName,
    MaterializedBrickId,
)
from bricklib_manuals.dsl.parser.lark.parser import LarkManualDslParser
from bricklib_manuals.handles import (
    BrickHandle,
    BrickHandleSequence,
    EnactmentHandle,
    PortReference,
    SubassemblyHandle,
)
from bricklib_manuals.id_generation import ManualHandleGenerator
from bricklib_manuals.interpreter.errors import (
    InvalidManualDslCallError,
    InvalidManualDslValueError,
    ManualDslInterpretationError,
    UnknownManualDslFunctionError,
    UnknownManualDslVariableError,
)
from bricklib_manuals.interpreter.values import ManualDslValue
from bricklib_manuals.output import (
    CountedBrickTypeBufferView,
)
from bricklib_manuals.plan.output import (
    BufferManualStepOutputSpec,
    ComplexManualStepOutputSpec,
    SubassemblyManualStepOutputSpec,
    SubassemblyRepetitionManualStepOutputSpec,
)
from bricklib_manuals.plan.settings import ManualPlanSettings
from bricklib_manuals.requests import ConnectionItemRequest
from bricklib_workspace.manual.interpreter.interpreter import ManualDslInterpreter
from bricklib_workspace.manual.plan.actions import (
    AllocateBrickAction,
    AllocateBricksAction,
    AssertExhaustedAction,
    ConnectBricksAction,
    ContinueEnactmentAction,
    EnactConnectionAction,
    MultiConnectBricksAction,
    MultiEnactConnectionAction,
    RepeatSubassemblyAction,
    RotateSubassemblyAction,
    StartSubassemblyAction,
)


class ManualDslInterpreterTest(unittest.TestCase):
    def setUp(self) -> None:
        self.parser = LarkManualDslParser()
        self.interpreter = ManualDslInterpreter(
            settings=ManualPlanSettings(allow_complex_step_results=True)
        )

    def test_continue_all_requires_step_and_no_arguments(self):
        for source in (
            "step { continue_all_enactments(2) }",
            "step { continue_all_enactments(count=2) }",
            "result = continue_all_enactments()\nstep { assert_exhausted() }",
        ):
            with (
                self.subTest(source=source),
                self.assertRaises(InvalidManualDslCallError),
            ):
                self._interpret(source)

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
                enactment = enact(block@right, connector@bottom)

                assert_exhausted()
            }

            step {
                continue_enactment(step_1.enactment)
            }
            """
        )

        block = BrickHandle(
            MaterializedBrickId("brick-03-two-color"),
            BrickInstanceId("block-1"),
        )
        connector = BrickHandle(
            MaterializedBrickId("brick-02-default"),
            BrickInstanceId("connector-1"),
        )
        subassembly = SubassemblyHandle(
            SubassemblyId("subassembly_1-1"),
            "subassembly_1",
        )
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
        self.assertIsInstance(plan.steps[0].output, ComplexManualStepOutputSpec)
        self.assertEqual(
            plan.steps[0].output.connection,
            SubassemblyManualStepOutputSpec(subassembly),
        )
        self.assertEqual(
            plan.steps[0].output.buffer,
            BufferManualStepOutputSpec(CountedBrickTypeBufferView()),
        )
        self.assertEqual(
            plan.steps[1].actions,
            (ContinueEnactmentAction(enactment),),
        )
        self.assertEqual(
            plan.steps[1].output,
            SubassemblyManualStepOutputSpec(subassembly),
        )

    def test_interprets_named_enactment_selector(self) -> None:
        plan = self._interpret(
            """
            step {
                block = allocate($$brick-03-two-color)
                connector = allocate($$brick-02-default)

                new_subassembly(block)
                enact(
                    block@right,
                    connector@bottom,
                    discrete_rotation(1),
                    enactment = 'slide-in',
                )
            }
            """
        )

        action = plan.steps[0].actions[-1]
        self.assertEqual(
            action,
            EnactConnectionAction(
                enactment=EnactmentHandle(AssemblyEnactmentId("enactment-1")),
                base=PortReference(
                    BrickHandle(
                        MaterializedBrickId("brick-03-two-color"),
                        BrickInstanceId("block-1"),
                    ),
                    BrickConnectionName("right"),
                ),
                moving=PortReference(
                    BrickHandle(
                        MaterializedBrickId("brick-02-default"),
                        BrickInstanceId("connector-1"),
                    ),
                    BrickConnectionName("bottom"),
                ),
                rotation=DiscreteConnectionRotation(1),
                enactment_name=ConnectionEnactmentName("slide-in"),
            ),
        )

    def test_interprets_previous_step_values_sequences_next_and_last(self) -> None:
        plan = self._interpret(
            """
            step {
                blocks = allocate($$brick-03-two-color, 2)
            }

            step {
                blocks = .steps[-1].blocks
                blocks_it = iter(blocks)
                subassembly = new_subassembly(next(blocks_it))
                connect(.last@right, next(blocks_it)@left)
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
        subassembly = SubassemblyHandle(SubassemblyId("subassembly-1"), "subassembly")

        self.assertEqual(
            plan.steps[0].actions,
            (AllocateBricksAction((block_1, block_2)),),
        )
        self.assertEqual(
            plan.steps[0].output,
            BufferManualStepOutputSpec(CountedBrickTypeBufferView()),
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

    def test_connect_result_exposes_moving_brick_property(self) -> None:
        plan = self._interpret(
            """
            step {
                block = allocate($$brick-03-two-color)
                part = allocate($$brick-02-default)
                subassembly = new_subassembly(block)
                placed = connect(block@right, part@left).moving
                connect(placed@right, allocate($$brick-02-default)@left)
            }
            """
        )

        block = BrickHandle(
            MaterializedBrickId("brick-03-two-color"),
            BrickInstanceId("block-1"),
        )
        part = BrickHandle(
            MaterializedBrickId("brick-02-default"),
            BrickInstanceId("part-1"),
        )
        auto_part = BrickHandle(
            MaterializedBrickId("brick-02-default"),
            BrickInstanceId("brick-1"),
        )

        self.assertEqual(
            plan.steps[0].actions[3],
            ConnectBricksAction(
                base=PortReference(block, BrickConnectionName("right")),
                moving=PortReference(part, BrickConnectionName("left")),
            ),
        )
        self.assertEqual(
            plan.steps[0].actions[5],
            ConnectBricksAction(
                base=PortReference(part, BrickConnectionName("right")),
                moving=PortReference(auto_part, BrickConnectionName("left")),
            ),
        )

    def test_complex_step_output_collects_all_result_features_when_enabled(
        self,
    ) -> None:
        plan = self._interpret(
            """
            step {
                block = allocate($$brick-03-two-color)
                connector = allocate($$brick-02-default)
                original = new_subassembly(block)
                connect(block@right, connector@bottom)
                repeat(original)
            }
            """
        )

        output = plan.steps[0].output
        self.assertIsInstance(output, ComplexManualStepOutputSpec)
        self.assertIsNotNone(output.connection)
        self.assertIsNotNone(output.buffer)
        self.assertIsNotNone(output.repetition)

    def test_repetition_with_subassembly_only_supplies_a_missing_base(self) -> None:
        source = """
            parts = step { block = allocate($$brick-01-default) }
            start = step { body = new_subassembly(parts.block) }
            copies = step { repeat(start.body, 2) }
        """
        for allow, enabled in ((False, True), (True, False)):
            self.interpreter = ManualDslInterpreter(
                settings=ManualPlanSettings(
                    allow_complex_step_results=allow,
                    repetition_with_subassembly=enabled,
                )
            )
            self.assertIsInstance(
                self._interpret(source).steps[-1].output,
                SubassemblyRepetitionManualStepOutputSpec,
            )

        self.interpreter = ManualDslInterpreter(
            settings=ManualPlanSettings(
                allow_complex_step_results=True,
                repetition_with_subassembly=True,
            )
        )
        plan = self._interpret(
            source
            + """
            supplies = step {
                other = allocate($$brick-01-default)
                repeat(start.body)
            }
            build = step {
                separate = new_subassembly(supplies.other)
                repeat(start.body)
            }
        """
        )
        start, copies, supplies, build = plan.steps[1:]
        self.assertEqual(len(copies.actions), 1)
        for step in (copies, supplies):
            output = step.output
            self.assertIsInstance(output, ComplexManualStepOutputSpec)
            self.assertEqual(output.connection.subassembly, start.output.subassembly)
            self.assertTrue(output.connection.to_processor_request().use_default_style)
            self.assertIsNotNone(output.repetition)
        self.assertIsNone(copies.output.buffer)
        self.assertIsNotNone(supplies.output.buffer)
        self.assertNotEqual(
            build.output.connection.subassembly, start.output.subassembly
        )
        self.assertFalse(build.output.connection.use_default_style)

    def test_complex_step_output_is_rejected_when_style_disallows_it(self) -> None:
        self.interpreter = ManualDslInterpreter(
            settings=ManualPlanSettings(allow_complex_step_results=False)
        )
        with self.assertRaisesRegex(
            ManualDslInterpretationError,
            "does not allow complex step results",
        ):
            self._interpret(
                """
                step {
                    block = allocate($$brick-03-two-color)
                    connector = allocate($$brick-02-default)
                    original = new_subassembly(block)
                    connect(block@right, connector@bottom)
                }
                """
            )

    def test_interprets_manual_step_tags(self) -> None:
        plan = self._interpret(
            """
            step {
                tag('full_page')
                tag('important')
                block = allocate($$brick-03-two-color)
            }
            """
        )

        self.assertEqual(plan.steps[0].tags, ("full_page", "important"))

    def test_tag_requires_single_string_argument(self) -> None:
        with self.assertRaises(InvalidManualDslValueError):
            self._interpret(
                """
                step {
                    tag("full_page")
                }
                """
            )

        with self.assertRaises(InvalidManualDslCallError):
            self._interpret(
                """
                step {
                    tag(name='full_page')
                }
                """
            )

        with self.assertRaises(InvalidManualDslCallError):
            self._interpret(
                """
                step {
                    saved = tag('full_page')
                }
                """
            )

    def test_duplicate_step_tags_are_rejected(self) -> None:
        with self.assertRaisesRegex(InvalidManualDslValueError, "Duplicate"):
            self._interpret(
                """
                step {
                    tag('important')
                    tag('important')
                }
                """
            )

    def test_interprets_multi_connect_block_with_local_aliases(self) -> None:
        plan = self._interpret(
            """
            step {
                base_a = allocate($$brick-03-two-color)
                base_b = allocate($$brick-03-two-color)
                moving_a = allocate($$brick-02-default)
                moving_b = allocate($$brick-02-default)
                base = new_subassembly(base_a)
                connect(base_a@top, base_b@bottom)
                moving = new_subassembly(moving_a)
                connect(moving_a@top, moving_b@bottom)
                group = multi_connect {
                    left = connect(base_a@right, moving_a@left)
                    connect(base_b@right, moving_b@left, discrete_rotation(1))
                };
                connect(group.left.moving@front, allocate($$brick-02-default)@back)
            }
            """
        )

        base_a = BrickHandle(
            MaterializedBrickId("brick-03-two-color"),
            BrickInstanceId("base_a-1"),
        )
        base_b = BrickHandle(
            MaterializedBrickId("brick-03-two-color"),
            BrickInstanceId("base_b-1"),
        )
        moving_a = BrickHandle(
            MaterializedBrickId("brick-02-default"),
            BrickInstanceId("moving_a-1"),
        )
        moving_b = BrickHandle(
            MaterializedBrickId("brick-02-default"),
            BrickInstanceId("moving_b-1"),
        )

        self.assertEqual(
            plan.steps[0].actions[8],
            MultiConnectBricksAction(
                (
                    ConnectionItemRequest(
                        base=PortReference(base_a, BrickConnectionName("right")),
                        moving=PortReference(moving_a, BrickConnectionName("left")),
                    ),
                    ConnectionItemRequest(
                        base=PortReference(base_b, BrickConnectionName("right")),
                        moving=PortReference(moving_b, BrickConnectionName("left")),
                        rotation=DiscreteConnectionRotation(1),
                    ),
                )
            ),
        )

    def test_interprets_multi_enact_block_with_local_aliases(self) -> None:
        plan = self._interpret(
            """
            step {
                base_a = allocate($$brick-03-two-color)
                base_b = allocate($$brick-03-two-color)
                moving_a = allocate($$brick-02-default)
                moving_b = allocate($$brick-02-default)
                base = new_subassembly(base_a)
                connect(base_a@top, base_b@bottom)
                moving = new_subassembly(moving_a)
                connect(moving_a@top, moving_b@bottom)
                group = multi_enact {
                    left = enact(base_a@right, moving_a@left, enactment = 'slide-in')
                    enact(base_b@right, moving_b@left)
                }
            }

            step {
                continue_enactment(.steps[0].group)
            }
            """
        )

        enactment = EnactmentHandle(AssemblyEnactmentId("enactment-1"))
        self.assertIsInstance(plan.steps[0].actions[8], MultiEnactConnectionAction)
        self.assertEqual(plan.steps[0].actions[8].enactment, enactment)
        self.assertEqual(
            plan.steps[0].actions[8].enactment_name,
            ConnectionEnactmentName("slide-in"),
        )
        self.assertEqual(plan.steps[1].actions, (ContinueEnactmentAction(enactment),))

    def test_interprets_array_connect_with_concatenated_port_arrays(self) -> None:
        plan = self._interpret(
            """
            step {
                base_a = allocate($$brick-03-two-color)
                base_b = allocate($$brick-03-two-color)
                moving_a = allocate($$brick-02-default)
                moving_b = allocate($$brick-02-default)
                base = new_subassembly(base_a)
                connect(base_a@top, base_b@bottom)
                moving = new_subassembly(moving_a)
                connect(moving_a@top, moving_b@bottom)
                base_ports = [
                    base_a@right,
                ] + [
                    base_b@right,
                ]
                moving_ports = [
                    moving_a@left,
                    moving_b@left,
                ]
                group = connect(base_ports, moving_ports, discrete_rotation(1))
                connect(group.items[0].moving@front, allocate($$brick-02-default)@back)
            }
            """
        )

        base_a = BrickHandle(
            MaterializedBrickId("brick-03-two-color"),
            BrickInstanceId("base_a-1"),
        )
        base_b = BrickHandle(
            MaterializedBrickId("brick-03-two-color"),
            BrickInstanceId("base_b-1"),
        )
        moving_a = BrickHandle(
            MaterializedBrickId("brick-02-default"),
            BrickInstanceId("moving_a-1"),
        )
        moving_b = BrickHandle(
            MaterializedBrickId("brick-02-default"),
            BrickInstanceId("moving_b-1"),
        )

        self.assertEqual(
            plan.steps[0].actions[8],
            MultiConnectBricksAction(
                (
                    ConnectionItemRequest(
                        base=PortReference(base_a, BrickConnectionName("right")),
                        moving=PortReference(moving_a, BrickConnectionName("left")),
                        rotation=DiscreteConnectionRotation(1),
                    ),
                    ConnectionItemRequest(
                        base=PortReference(base_b, BrickConnectionName("right")),
                        moving=PortReference(moving_b, BrickConnectionName("left")),
                        rotation=DiscreteConnectionRotation(1),
                    ),
                )
            ),
        )
        self.assertIsInstance(plan.steps[0].actions[-1], ConnectBricksAction)

    def test_interprets_collector_across_steps(self) -> None:
        plan = self._interpret(
            """
            first = step {
                first_block = allocate($$brick-03-two-color)
                subassembly = new_subassembly(first_block)
                blocks = collect(first_block)
            }

            step {
                second_block = allocate($$brick-02-default)
                first.blocks.collect(second_block)
            }

            step {
                blocks = first.blocks.extract()
                blocks_it = iter(blocks)
                base = next(blocks_it)
                moving = next(blocks_it)
                connect(base@right, moving@left)
            }
            """
        )

        self.assertEqual(
            plan.steps[2].actions,
            (
                ConnectBricksAction(
                    base=PortReference(
                        BrickHandle(
                            MaterializedBrickId("brick-03-two-color"),
                            BrickInstanceId("first_block-1"),
                        ),
                        BrickConnectionName("right"),
                    ),
                    moving=PortReference(
                        BrickHandle(
                            MaterializedBrickId("brick-02-default"),
                            BrickInstanceId("second_block-1"),
                        ),
                        BrickConnectionName("left"),
                    ),
                ),
            ),
        )

    def test_interprets_collector_initialized_from_array(self) -> None:
        plan = self._interpret(
            """
            step {
                base_a = allocate($$brick-03-two-color)
                base_b = allocate($$brick-03-two-color)
                moving_a = allocate($$brick-02-default)
                moving_b = allocate($$brick-02-default)
                base = new_subassembly(base_a)
                connect(base_a@top, base_b@bottom)
                moving = new_subassembly(moving_a)
                connect(moving_a@top, moving_b@bottom)
                base_ports = collect([base_a@right])
                base_ports.collect(base_b@right)
                connect(base_ports.extract(), [moving_a@left, moving_b@left])
            }
            """
        )

        self.assertIsInstance(plan.steps[0].actions[8], MultiConnectBricksAction)
        self.assertEqual(
            plan.steps[0].actions[8].items,
            (
                ConnectionItemRequest(
                    base=PortReference(
                        BrickHandle(
                            MaterializedBrickId("brick-03-two-color"),
                            BrickInstanceId("base_a-1"),
                        ),
                        BrickConnectionName("right"),
                    ),
                    moving=PortReference(
                        BrickHandle(
                            MaterializedBrickId("brick-02-default"),
                            BrickInstanceId("moving_a-1"),
                        ),
                        BrickConnectionName("left"),
                    ),
                ),
                ConnectionItemRequest(
                    base=PortReference(
                        BrickHandle(
                            MaterializedBrickId("brick-03-two-color"),
                            BrickInstanceId("base_b-1"),
                        ),
                        BrickConnectionName("right"),
                    ),
                    moving=PortReference(
                        BrickHandle(
                            MaterializedBrickId("brick-02-default"),
                            BrickInstanceId("moving_b-1"),
                        ),
                        BrickConnectionName("left"),
                    ),
                ),
            ),
        )

    def test_next_consumes_port_iterators(self) -> None:
        plan = self._interpret(
            """
            step {
                base = allocate($$brick-03-two-color)
                moving = allocate($$brick-02-default)
                new_subassembly(base)
                ports = [base@right]
                ports_it = iter(ports)
                connect(next(ports_it), moving@left)
            }
            """
        )

        self.assertEqual(
            plan.steps[0].actions[-1],
            ConnectBricksAction(
                base=PortReference(
                    BrickHandle(
                        MaterializedBrickId("brick-03-two-color"),
                        BrickInstanceId("base-1"),
                    ),
                    BrickConnectionName("right"),
                ),
                moving=PortReference(
                    BrickHandle(
                        MaterializedBrickId("brick-02-default"),
                        BrickInstanceId("moving-1"),
                    ),
                    BrickConnectionName("left"),
                ),
            ),
        )

    def test_iter_creates_fresh_iterator_from_previous_step_sequence(self) -> None:
        plan = self._interpret(
            """
            first = step {
                blocks = allocate($$brick-03-two-color, 2)
                blocks_it = iter(blocks)
                original_first = next(blocks_it)
                original_second = next(blocks_it)
            }

            step {
                blocks_it = iter(first.blocks)
                repeated_first = next(blocks_it)
                repeated_second = next(blocks_it)
            }
            """
        )

        self.assertEqual(
            plan.steps[1].actions,
            (),
        )

    def test_next_consumes_other_iterator_types(self) -> None:
        plan = self._interpret(
            """
            first = step {
                base = allocate($$brick-03-two-color)
                moving = allocate($$brick-02-default)
                original = new_subassembly(base)
                connection = connect(base@right, moving@left)
            }

            second = step {
                copy = repeat(first.original)
            }

            step {
                connections = [first.connection]
                rotations = [first.connection.rotation]
                subassemblies = [second.copy]
                steps = [.steps[0]]
                connections_it = iter(connections)
                rotations_it = iter(rotations)
                subassemblies_it = iter(subassemblies)
                steps_it = iter(steps)
                connection = next(connections_it)
                rotation = next(rotations_it)
                subassembly = next(subassemblies_it)
                previous = next(steps_it)
                rotate(subassembly, axis=axis(
                    origin=point("0 mm", "0 mm", "0 mm"),
                    direction=direction("0", "0", "1"),
                ), angle="15 deg")
            }
            """
        )

        self.assertIsInstance(plan.steps[2].actions[0], RotateSubassemblyAction)

    def test_next_rejects_non_variable_sequence_and_exhausted_iterators(self) -> None:
        with self.assertRaises(InvalidManualDslCallError):
            self._interpret(
                """
                step {
                    block = allocate($$brick-03-two-color)
                    blocks = [block]
                    next(iter(blocks))
                }
                """
            )

        with self.assertRaisesRegex(InvalidManualDslValueError, "iterator"):
            self._interpret(
                """
                step {
                    block = allocate($$brick-03-two-color)
                    blocks = [block]
                    next(blocks)
                }
                """
            )

        with self.assertRaisesRegex(InvalidManualDslValueError, "exhausted"):
            self._interpret(
                """
                step {
                    block = allocate($$brick-03-two-color)
                    blocks = [block]
                    blocks_it = iter(blocks)
                    next(blocks_it)
                    next(blocks_it)
                }
                """
            )

    def test_next_advances_global_iterator_from_global_and_step_contexts(
        self,
    ) -> None:
        plan = self._interpret(
            """
            rotations = [discrete_rotation(0), discrete_rotation(1)]
            rotations_it = iter(rotations)
            first_rotation = next(rotations_it)

            step {
                base = allocate($$brick-03-two-color)
                moving = allocate($$brick-02-default)
                subassembly = new_subassembly(base)
                connect(base@right, moving@left, next(rotations_it))
            }
            """
        )

        self.assertEqual(
            plan.steps[0].actions[3],
            ConnectBricksAction(
                base=PortReference(
                    BrickHandle(
                        MaterializedBrickId("brick-03-two-color"),
                        BrickInstanceId("base-1"),
                    ),
                    BrickConnectionName("right"),
                ),
                moving=PortReference(
                    BrickHandle(
                        MaterializedBrickId("brick-02-default"),
                        BrickInstanceId("moving-1"),
                    ),
                    BrickConnectionName("left"),
                ),
                rotation=DiscreteConnectionRotation(1),
            ),
        )

    def test_next_is_allowed_in_subassembly_binding_context(self) -> None:
        self._interpret(
            """
            step {
                first = allocate($$brick-03-two-color)
                second = allocate($$brick-02-default)
                subassembly = new_subassembly(first)
                connect(first@right, second@left)
                bricks_it = iter([first, second])
                subassembly {
                    first_brick = next(bricks_it)
                    second_brick = next(bricks_it)
                }
            }
            """
        )

    def test_next_is_allowed_in_multi_connect_context(self) -> None:
        plan = self._interpret(
            """
            step {
                base_a = allocate($$brick-03-two-color)
                base_b = allocate($$brick-03-two-color)
                moving_a = allocate($$brick-02-default)
                moving_b = allocate($$brick-02-default)
                base = new_subassembly(base_a)
                connect(base_a@top, base_b@bottom)
                moving = new_subassembly(moving_a)
                connect(moving_a@top, moving_b@bottom)
                rotations_it = iter([discrete_rotation(0), discrete_rotation(1)])
                group = multi_connect {
                    connect(base_a@right, moving_a@left, next(rotations_it))
                    connect(base_b@right, moving_b@left, next(rotations_it))
                }
            }
            """
        )

        self.assertEqual(
            plan.steps[0].actions[8],
            MultiConnectBricksAction(
                (
                    ConnectionItemRequest(
                        base=PortReference(
                            BrickHandle(
                                MaterializedBrickId("brick-03-two-color"),
                                BrickInstanceId("base_a-1"),
                            ),
                            BrickConnectionName("right"),
                        ),
                        moving=PortReference(
                            BrickHandle(
                                MaterializedBrickId("brick-02-default"),
                                BrickInstanceId("moving_a-1"),
                            ),
                            BrickConnectionName("left"),
                        ),
                        rotation=DiscreteConnectionRotation(0),
                    ),
                    ConnectionItemRequest(
                        base=PortReference(
                            BrickHandle(
                                MaterializedBrickId("brick-03-two-color"),
                                BrickInstanceId("base_b-1"),
                            ),
                            BrickConnectionName("right"),
                        ),
                        moving=PortReference(
                            BrickHandle(
                                MaterializedBrickId("brick-02-default"),
                                BrickInstanceId("moving_b-1"),
                            ),
                            BrickConnectionName("left"),
                        ),
                        rotation=DiscreteConnectionRotation(1),
                    ),
                )
            ),
        )

    def test_collectors_reject_invalid_values_and_contexts(self) -> None:
        with self.assertRaises(InvalidManualDslValueError):
            self._interpret(
                """
                step {
                    block = allocate($$brick-03-two-color)
                    values = collect(block)
                    values.collect(block@right)
                }
                """
            )

        with self.assertRaises(InvalidManualDslValueError):
            self._interpret(
                """
                step {
                    block = allocate($$brick-03-two-color)
                    values = collect(block)
                    nested = collect(values)
                }
                """
            )

        with self.assertRaises(InvalidManualDslCallError):
            self._interpret(
                """
                step {
                    block = allocate($$brick-03-two-color)
                    values = collect(block)
                    values.extract(block)
                }
                """
            )

        with self.assertRaises(UnknownManualDslFunctionError):
            self._interpret(
                """
                step {
                    block = allocate($$brick-03-two-color)
                    values = collect(block)
                    values.unknown()
                }
                """
            )

        with self.assertRaises(InvalidManualDslCallError):
            self._interpret(
                """
                step {
                    base = allocate($$brick-03-two-color)
                    moving = allocate($$brick-02-default)
                    new_subassembly(base)
                    multi_connect {
                        connect(collect(base@right), moving@left)
                    }
                }
                """
            )

    def test_interprets_array_enact_with_named_enactment(self) -> None:
        plan = self._interpret(
            """
            step {
                base_a = allocate($$brick-03-two-color)
                base_b = allocate($$brick-03-two-color)
                moving_a = allocate($$brick-02-default)
                moving_b = allocate($$brick-02-default)
                base = new_subassembly(base_a)
                connect(base_a@top, base_b@bottom)
                moving = new_subassembly(moving_a)
                connect(moving_a@top, moving_b@bottom)
                movement = enact(
                    [base_a@right, base_b@right],
                    [moving_a@left, moving_b@left],
                    enactment = 'slide-in',
                )
            }

            step {
                continue_enactment(.steps[0].movement)
            }
            """
        )

        action = plan.steps[0].actions[8]
        self.assertIsInstance(action, MultiEnactConnectionAction)
        self.assertEqual(
            action.enactment,
            EnactmentHandle(AssemblyEnactmentId("enactment-1")),
        )
        self.assertEqual(action.enactment_name, ConnectionEnactmentName("slide-in"))
        self.assertEqual(
            plan.steps[1].actions,
            (
                ContinueEnactmentAction(
                    EnactmentHandle(AssemblyEnactmentId("enactment-1"))
                ),
            ),
        )

    def test_array_connect_rejects_mismatched_and_mixed_arguments(self) -> None:
        with self.assertRaisesRegex(
            InvalidManualDslValueError,
            "same length",
        ):
            self._interpret(
                """
                step {
                    base = allocate($$brick-03-two-color)
                    moving_a = allocate($$brick-02-default)
                    moving_b = allocate($$brick-02-default)
                    connect(
                        [base@right],
                        [moving_a@left, moving_b@left],
                    )
                }
                """
            )

        with self.assertRaisesRegex(
            InvalidManualDslValueError,
            "both ports to be arrays",
        ):
            self._interpret(
                """
                step {
                    base = allocate($$brick-03-two-color)
                    moving = allocate($$brick-02-default)
                    connect(base@right, [moving@left])
                }
                """
            )

        with self.assertRaisesRegex(
            InvalidManualDslValueError,
            "one value type",
        ):
            self._interpret(
                """
                step {
                    base = allocate($$brick-03-two-color)
                    values = [base, base@right]
                }
                """
            )

    def test_multi_connect_rejects_standard_property_alias(self) -> None:
        with self.assertRaises(InvalidManualDslCallError):
            self._interpret(
                """
                step {
                    base = allocate($$brick-03-two-color)
                    moving = allocate($$brick-02-default)
                    base_subassembly = new_subassembly(base)
                    moving_subassembly = new_subassembly(moving)
                    multi_connect {
                        moving = connect(base@right, moving@left)
                    }
                }
                """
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
                SubassemblyHandle(SubassemblyId("subassembly-1"), "subassembly"),
                BrickHandle(
                    MaterializedBrickId("brick-03-two-color"),
                    BrickInstanceId("block-1"),
                ),
                expected_transform,
            ),
        )

    def test_interprets_global_geometry_assignments(self) -> None:
        plan = self._interpret(
            """
            origin = point("0 mm", "0 mm", "0 mm")
            z = axis(origin=origin, direction=direction("0", "0", "1"))

            step {
                block = allocate($$brick-03-two-color)
                subassembly = new_subassembly(block)
            }

            step {
                rotate(.steps[-1].subassembly, axis=z, angle="60 deg")
            }
            """
        )

        self.assertEqual(
            plan.steps[1].actions,
            (
                RotateSubassemblyAction(
                    subassembly=SubassemblyHandle(
                        SubassemblyId("subassembly-1"),
                        "subassembly",
                    ),
                    axis=Axis(
                        Point(self._mm("0"), self._mm("0"), self._mm("0")),
                        DirectionVector(
                            Number(decimal.Decimal("0")),
                            Number(decimal.Decimal("0")),
                            Number(decimal.Decimal("1")),
                        ),
                    ),
                    angle=Angle(decimal.Decimal("60"), AngleUnit.DEGREES),
                ),
            ),
        )

    def test_interprets_global_distance_assignment_for_translation(self) -> None:
        plan = self._interpret(
            """
            lift = distance("0 mm", "0 mm", "20 mm")

            step {
                block = allocate($$brick-03-two-color)
                subassembly = new_subassembly(block, translate(lift))
            }
            """
        )

        self.assertEqual(
            plan.steps[0].actions[1],
            StartSubassemblyAction(
                SubassemblyHandle(SubassemblyId("subassembly-1"), "subassembly"),
                BrickHandle(
                    MaterializedBrickId("brick-03-two-color"),
                    BrickInstanceId("block-1"),
                ),
                Transformation(
                    (
                        TranslationStep(
                            DistanceVector(
                                self._mm("0"),
                                self._mm("0"),
                                self._mm("20"),
                            )
                        ),
                    )
                ),
            ),
        )

    def test_interprets_subassembly_rotation_action(self) -> None:
        plan = self._interpret(
            """
            step {
                block = allocate($$brick-03-two-color)
                subassembly = new_subassembly(block)
            }

            step {
                rotate(
                    .steps[-1].subassembly,
                    axis=axis(
                        origin=point("0", "0", "0"),
                        direction=direction("0", "1", "0"),
                    ),
                    angle="60 deg",
                )
            }
            """
        )

        subassembly = SubassemblyHandle(SubassemblyId("subassembly-1"), "subassembly")
        axis = Axis(
            Point(self._mm("0"), self._mm("0"), self._mm("0")),
            DirectionVector(
                Number(decimal.Decimal("0")),
                Number(decimal.Decimal("1")),
                Number(decimal.Decimal("0")),
            ),
        )
        self.assertEqual(
            plan.steps[1].actions,
            (
                RotateSubassemblyAction(
                    subassembly=subassembly,
                    axis=axis,
                    angle=Angle(decimal.Decimal("60"), AngleUnit.DEGREES),
                ),
            ),
        )
        self.assertEqual(
            plan.steps[1].output,
            SubassemblyManualStepOutputSpec(subassembly),
        )

    def test_step_local_allocation_names_can_be_reused(self) -> None:
        plan = self._interpret(
            """
            first = step {
                block = allocate($$brick-03-two-color)
                connector = allocate($$brick-02-default)
                house = new_subassembly(block)
                connect(block@right, connector@bottom)
            }

            second = step {
                block = allocate($$brick-03-two-color)
                house = new_subassembly(block)
            }

            step {
                block = allocate($$brick-03-two-color)
                connect(first.connector@front, block@left)
            }
            """
        )

        self.assertEqual(
            plan.steps[0].actions[0],
            AllocateBrickAction(
                BrickHandle(
                    MaterializedBrickId("brick-03-two-color"),
                    BrickInstanceId("block-1"),
                )
            ),
        )
        self.assertEqual(
            plan.steps[1].actions[0],
            AllocateBrickAction(
                BrickHandle(
                    MaterializedBrickId("brick-03-two-color"),
                    BrickInstanceId("block-2"),
                )
            ),
        )
        self.assertEqual(
            plan.steps[1].actions[1].subassembly,
            SubassemblyHandle(SubassemblyId("house-2"), "house"),
        )
        self.assertEqual(
            plan.steps[2].actions[1].moving.brick.brick_instance_id,
            BrickInstanceId("block-3"),
        )

    def test_step_local_sequence_allocation_names_can_be_reused(self) -> None:
        plan = self._interpret(
            """
            step {
                blocks = allocate($$brick-03-two-color, 2)
            }

            step {
                blocks = allocate($$brick-03-two-color, 2)
            }
            """
        )

        self.assertEqual(
            tuple(brick.brick_instance_id for brick in plan.steps[0].actions[0].bricks),
            (BrickInstanceId("blocks-1"), BrickInstanceId("blocks-2")),
        )
        self.assertEqual(
            tuple(brick.brick_instance_id for brick in plan.steps[1].actions[0].bricks),
            (BrickInstanceId("blocks-3"), BrickInstanceId("blocks-4")),
        )

    def test_duplicate_generated_brick_ids_raise_clear_error(self) -> None:
        self.interpreter = ManualDslInterpreter(
            handle_generator=CollisionManualHandleGenerator(
                brick_value="duplicate-brick"
            ),
            settings=ManualPlanSettings(allow_complex_step_results=True),
        )

        with self.assertRaisesRegex(
            InvalidManualDslValueError,
            "Duplicate brick instance ID 'duplicate-brick'",
        ):
            self._interpret(
                """
                step {
                    first = allocate($$brick-03-two-color)
                    second = allocate($$brick-02-default)
                }
                """
            )

    def test_duplicate_generated_subassembly_ids_raise_clear_error(self) -> None:
        self.interpreter = ManualDslInterpreter(
            handle_generator=CollisionManualHandleGenerator(
                subassembly_value="duplicate-subassembly"
            ),
            settings=ManualPlanSettings(allow_complex_step_results=True),
        )

        with self.assertRaisesRegex(
            InvalidManualDslValueError,
            "Duplicate subassembly ID 'duplicate-subassembly'",
        ):
            self._interpret(
                """
                step {
                    first = allocate($$brick-03-two-color)
                    second = allocate($$brick-03-two-color)
                    first_subassembly = new_subassembly(first)
                    second_subassembly = new_subassembly(second)
                }
                """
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
                    BrickInstanceId("connector-1"),
                )
            ],
        )

    def test_interprets_subassembly_geometry_bindings_and_remaps_repeat(self) -> None:
        plan = self._interpret(
            """
            built = step {
                block = allocate($$brick-03-two-color)
                original = new_subassembly(block)
                original {
                    block = block
                    origin = point("0 mm", "0 mm", "0 mm")
                    z = axis(origin=origin, direction=direction("0", "0", "1"))
                }
            }
            original = built.original

            repeated = step {
                copy = repeat(original)
            }

            step {
                rotate(repeated.copy, axis=repeated.copy.z, angle="15 deg")
                connect(original.block@right, repeated.copy.block@left)
            }
            """
        )

        copy = SubassemblyHandle(SubassemblyId("subassembly-1"))
        copied_block = BrickHandle(
            MaterializedBrickId("brick-03-two-color"),
            BrickInstanceId("brick-1"),
        )
        self.assertEqual(
            plan.steps[2].actions[0],
            RotateSubassemblyAction(
                subassembly=copy,
                axis=Axis(
                    Point(self._mm("0"), self._mm("0"), self._mm("0")),
                    DirectionVector(
                        Number(decimal.Decimal("0")),
                        Number(decimal.Decimal("0")),
                        Number(decimal.Decimal("1")),
                    ),
                ),
                angle=Angle(decimal.Decimal("15"), AngleUnit.DEGREES),
            ),
        )
        self.assertEqual(
            plan.steps[2].actions[1],
            ConnectBricksAction(
                base=PortReference(
                    BrickHandle(
                        MaterializedBrickId("brick-03-two-color"),
                        BrickInstanceId("block-1"),
                    ),
                    BrickConnectionName("right"),
                ),
                moving=PortReference(copied_block, BrickConnectionName("left")),
            ),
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

    def test_repeat_rejects_merged_subassembly_and_illegal_global_calls(self) -> None:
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
                built = step {
                    block = allocate($$brick-03-two-color)
                    original = new_subassembly(block)
                }
                invalid = repeat(built.original)
                """
            )

        with self.assertRaises(InvalidManualDslCallError):
            self._interpret(
                """
                invalid = tag('important')
                """
            )

        with self.assertRaises(InvalidManualDslCallError):
            self._interpret(
                """
                built = step {
                    base = allocate($$brick-03-two-color)
                    moving = allocate($$brick-02-default)
                    original = new_subassembly(base)
                }
                invalid = connect(built.base@right, built.moving@left)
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


class CollisionManualHandleGenerator(ManualHandleGenerator):
    """
    Test handle generator that can intentionally reuse runtime IDs.
    """

    def __init__(
        self,
        *,
        brick_value: str | None = None,
        subassembly_value: str | None = None,
    ) -> None:
        self.brick_value = brick_value
        self.subassembly_value = subassembly_value
        self.next_brick_number = 1
        self.next_subassembly_number = 1
        self.next_enactment_number = 1

    def generate_brick(
        self,
        materialized_brick_id,
        name: str | None = None,
    ) -> BrickHandle:
        value = self.brick_value or f"brick-{self.next_brick_number}"
        self.next_brick_number += 1
        return BrickHandle(materialized_brick_id, BrickInstanceId(value))

    def generate_bricks(
        self,
        materialized_brick_id,
        count: int,
        name: str | None = None,
    ) -> BrickHandleSequence:
        return BrickHandleSequence(
            tuple(self.generate_brick(materialized_brick_id) for _ in range(count))
        )

    def generate_subassembly(
        self,
        name: str | None = None,
    ) -> SubassemblyHandle:
        value = self.subassembly_value or f"subassembly-{self.next_subassembly_number}"
        self.next_subassembly_number += 1
        return SubassemblyHandle(SubassemblyId(value), name=name)

    def generate_enactment(self) -> EnactmentHandle:
        value = f"enactment-{self.next_enactment_number}"
        self.next_enactment_number += 1
        return EnactmentHandle(AssemblyEnactmentId(value))


if __name__ == "__main__":
    unittest.main()
