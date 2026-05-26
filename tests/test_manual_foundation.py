import unittest

from bricklib.geometry.primitives.transformation import NullTransformation
from bricklib.ids.assembly import AssemblyEnactmentId, AssemblyPartId, BrickInstanceId
from bricklib.ids.registry import MaterializedBrickId
from bricklib.manual.buffer import BrickBuffer, BufferedBrickItem
from bricklib.manual.errors import (
    DuplicateBrickReferenceError,
    EmptySlotError,
    InsufficientBufferedBricksError,
    InvalidBrickReferenceError,
    InvalidBufferQuantityError,
    OccupiedSlotError,
    UnknownBrickReferenceError,
)
from bricklib.manual.output import (
    AssemblyObjectSnapshot,
    AssemblyPartMultiplicationStepOutput,
    AssemblyPartStepOutput,
    BufferStepOutput,
    CountedBrickTypeBufferView,
    GridBufferLayout,
    HorizontalBufferLayout,
    LooseBrickBufferView,
    ManualStepResult,
    NoStepOutput,
    VerticalBufferLayout,
)
from bricklib.manual.references import (
    BrickReference,
    BrickReferenceResolver,
    NamedBrickReference,
    RecentBrickReference,
)
from bricklib.manual.slots import (
    AssemblyPartMultiplication,
    AssemblyPartMultiplicationSlot,
    AssemblyPartSlot,
    EnactmentSlot,
    GenericSlot,
    PendingBrick,
    PendingBrickSlot,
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
    def test_puts_takes_and_snapshots_brick_counts(self) -> None:
        block = MaterializedBrickId("block")
        connector = MaterializedBrickId("connector")
        buffer = BrickBuffer()

        buffer.put_brick(block, count=2)
        buffer.put_brick(block)
        buffer.put_brick(connector)
        buffer.take_bricks(block, count=2)

        self.assertEqual(buffer.count(block), 1)
        self.assertEqual(buffer.count(connector), 1)
        self.assertEqual(
            buffer.items(),
            (
                BufferedBrickItem(block, 1),
                BufferedBrickItem(connector, 1),
            ),
        )

        buffer.take_brick(block)
        self.assertEqual(buffer.count(block), 0)
        self.assertEqual(buffer.items(), (BufferedBrickItem(connector, 1),))

    def test_rejects_invalid_or_unavailable_buffer_counts(self) -> None:
        buffer = BrickBuffer()
        block = MaterializedBrickId("block")

        with self.assertRaises(InvalidBufferQuantityError):
            buffer.put_brick(block, count=0)
        with self.assertRaises(InvalidBufferQuantityError):
            buffer.take_bricks(block, count=-1)
        with self.assertRaises(InvalidBufferQuantityError):
            BufferedBrickItem(block, 0)
        with self.assertRaises(InsufficientBufferedBricksError):
            buffer.take_brick(block)


class ManualSlotTest(unittest.TestCase):
    def test_generic_slot_stores_peeks_takes_and_clears_one_value(self) -> None:
        slot = GenericSlot[str]()

        self.assertTrue(slot.is_empty())
        self.assertIsNone(slot.peek_or_none())
        with self.assertRaises(EmptySlotError):
            slot.peek()

        slot.put("value")

        self.assertFalse(slot.is_empty())
        self.assertEqual(slot.peek(), "value")
        self.assertEqual(slot.peek_or_none(), "value")
        with self.assertRaises(OccupiedSlotError):
            slot.put("other")

        self.assertEqual(slot.take(), "value")
        self.assertTrue(slot.is_empty())

        slot.put("value")
        slot.clear()
        self.assertTrue(slot.is_empty())

    def test_specialized_slots_accept_their_domain_values(self) -> None:
        pending = PendingBrick(
            materialized_brick_id=MaterializedBrickId("block"),
            brick_instance_id=BrickInstanceId("block-1"),
            name="anchor",
        )
        pending_slot = PendingBrickSlot()
        enactment_slot = EnactmentSlot()
        assembly_part_slot = AssemblyPartSlot()
        multiplication_slot = AssemblyPartMultiplicationSlot()

        pending_slot.put(pending)
        enactment_slot.put(AssemblyEnactmentId("enactment-1"))
        assembly_part_slot.put(AssemblyPartId("main"))
        multiplication_slot.put(
            AssemblyPartMultiplication(
                source_assembly_part_id=AssemblyPartId("main"),
                new_assembly_part_ids=[AssemblyPartId("copy-1")],
            )
        )

        self.assertEqual(pending_slot.peek(), pending)
        self.assertEqual(enactment_slot.peek(), AssemblyEnactmentId("enactment-1"))
        self.assertEqual(assembly_part_slot.peek(), AssemblyPartId("main"))
        self.assertEqual(multiplication_slot.peek().count, 1)
        self.assertEqual(
            multiplication_slot.peek().new_assembly_part_ids,
            (AssemblyPartId("copy-1"),),
        )

    def test_rejects_invalid_pending_brick_and_multiplication_values(self) -> None:
        with self.assertRaises(ValueError):
            PendingBrick(
                materialized_brick_id=MaterializedBrickId("block"),
                brick_instance_id=BrickInstanceId("block-1"),
                name="",
            )
        with self.assertRaises(ValueError):
            AssemblyPartMultiplication(
                source_assembly_part_id=AssemblyPartId("main"),
                new_assembly_part_ids=[],
            )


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
                show_count_labels=True,
            ),
        )

        self.assertEqual(loose_output.items, (BufferedBrickItem(block, 3),))
        self.assertEqual(loose_output.view.layout.spacing_px, 12)
        self.assertEqual(counted_output.view.layout.spacing_px, 8)
        self.assertTrue(counted_output.view.show_count_labels)

    def test_layouts_validate_their_dimensions(self) -> None:
        self.assertEqual(GridBufferLayout(columns=3, spacing_px=4).columns, 3)

        with self.assertRaises(ValueError):
            HorizontalBufferLayout(spacing_px=-1)
        with self.assertRaises(ValueError):
            VerticalBufferLayout(spacing_px=-1)
        with self.assertRaises(ValueError):
            GridBufferLayout(columns=0)

    def test_manual_step_result_accepts_visible_or_hidden_output(self) -> None:
        result = ManualStepResult("prepare-hidden", NoStepOutput())

        self.assertEqual(result.output, NoStepOutput())
        with self.assertRaises(ValueError):
            ManualStepResult("", NoStepOutput())
