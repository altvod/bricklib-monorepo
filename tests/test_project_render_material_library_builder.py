import unittest
from dataclasses import replace

from bricklib_assets.asset_library.material import (
    Material,
    MaterialId,
    MaterialRepresentation,
    MaterialSpeck,
    MaterialType,
    MaterialVendorInfo,
    PrintDirection,
    PrintLayers,
    SurfaceTexture,
    Transmission,
)
from bricklib_assets.asset_library.model import AssetLibrary
from bricklib_core.colors.model import RgbColor
from bricklib_rendering.material import (
    RenderMaterial,
    RenderMaterialLibrary,
    RenderPrintLayers,
    RenderSpeck,
    RenderSurfaceTexture,
    RenderTransmission,
)
from bricklib_workspace.project.render_material_library_builder import (
    DuplicateMaterialDefinitionError,
    InvalidMaterialCoefficientError,
    InvalidMaterialColorError,
    InvalidMaterialOpacityError,
    ProjectRenderMaterialLibraryBuilder,
)


class ProjectRenderMaterialLibraryBuilderTest(unittest.TestCase):
    def test_build_library_converts_material_render_properties(self) -> None:
        registry = self._registry(
            self._material(
                "mixed",
                RgbColor(204 / 255, 51 / 255, 102 / 255),
                opacity=0.4,
                metallic=0.25,
                roughness=0.8,
                specks=(MaterialSpeck(RgbColor(1, 0, 0), 0.2, 0.1),),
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
                        metallic=0.25,
                        roughness=0.8,
                        specks=(RenderSpeck(RgbColor(1, 0, 0), 0.2, 0.1),),
                    ),
                    MaterialId("black"): RenderMaterial(RgbColor(0.0, 0.0, 0.0)),
                    MaterialId("white"): RenderMaterial(RgbColor(1.0, 1.0, 1.0)),
                }
            ),
        )

    def test_transmission_does_not_enable_opaque_pla_grain_or_override_opacity(self):
        material = self._material("ice", RgbColor(0.7, 0.9, 1))

        def resolve(weight, opacity=1, layers=None):
            asset = replace(
                material,
                type=MaterialType("pla"),
                representation=replace(
                    material.representation,
                    opacity=opacity,
                    print_layers=layers,
                    specular_strength=0.63,
                    bevel_radius_mm=0,
                    transmission=Transmission(weight, 1.49, 0.2, haze=0.25),
                ),
            )
            library = ProjectRenderMaterialLibraryBuilder(
                self._registry(asset)
            ).build_library()
            return library.materials[asset.id]

        self.assertIsNone(resolve(0.92).surface_texture)
        self.assertEqual(
            resolve(0.92).transmission, RenderTransmission(0.92, 1.49, haze=0.25)
        )
        self.assertEqual(resolve(0).specular_strength, 0.63)
        self.assertEqual(resolve(0).bevel_radius_mm, 0)
        self.assertEqual(resolve(0.92, 0.45).opacity, 0.45)
        self.assertEqual(resolve(0.92).print_layers, RenderPrintLayers(0.2))
        self.assertIsNone(resolve(0.92, layers=PrintLayers(enabled=False)).print_layers)
        self.assertIsNone(resolve(0.92, layers=PrintLayers(strength=0)).print_layers)
        self.assertIsNone(resolve(0).print_layers)
        self.assertEqual(
            resolve(0, layers=PrintLayers(strength=5)).print_layers.strength, 5
        )
        with self.assertRaises(InvalidMaterialCoefficientError):
            resolve(0, layers=PrintLayers(strength=5.01))
        opaque = resolve(0, layers=PrintLayers(direction="x", strength=0.4))
        self.assertEqual(
            opaque.print_layers, RenderPrintLayers(0.2, 0.4, (1.0, 0.0, 0.0))
        )
        tilted = resolve(0, layers=PrintLayers(direction=PrintDirection(0, -3, 4)))
        self.assertEqual(tilted.print_layers.direction, (0, -0.6, 0.8))
        self.assertIsNotNone(opaque.surface_texture)
        self.assertIsNone(resolve(0).transmission)
        self.assertIsNotNone(resolve(0).surface_texture)
        with self.assertRaises(InvalidMaterialCoefficientError):
            resolve(-1)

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

    def test_build_library_rejects_invalid_material_coefficients(self) -> None:
        with self.assertRaises(InvalidMaterialCoefficientError):
            ProjectRenderMaterialLibraryBuilder(
                self._registry(
                    self._material(
                        "invalid",
                        RgbColor(0.8, 0.2, 0.4),
                        metallic=1.1,
                    )
                )
            ).build_library()

        with self.assertRaises(InvalidMaterialCoefficientError):
            ProjectRenderMaterialLibraryBuilder(
                self._registry(
                    self._material(
                        "invalid",
                        RgbColor(0.8, 0.2, 0.4),
                        roughness=-0.1,
                    )
                )
            ).build_library()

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

    def test_grain_defaults_only_for_opaque_pla_and_can_be_overridden(self):
        def resolve(kind, opacity=1, texture=None):
            material = self._material("sample", RgbColor(1, 1, 1), opacity=opacity)
            material = replace(
                material,
                type=MaterialType(kind),
                representation=replace(
                    material.representation, surface_texture=texture
                ),
            )
            library = ProjectRenderMaterialLibraryBuilder(
                self._registry(material)
            ).build_library()
            return library.materials[material.id].surface_texture

        self.assertEqual(
            resolve("PLA"), RenderSurfaceTexture(0.15, 0.055, 0.055, 0.045)
        )
        self.assertIsNone(resolve("pla", 0.5))
        self.assertIsNone(resolve("pla", texture=SurfaceTexture(enabled=False)))
        self.assertIsNone(resolve("generic"))
        self.assertEqual(
            resolve("generic", texture=SurfaceTexture(scale_mm=0.3)).scale_mm, 0.3
        )

    def _material(
        self,
        value: str,
        color: RgbColor,
        opacity: float = 1.0,
        metallic: float = 0.0,
        roughness: float = 0.65,
        specks: tuple[MaterialSpeck, ...] = (),
    ) -> Material:
        return Material(
            id=MaterialId(value),
            type=MaterialType("generic"),
            vendor_info=MaterialVendorInfo(None, None, None),
            representation=MaterialRepresentation(
                color,
                opacity=opacity,
                metallic=metallic,
                roughness=roughness,
                specks=specks,
            ),
        )
