import unittest

from bricklib.geometry.primitives.transformation import NullTransformation
from bricklib.ids.assembly import AssemblyPartId, BrickInstanceId
from bricklib.ids.registry import MaterializedBrickId
from bricklib.manual.buffer import BrickBuffer, BufferedBrickItem
from bricklib.manual.errors import (
    DuplicateBrickReferenceError,
    DuplicateBufferedBrickError,
    InvalidBrickReferenceError,
    InvalidBufferQuantityError,
    NonExhaustedBrickBufferError,
    UnknownBrickReferenceError,
    UnknownBufferedBrickError,
)
from bricklib.manual.handles import (
    AssemblyPartCopyPlan,
    AssemblyPartHandle,
    AssemblyPartMultiplicationHandle,
    BrickHandle,
    BrickHandleSequence,
)
from bricklib.manual.output import (
    AssemblyObjectSnapshot,
    AssemblyPartMultiplicationStepOutput,
    AssemblyPartStepOutput,
    BufferStepOutput,
    CountedBrickTypeBufferView,
    CountLabelMode,
    GridBufferLayout,
    HorizontalBufferLayout,
    LooseBrickBufferView,
    ManualPlanProcessorStepResult,
    NoStepOutput,
    VerticalBufferLayout,
)
from bricklib.manual.references import (
    BrickReference,
    BrickReferenceResolver,
    NamedBrickReference,
    RecentBrickReference,
)
from bricklib.models.reference import ModelReference
from bricklib.rendering.scene import Invisible, RenderStyle


class ManualReferenceTest(unittest.TestCase):
    def test_reference_base_requires_subclass_implementation(self) -> None:
        with self.assertRaises(TypeError):
            BrickReference()

    def test_resolves_named_and_recent_brick_references(self) -> None:
        first = BrickInstanceId("first")
        second = BrickInstanceId("second")
        resolver = BrickReferenceResolver()

        resolver.bind_name("anchor", first)
        resolver.remember(first)
        resolver.remember(second)

        self.assertEqual(resolver.resolve(NamedBrickReference("anchor")), first)
        self.assertEqual(resolver.resolve(RecentBrickReference()), second)
        self.assertEqual(resolver.resolve(RecentBrickReference(1)), first)
        self.assertEqual(resolver.history, (first, second))
        self.assertEqual(resolver.names["anchor"], first)

    def test_rejects_duplicate_unknown_and_invalid_references(self) -> None:
        resolver = BrickReferenceResolver()
        resolver.bind_name("anchor", BrickInstanceId("first"))

        with self.assertRaises(DuplicateBrickReferenceError):
            resolver.bind_name("anchor", BrickInstanceId("second"))
        with self.assertRaises(UnknownBrickReferenceError):
            resolver.resolve(NamedBrickReference("missing"))
        with self.assertRaises(UnknownBrickReferenceError):
            resolver.resolve(RecentBrickReference())
        with self.assertRaises(InvalidBrickReferenceError):
            NamedBrickReference("")
        with self.assertRaises(InvalidBrickReferenceError):
            RecentBrickReference(-1)


class BrickBufferTest(unittest.TestCase):
    def test_puts_consumes_and_snapshots_concrete_bricks(self) -> None:
        block = MaterializedBrickId("block")
        connector = MaterializedBrickId("connector")
        first_block = BrickHandle(block, BrickInstanceId("block-1"))
        second_block = BrickHandle(block, BrickInstanceId("block-2"))
        first_connector = BrickHandle(connector, BrickInstanceId("connector-1"))
        buffer = BrickBuffer()

        buffer.put(first_block)
        buffer.put(second_block)
        buffer.put(first_connector)
        buffer.consume(first_block)

        self.assertEqual(buffer.count(block), 1)
        self.assertEqual(buffer.count(connector), 1)
        self.assertEqual(buffer.handles(), (second_block, first_connector))
        self.assertEqual(
            buffer.items(),
            (
                BufferedBrickItem(block, 1),
                BufferedBrickItem(connector, 1),
            ),
        )

        buffer.consume(second_block)
        self.assertEqual(buffer.count(block), 0)
        self.assertEqual(buffer.items(), (BufferedBrickItem(connector, 1),))

    def test_rejects_invalid_duplicate_unknown_and_nonempty_buffers(self) -> None:
        buffer = BrickBuffer()
        block = MaterializedBrickId("block")
        brick = BrickHandle(block, BrickInstanceId("block-1"))

        with self.assertRaises(InvalidBufferQuantityError):
            BufferedBrickItem(block, 0)

        buffer.put(brick)
        with self.assertRaises(DuplicateBufferedBrickError):
            buffer.put(brick)
        with self.assertRaises(UnknownBufferedBrickError):
            buffer.consume(BrickHandle(block, BrickInstanceId("missing")))
        with self.assertRaises(NonExhaustedBrickBufferError):
            buffer.assert_exhausted()

        buffer.consume(brick)
        buffer.assert_exhausted()


