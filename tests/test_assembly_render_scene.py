import decimal
import unittest

from bricklib_assembly.brick import BrickInstance, BrickInstanceSpec
from bricklib_assembly.state import (
    AssemblyState,
    Subassembly,
)
from bricklib_core.colors.model import RgbaColor, RgbColor
from bricklib_core.geometry.primitives.quantity import Distance, DistanceUnit
from bricklib_core.geometry.primitives.transformation import (
    IdentityStep,
    Transformation,
    TranslationStep,
)
from bricklib_core.geometry.primitives.vector import DistanceVector
from bricklib_core.ids.assembly import BrickInstanceId, SubassemblyId
from bricklib_core.ids.asset_library import MaterialId
from bricklib_core.models.reference import FileModelReference
from bricklib_rendering.converters.render_reference import BrickRenderReference
from bricklib_rendering.materialization import SingleRenderMaterial
from bricklib_rendering.scene import (
    EdgeStyle,
    Faded,
    FixedEdgeShading,
    RenderObject,
    RenderStyle,
)
from bricklib_scenes.assembly_to_rendering import (
    AssemblyRenderSceneBuilder,
    AssemblyRenderSceneSpec,
    MissingRenderReferenceError,
)


class AssemblyRenderSceneBuilderTest(unittest.TestCase):
    def setUp(self) -> None:
        self.materialization = SingleRenderMaterial(MaterialId("red"))
        self.main_part_id = SubassemblyId("main")
        self.other_part_id = SubassemblyId("other")
        self.first_model_offset = self._translation_transform("0", "0", "5")
        self.first_instance = self._make_instance(
            "first",
            model_offset=self.first_model_offset,
        )
        self.second_instance = self._make_instance("second")
        self.first_transform = Transformation((IdentityStep(),))
        self.second_transform = self._translation_transform("20", "0", "0")
        self.background = RgbaColor(0.95, 0.95, 0.95)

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
                    transform=Transformation(
                        (*self.first_model_offset.steps, *self.first_transform.steps)
                    ),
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

    def test_build_scene_can_filter_by_subassembly(self) -> None:
        state = self._make_state()

        scene = AssemblyRenderSceneBuilder().build_scene(
            state,
            AssemblyRenderSceneSpec(
                background=self.background,
                render_references=self._render_references(),
                subassembly_id=self.main_part_id,
            ),
        )

        self.assertEqual(
            scene.objects,
            (
                RenderObject(
                    id=self.first_instance.id.value,
                    model=self.first_instance.spec.model,
                    materialization=self.materialization,
                    transform=Transformation(
                        (*self.first_model_offset.steps, *self.first_transform.steps)
                    ),
                    style=RenderStyle(),
                ),
            ),
        )

    def test_build_scene_applies_style_overrides_by_brick_instance_id(self) -> None:
        state = self._make_state()
        style = RenderStyle(
            emphasis=Faded(RgbColor(1.0, 0.0, 0.0), 1.0),
            edge_style=EdgeStyle(FixedEdgeShading(RgbaColor(0.0, 0.0, 0.0))),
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
            subassemblies={
                self.main_part_id: Subassembly(
                    self.main_part_id,
                    {self.first_instance.id},
                ),
                self.other_part_id: Subassembly(
                    self.other_part_id,
                    {self.second_instance.id},
                ),
            },
            brick_instance_transforms={
                self.first_instance.id: self.first_transform,
                self.second_instance.id: self.second_transform,
            },
            brick_instance_subassemblies={
                self.first_instance.id: self.main_part_id,
                self.second_instance.id: self.other_part_id,
            },
        )

    def _make_instance(
        self,
        value: str,
        model_offset: Transformation | None = None,
    ) -> BrickInstance:
        return BrickInstance(
            BrickInstanceId(value),
            BrickInstanceSpec(
                model=FileModelReference(f"bricks/{value}.3mf"),
                connections=(),
                model_offset=model_offset or Transformation(()),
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

    def _mm(self, value: str) -> Distance:
        return Distance(decimal.Decimal(value), DistanceUnit.MILLIMETERS)

    def _translation_transform(self, dx: str, dy: str, dz: str) -> Transformation:
        return Transformation(
            (TranslationStep(DistanceVector(self._mm(dx), self._mm(dy), self._mm(dz))),)
        )
