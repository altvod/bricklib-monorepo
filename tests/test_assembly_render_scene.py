import decimal
import unittest

from bricklib.assembly.brick import BrickInstance, BrickInstanceSpec
from bricklib.assembly.state import (
    AssemblyPart,
    AssemblyState,
)
from bricklib.converters.assembly_to_rendering import (
    AssemblyRenderSceneBuilder,
    AssemblyRenderSceneSpec,
    MissingRenderReferenceError,
)
from bricklib.converters.render_reference import BrickRenderReference
from bricklib.expression.primitives.base import Unit
from bricklib.expression.primitives.number import Number
from bricklib.geometry.primitives.transformation import NullTransformation, Translation
from bricklib.geometry.primitives.vector import Vector
from bricklib.ids.assembly import AssemblyPartId, BrickInstanceId
from bricklib.ids.registry import MaterialId
from bricklib.models.reference import ModelReference
from bricklib.rendering import (
    Color,
    EdgeStyle,
    FixedEdgeShading,
    RenderObject,
    RenderStyle,
)
from bricklib.rendering.materialization import SingleRenderMaterial


class AssemblyRenderSceneBuilderTest(unittest.TestCase):
    def setUp(self) -> None:
        self.materialization = SingleRenderMaterial(MaterialId("red"))
        self.main_part_id = AssemblyPartId("main")
        self.other_part_id = AssemblyPartId("other")
        self.first_instance = self._make_instance("first")
        self.second_instance = self._make_instance("second")
        self.first_transform = NullTransformation()
        self.second_transform = Translation(
            Vector(self._mm("20"), self._mm("0"), self._mm("0"))
        )
        self.background = Color(0.95, 0.95, 0.95)

    def test_build_scene_converts_placed_bricks_to_render_objects(self) -> None:
        state = self._make_state()

        scene = AssemblyRenderSceneBuilder().build_scene(
            state,
            AssemblyRenderSceneSpec(
                background=self.background,
                render_references=self._render_references(),
            ),
        )

        self.assertEqual(scene.background, self.background)
        self.assertEqual(
            scene.objects,
            (
                RenderObject(
                    id=self.first_instance.id.value,
                    model=self.first_instance.spec.model,
                    materialization=self.materialization,
                    transform=self.first_transform,
                    style=RenderStyle(),
                ),
                RenderObject(
                    id=self.second_instance.id.value,
                    model=self.second_instance.spec.model,
                    materialization=self.materialization,
                    transform=self.second_transform,
                    style=RenderStyle(),
                ),
            ),
        )

    def test_build_scene_can_filter_by_assembly_part(self) -> None:
        state = self._make_state()

        scene = AssemblyRenderSceneBuilder().build_scene(
            state,
            AssemblyRenderSceneSpec(
                background=self.background,
                render_references=self._render_references(),
                assembly_part_id=self.main_part_id,
            ),
        )

        self.assertEqual(
            scene.objects,
            (
                RenderObject(
                    id=self.first_instance.id.value,
                    model=self.first_instance.spec.model,
                    materialization=self.materialization,
                    transform=self.first_transform,
                    style=RenderStyle(),
                ),
            ),
        )

    def test_build_scene_applies_style_overrides_by_brick_instance_id(self) -> None:
        state = self._make_state()
        style = RenderStyle(
            visible=False,
            opacity_multiplier=0.4,
            highlight=Color(1.0, 0.0, 0.0),
            ghosted=True,
            edge_style=EdgeStyle(FixedEdgeShading(Color(0.0, 0.0, 0.0))),
        )

        scene = AssemblyRenderSceneBuilder().build_scene(
            state,
            AssemblyRenderSceneSpec(
                background=self.background,
                render_references=self._render_references(),
                styles={self.second_instance.id: style},
            ),
        )

        self.assertEqual(scene.objects[0].style, RenderStyle())
        self.assertEqual(scene.objects[1].style, style)

    def test_build_scene_requires_render_references_for_placed_bricks(self) -> None:
        state = self._make_state()

        with self.assertRaises(MissingRenderReferenceError):
            AssemblyRenderSceneBuilder().build_scene(
                state,
                AssemblyRenderSceneSpec(
                    background=self.background,
                    render_references={},
                ),
            )

    def _make_state(self) -> AssemblyState:
        return AssemblyState(
            brick_instances={
                self.first_instance.id: self.first_instance,
                self.second_instance.id: self.second_instance,
            },
            assembly_parts={
                self.main_part_id: AssemblyPart(
                    self.main_part_id,
                    {self.first_instance.id},
                ),
                self.other_part_id: AssemblyPart(
                    self.other_part_id,
                    {self.second_instance.id},
                ),
            },
            brick_instance_transforms={
                self.first_instance.id: self.first_transform,
                self.second_instance.id: self.second_transform,
            },
            brick_instance_assembly_parts={
                self.first_instance.id: self.main_part_id,
                self.second_instance.id: self.other_part_id,
            },
        )

    def _make_instance(self, value: str) -> BrickInstance:
        return BrickInstance(
            BrickInstanceId(value),
            BrickInstanceSpec(
                model=ModelReference(f"bricks/{value}.3mf"),
                connections=(),
            ),
        )

    def _render_references(self):
        return {
            self.first_instance.id: BrickRenderReference(
                model=self.first_instance.spec.model,
                materialization=self.materialization,
            ),
            self.second_instance.id: BrickRenderReference(
                model=self.second_instance.spec.model,
                materialization=self.materialization,
            ),
        }

    def _mm(self, value: str) -> Number:
        return Number(decimal.Decimal(value), Unit.MILLIMETERS)