class ManualHandleTest(unittest.TestCase):
    def test_handle_values_validate_and_report_names(self) -> None:
        block = MaterializedBrickId("block")
        brick = BrickHandle(block, BrickInstanceId("block-1"))
        part = AssemblyPartHandle(AssemblyPartId("main"), name="Main")
        sequence = BrickHandleSequence((brick,))
        multiplication = AssemblyPartMultiplicationHandle(
            source_assembly_part=part,
            copies=(
                # Empty copy maps are allowed at value level; the processor validates
                # whether a specific copy can be performed.
                AssemblyPartCopyPlan(
                    AssemblyPartHandle(AssemblyPartId("copy")),
                    {},
                ),
            ),
        )

        self.assertEqual(sequence.bricks, (brick,))
        self.assertEqual(part.display_name, "Main")
        self.assertEqual(multiplication.total_count, 2)

        with self.assertRaises(ValueError):
            AssemblyPartHandle(AssemblyPartId("bad"), name="")
        with self.assertRaises(ValueError):
            BrickHandleSequence(())
        with self.assertRaises(ValueError):
            AssemblyPartMultiplicationHandle(part, ())


class ManualOutputTest(unittest.TestCase):
    def test_assembly_part_output_is_an_immutable_snapshot(self) -> None:
        brick_instance_id = BrickInstanceId("block-1")
        source_id = MaterializedBrickId("block")
        snapshot = AssemblyObjectSnapshot(
            brick_instance_id=brick_instance_id,
            materialized_brick_id=source_id,
            model=ModelReference("bricks/block.3mf"),
            transform=NullTransformation(),
        )
        styles = {brick_instance_id: RenderStyle()}

        output = AssemblyPartStepOutput(
            assembly_part_name="main",
            objects=[snapshot],
            styles=styles,
        )
        styles[BrickInstanceId("other")] = RenderStyle(Invisible())

        self.assertEqual(output.objects, (snapshot,))
        self.assertEqual(output.styles, {brick_instance_id: RenderStyle()})
        with self.assertRaises(TypeError):
            output.styles[BrickInstanceId("other")] = RenderStyle(Invisible())
        with self.assertRaises(ValueError):
            AssemblyPartStepOutput("", ())

    def test_assembly_part_multiplication_output_carries_total_count(self) -> None:
        brick_instance_id = BrickInstanceId("block-1")
        snapshot = AssemblyObjectSnapshot(
            brick_instance_id=brick_instance_id,
            materialized_brick_id=MaterializedBrickId("block"),
            model=ModelReference("bricks/block.3mf"),
            transform=NullTransformation(),
        )
        output = AssemblyPartMultiplicationStepOutput(
            assembly_part_name="main",
            objects=[snapshot],
            total_count=4,
            styles={brick_instance_id: RenderStyle()},
        )

        self.assertEqual(output.objects, (snapshot,))
        self.assertEqual(output.total_count, 4)
        self.assertEqual(output.styles, {brick_instance_id: RenderStyle()})
        with self.assertRaises(TypeError):
            output.styles[BrickInstanceId("other")] = RenderStyle()
        with self.assertRaises(ValueError):
            AssemblyPartMultiplicationStepOutput("main", (), total_count=1)

    def test_buffer_output_describes_loose_and_counted_buffer_views(self) -> None:
        block = MaterializedBrickId("block")

        loose_output = BufferStepOutput(
            items=[BufferedBrickItem(block, 3)],
            view=LooseBrickBufferView(HorizontalBufferLayout(spacing_px=12)),
        )
        counted_output = BufferStepOutput(
            items=[BufferedBrickItem(block, 3)],
            view=CountedBrickTypeBufferView(
                VerticalBufferLayout(spacing_px=8),
                count_label_mode=CountLabelMode.ALL,
            ),
        )

        self.assertEqual(loose_output.items, (BufferedBrickItem(block, 3),))
        self.assertEqual(loose_output.view.layout.spacing_px, 12)
        self.assertEqual(counted_output.view.layout.spacing_px, 8)
        self.assertEqual(counted_output.view.count_label_mode, CountLabelMode.ALL)

    def test_layouts_validate_their_dimensions(self) -> None:
        self.assertEqual(GridBufferLayout(columns=3, spacing_px=4).columns, 3)

        with self.assertRaises(ValueError):
            HorizontalBufferLayout(spacing_px=-1)
        with self.assertRaises(ValueError):
            VerticalBufferLayout(spacing_px=-1)
        with self.assertRaises(ValueError):
            GridBufferLayout(columns=0)

    def test_manual_step_result_accepts_visible_or_hidden_output(self) -> None:
        result = ManualPlanProcessorStepResult("prepare-hidden", NoStepOutput())

        self.assertEqual(result.output, NoStepOutput())
        with self.assertRaises(ValueError):
            ManualPlanProcessorStepResult("", NoStepOutput())
