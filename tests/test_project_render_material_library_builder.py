import unittest

from bricklib.project.model.registry import ProjectRegistry
from bricklib.project.render_material_library_builder import (
    DuplicateMaterialDefinitionError,
    InvalidMaterialColorError,
    InvalidMaterialOpacityError,
    ProjectRenderMaterialLibraryBuilder,
)
from bricklib.registry.material import (
    Material,
    MaterialColor,
    MaterialId,
    MaterialRepresentation,
    MaterialType,
    MaterialVendorInfo,
)
from bricklib.rendering.material import Color, RenderMaterial, RenderMaterialLibrary


class ProjectRenderMaterialLibraryBuilderTest(unittest.TestCase):
    def test_build_library_converts_material_colors_and_opacity(self) -> None:
        registry = self._registry(
            self._material("mixed", "#cc3366", opacity=0.4),
            self._material("black", "#000000"),
            self._material("white", "#ffffff"),
        )

        library = ProjectRenderMaterialLibraryBuilder(registry).build_library()

        self.assertEqual(
            library,
            RenderMaterialLibrary(
                {
                    MaterialId("mixed"): RenderMaterial(
                        color=Color(204 / 255, 51 / 255, 102 / 255),
                        opacity=0.4,
                    ),
                    MaterialId("black"): RenderMaterial(Color(0.0, 0.0, 0.0)),
                    MaterialId("white"): RenderMaterial(Color(1.0, 1.0, 1.0)),
                }
            ),
        )

    def test_build_library_rejects_invalid_hex_color(self) -> None:
        registry = self._registry(self._material("invalid", "#12345"))

        with self.assertRaises(InvalidMaterialColorError):
            ProjectRenderMaterialLibraryBuilder(registry).build_library()

    def test_build_library_rejects_invalid_opacity(self) -> None:
        registry = self._registry(self._material("invalid", "#cc3366", opacity=1.1))

        with self.assertRaises(InvalidMaterialOpacityError):
            ProjectRenderMaterialLibraryBuilder(registry).build_library()

    def test_build_library_rejects_duplicate_material_ids(self) -> None:
        registry = self._registry(
            self._material("duplicate", "#000000"),
            self._material("duplicate", "#ffffff"),
        )

        with self.assertRaises(DuplicateMaterialDefinitionError):
            ProjectRenderMaterialLibraryBuilder(registry).build_library()

    def _registry(self, *materials: Material) -> ProjectRegistry:
        return ProjectRegistry(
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
        hexadecimal: str,
        opacity: float = 1.0,
    ) -> Material:
        return Material(
            id=MaterialId(value),
            type=MaterialType("generic"),
            vendor_info=MaterialVendorInfo(None, None, None),
            representation=MaterialRepresentation(
                MaterialColor(hexadecimal),
                opacity=opacity,
            ),
        )
