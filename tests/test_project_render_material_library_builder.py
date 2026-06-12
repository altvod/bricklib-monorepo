import unittest

from bricklib.asset_library.material import (
    Material,
    MaterialId,
    MaterialRepresentation,
    MaterialType,
    MaterialVendorInfo,
)
from bricklib.asset_library.model import AssetLibrary
from bricklib.colors.model import RgbColor
from bricklib.project.render_material_library_builder import (
    DuplicateMaterialDefinitionError,
    InvalidMaterialColorError,
    InvalidMaterialOpacityError,
    ProjectRenderMaterialLibraryBuilder,
)
from bricklib.rendering.material import RenderMaterial, RenderMaterialLibrary


class ProjectRenderMaterialLibraryBuilderTest(unittest.TestCase):
    def test_build_library_converts_material_colors_and_opacity(self) -> None:
        registry = self._registry(
            self._material(
                "mixed", RgbColor(204 / 255, 51 / 255, 102 / 255), opacity=0.4
            ),
            self._material("black", RgbColor(0.0, 0.0, 0.0)),
            self._material("white", RgbColor(1.0, 1.0, 1.0)),
        )

        library = ProjectRenderMaterialLibraryBuilder(registry).build_library()

        self.assertEqual(
            library,
            RenderMaterialLibrary(
                {
                    MaterialId("mixed"): RenderMaterial(
                        color=RgbColor(204 / 255, 51 / 255, 102 / 255),
                        opacity=0.4,
                    ),
                    MaterialId("black"): RenderMaterial(RgbColor(0.0, 0.0, 0.0)),
                    MaterialId("white"): RenderMaterial(RgbColor(1.0, 1.0, 1.0)),
                }
            ),
        )

    def test_build_library_rejects_invalid_color_channel(self) -> None:
        registry = self._registry(self._material("invalid", RgbColor(1.2, 0.0, 0.0)))

        with self.assertRaises(InvalidMaterialColorError):
            ProjectRenderMaterialLibraryBuilder(registry).build_library()

    def test_build_library_rejects_invalid_opacity(self) -> None:
        registry = self._registry(
            self._material("invalid", RgbColor(0.8, 0.2, 0.4), opacity=1.1)
        )

        with self.assertRaises(InvalidMaterialOpacityError):
            ProjectRenderMaterialLibraryBuilder(registry).build_library()

    def test_build_library_rejects_duplicate_material_ids(self) -> None:
        registry = self._registry(
            self._material("duplicate", RgbColor(0.0, 0.0, 0.0)),
            self._material("duplicate", RgbColor(1.0, 1.0, 1.0)),
        )

        with self.assertRaises(DuplicateMaterialDefinitionError):
            ProjectRenderMaterialLibraryBuilder(registry).build_library()

    def _registry(self, *materials: Material) -> AssetLibrary:
        return AssetLibrary(
            connection_primitives=[],
            connection_ports=[],
            brick_geometries=[],
            materials=list(materials),
            materialized_bricks=[],
            camera_presets=[],
            lighting_presets=[],
            variable_definitions=[],
        )

    def _material(
        self,
        value: str,
        color: RgbColor,
        opacity: float = 1.0,
    ) -> Material:
        return Material(
            id=MaterialId(value),
            type=MaterialType("generic"),
            vendor_info=MaterialVendorInfo(None, None, None),
            representation=MaterialRepresentation(
                color,
                opacity=opacity,
            ),
        )
