import decimal
import types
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
from bricklib.geometry.primitives.transformation import (
    ComplexTransformation,
    Rotation,
    Translation,
)
from bricklib.geometry.primitives.vector import DirectionVector, DistanceVector
from bricklib.ids.asset_library import MaterialId
from bricklib.models.reference import ModelReference
from bricklib.rendering.backends.trimesh_pyrender import TrimeshPyrenderRenderer
from bricklib.rendering.backends.trimesh_pyrender.dependencies import (
    TrimeshPyrenderDependencies,
)
from bricklib.rendering.backends.trimesh_pyrender.material import (
    RenderMaterialResolver,
    ResolvedPbrMaterial,
)
from bricklib.rendering.backends.trimesh_pyrender.matrix import (
    apply_matrix_to_point,
    transformation_to_matrix,
)
from bricklib.rendering.backends.trimesh_pyrender.model_cache import TrimeshModelCache
from bricklib.rendering.backends.trimesh_pyrender.renderer import (
    _effective_edge_style,
    _feature_edge_geometry,
    _feature_edges,
    _make_edge_material,
    _make_edge_mesh,
    _relative_edge_color,
    _shared_mesh_edge_keys,
)
from bricklib.rendering.errors import UnsupportedRenderMaterialError
from bricklib.rendering.material import Color, RenderMaterial, RenderMaterialLibrary
from bricklib.rendering.materialization import MultiRenderMaterial, SingleRenderMaterial
from bricklib.rendering.renderer import Renderer
from bricklib.rendering.scene import (
    EdgeStyle,
    Faded,
    FixedEdgeShading,
    NaturalChamferShading,
    NoEdgeShading,
    RelativeEdgeShading,
    RenderStyle,
    Transparent,
)


class TrimeshPyrenderBackendTest(unittest.TestCase):
    def test_renderer_is_concrete_renderer_without_importing_backend_dependencies(
        self,
    ) -> None:
        renderer = TrimeshPyrenderRenderer(
            model_base_path=".",
            material_library=RenderMaterialLibrary({}),
        )

        self.assertIsInstance(renderer, Renderer)

    def test_model_cache_converts_loaded_scene_to_millimeters(self) -> None:
        loaded_scene = _FakeScene()
        dependencies = TrimeshPyrenderDependencies(
            numpy=None,
            pillow_image=None,
            pyrender=None,
            trimesh=types.SimpleNamespace(
                Scene=_FakeScene,
                Trimesh=_FakeMesh,
                load=lambda *_args, **_kwargs: loaded_scene,
            ),
        )

        result = TrimeshModelCache(".", dependencies=dependencies).load(
            ModelReference("brick.3mf")
        )

        self.assertEqual(loaded_scene.converted_units, ["millimeters"])
        self.assertIsInstance(result, _FakeScene)

    def test_transformation_matrix_applies_complex_transformations_in_order(
        self,
    ) -> None:
        transformation = ComplexTransformation(
            [
                Translation(
                    DistanceVector(self._mm("1"), self._mm("0"), self._mm("0"))
                ),
                Rotation(
                    Axis(
                        Point(self._mm("0"), self._mm("0"), self._mm("0")),
                        DirectionVector(
                            self._none("0"),
                            self._none("0"),
                            self._none("1"),
                        ),
                    ),
                    self._degrees("90"),
                ),
            ]
        )

        point = apply_matrix_to_point(
            transformation_to_matrix(transformation),
            (0.0, 0.0, 0.0),
        )

        self.assertAlmostEqual(point[0], 0.0)
        self.assertAlmostEqual(point[1], 1.0)
        self.assertAlmostEqual(point[2], 0.0)

    def test_material_resolver_applies_transparent_emphasis(self) -> None:
        material_id = MaterialId("red")
        resolver = RenderMaterialResolver(
            RenderMaterialLibrary(
                {
                    material_id: RenderMaterial(
                        color=Color(1.0, 0.0, 0.0, alpha=0.8),
                        opacity=0.5,
                    )
                }
            )
        )

        material = resolver.resolve(
            SingleRenderMaterial(material_id),
            RenderStyle(Transparent(0.5)),
        )

        self.assertEqual(material.rgba, (1.0, 0.0, 0.0, 0.2))

    def test_material_resolver_applies_faded_emphasis(self) -> None:
        material_id = MaterialId("red")
        resolver = RenderMaterialResolver(
            RenderMaterialLibrary(
                {
                    material_id: RenderMaterial(
                        color=Color(1.0, 0.0, 0.0, alpha=0.8),
                        opacity=0.5,
                    )
                }
            )
        )

        material = resolver.resolve(
            SingleRenderMaterial(material_id),
            RenderStyle(Faded(Color(0.0, 1.0, 0.0, alpha=0.6), 1.0)),
        )

        self.assertEqual(material.rgba, (0.0, 1.0, 0.0, 0.3))

    def test_material_resolver_supports_named_model_parts(self) -> None:
        first_id = MaterialId("first")
        second_id = MaterialId("second")
        resolver = RenderMaterialResolver(
            RenderMaterialLibrary(
                {
                    first_id: RenderMaterial(Color(1.0, 0.0, 0.0)),
                    second_id: RenderMaterial(Color(0.0, 0.0, 1.0)),
                }
            )
        )

        material = resolver.resolve(
            MultiRenderMaterial(
                [
                    MultiRenderMaterial.MaterializedPart("first-part", first_id),
                    MultiRenderMaterial.MaterializedPart("second-part", second_id),
                ]
            ),
            RenderStyle(),
            part_id="second-part",
        )

        self.assertEqual(material.rgba, (0.0, 0.0, 1.0, 1.0))
        with self.assertRaises(UnsupportedRenderMaterialError):
            resolver.resolve(
                MultiRenderMaterial(
                    [MultiRenderMaterial.MaterializedPart("first-part", first_id)]
                ),
                RenderStyle(),
                part_id="missing",
            )

    def test_feature_edges_include_creases_and_optional_boundaries(self) -> None:
        mesh = types.SimpleNamespace(
            face_adjacency_edges=[(0, 1), (1, 2)],
            face_adjacency_angles=[0.1, 1.0],
            edges_unique=[(0, 1), (1, 2), (2, 3)],
        )

        self.assertEqual(
            _feature_edges(
                mesh,
                EdgeStyle(
                    FixedEdgeShading(Color(0.0, 0.0, 0.0)),
                    crease_angle_degrees=30,
                ),
            ),
            [(1, 2), (2, 3)],
        )
        self.assertEqual(
            _feature_edges(
                mesh,
                EdgeStyle(
                    FixedEdgeShading(Color(0.0, 0.0, 0.0)),
                    crease_angle_degrees=30,
                    include_boundary_edges=False,
                ),
            ),
            [(1, 2)],
        )

    def test_feature_edge_lines_are_offset_along_adjacent_surface_normals(
        self,
    ) -> None:
        mesh = types.SimpleNamespace(
            vertices=[(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)],
            faces=[(0, 1, 2), (1, 0, 3)],
            face_normals=[(0, 0, 1), (0, 1, 0)],
            face_adjacency_edges=[(0, 1)],
            face_adjacency_angles=[1.0],
            edges_unique=[(0, 1)],
        )

        positions, normals, indices = _feature_edge_geometry(
            mesh,
            EdgeStyle(
                NaturalChamferShading(),
                crease_angle_degrees=30,
                include_boundary_edges=False,
                surface_offset_mm=2**0.5,
            ),
        )

        self.assertEqual(indices, [(0, 1)])
        self.assertAlmostEqual(positions[0][0], 0.0)
        self.assertAlmostEqual(positions[0][1], 1.0)
        self.assertAlmostEqual(positions[0][2], 1.0)
        self.assertAlmostEqual(positions[1][0], 1.0)
        self.assertAlmostEqual(positions[1][1], 1.0)
        self.assertAlmostEqual(positions[1][2], 1.0)
        self.assertAlmostEqual(normals[0][0], 0.0)
        self.assertAlmostEqual(normals[0][1], 2**-0.5)
        self.assertAlmostEqual(normals[0][2], 2**-0.5)
        self.assertEqual(normals[0], normals[1])

    def test_feature_edge_width_creates_strip_without_implicit_offset(self) -> None:
        mesh = types.SimpleNamespace(
            vertices=[(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)],
            faces=[(0, 1, 2), (1, 0, 3)],
            face_normals=[(0, 0, 1), (0, 1, 0)],
            face_adjacency_edges=[(0, 1)],
            face_adjacency_angles=[1.0],
            edges_unique=[(0, 1)],
        )

        positions, normals, indices = _feature_edge_geometry(
            mesh,
            EdgeStyle(
                NaturalChamferShading(),
                crease_angle_degrees=30,
                include_boundary_edges=False,
                surface_offset_mm=0.0,
                width_mm=2**0.5,
            ),
        )

        self.assertEqual(indices, [(0, 1, 2), (2, 1, 3)])
        self.assertEqual(len(normals), 4)
        self.assertAlmostEqual(positions[0][1], 0.5)
        self.assertAlmostEqual(positions[0][2], -0.5)
        self.assertAlmostEqual(positions[1][1], -0.5)
        self.assertAlmostEqual(positions[1][2], 0.5)

    def test_feature_edges_render_shared_object_part_edges_on_own_side(self) -> None:
        first = _loaded_mesh_with_edges(
            vertices=[(0, 0, 0), (1, 0, 0), (0, 1, 0)],
            edges=[(0, 1), (1, 2)],
        )
        second = _loaded_mesh_with_edges(
            vertices=[(1, 0, 0), (0, 0, 0), (1, 1, 0)],
            edges=[(0, 1), (1, 2)],
        )

        shared_edges = _shared_mesh_edge_keys((first, second))
        positions, _normals, indices = _feature_edge_geometry(
            first.mesh,
            EdgeStyle(
                FixedEdgeShading(Color(0.0, 0.0, 0.0)),
                surface_offset_mm=0.0,
                width_mm=0.2,
            ),
            shared_edges,
        )

        self.assertEqual(shared_edges, {((0.0, 0.0, 0.0), (1.0, 0.0, 0.0))})
        self.assertEqual(len(positions), 8)
        self.assertEqual(indices, [(0, 1, 2), (2, 1, 3), (4, 5, 6), (6, 5, 7)])
        self.assertEqual(positions[0], (0.0, 0.0, 0.0))
        self.assertAlmostEqual(positions[1][0], 0.0)
        self.assertAlmostEqual(positions[1][1], 0.2)
        self.assertEqual(positions[2], (1.0, 0.0, 0.0))
        self.assertAlmostEqual(positions[3][0], 1.0)
        self.assertAlmostEqual(positions[3][1], 0.2)

    def test_edge_mesh_marks_primitives_for_depth_bias(self) -> None:
        mesh = types.SimpleNamespace(
            vertices=[(0, 0, 0), (1, 0, 0), (0, 1, 0)],
            faces=[(0, 1, 2)],
            face_normals=[(0, 0, 1)],
            face_adjacency_edges=[],
            face_adjacency_angles=[],
            edges_unique=[(0, 1)],
        )
        dependencies = TrimeshPyrenderDependencies(
            numpy=types.SimpleNamespace(asarray=lambda value, dtype=None: value),
            pillow_image=None,
            pyrender=types.SimpleNamespace(
                MetallicRoughnessMaterial=_FakeMaterial,
                Primitive=_FakePrimitive,
                Mesh=_FakePyrenderMesh,
            ),
            trimesh=None,
        )

        edge_mesh = _make_edge_mesh(
            mesh,
            EdgeStyle(
                FixedEdgeShading(Color(0.0, 0.0, 0.0)),
                surface_offset_mm=0.0,
                width_mm=0.2,
            ),
            ResolvedPbrMaterial((1.0, 1.0, 1.0, 1.0)),
            dependencies,
        )

        self.assertEqual(edge_mesh.primitives[0].mode, 4)
        self.assertEqual(
            edge_mesh.primitives[0]._bricklib_edge_depth_bias,
            (-1.0, -1.0),
        )

    def test_no_edge_shading_suppresses_edge_geometry(self) -> None:
        mesh = types.SimpleNamespace(
            vertices=[(0, 0, 0), (1, 0, 0), (0, 1, 0)],
            faces=[(0, 1, 2)],
            face_normals=[(0, 0, 1)],
            face_adjacency_edges=[],
            face_adjacency_angles=[],
            edges_unique=[(0, 1)],
        )
        dependencies = TrimeshPyrenderDependencies(
            numpy=types.SimpleNamespace(asarray=lambda value, dtype=None: value),
            pillow_image=None,
            pyrender=types.SimpleNamespace(
                MetallicRoughnessMaterial=_FakeMaterial,
                Primitive=_FakePrimitive,
                Mesh=_FakePyrenderMesh,
            ),
            trimesh=None,
        )
        edge_style = EdgeStyle(NoEdgeShading())

        self.assertEqual(_feature_edges(mesh, edge_style), [])
        self.assertEqual(_feature_edge_geometry(mesh, edge_style), ([], [], []))
        self.assertIsNone(
            _make_edge_mesh(
                mesh,
                edge_style,
                ResolvedPbrMaterial((1.0, 1.0, 1.0, 1.0)),
                dependencies,
            )
        )

    def test_object_edge_style_overrides_scene_preset_edge_style(self) -> None:
        preset_style = EdgeStyle(FixedEdgeShading(Color(0.0, 0.0, 0.0)))
        object_style = EdgeStyle(NoEdgeShading())

        self.assertEqual(
            _effective_edge_style(
                types.SimpleNamespace(style=RenderStyle()),
                types.SimpleNamespace(edge_style=preset_style),
            ),
            preset_style,
        )
        self.assertEqual(
            _effective_edge_style(
                types.SimpleNamespace(style=RenderStyle(edge_style=object_style)),
                types.SimpleNamespace(edge_style=preset_style),
            ),
            object_style,
        )

    def test_relative_edge_color_darkens_or_lightens_resolved_object_color(
        self,
    ) -> None:
        dark = _relative_edge_color((0.2, 0.5, 0.8, 0.4), -0.25)
        light = _relative_edge_color((0.2, 0.5, 0.8, 0.4), 0.25)

        self.assertEqual(dark[3], 0.4)
        self.assertAlmostEqual(dark[0], 0.1)
        self.assertAlmostEqual(dark[1], 0.25)
        self.assertAlmostEqual(dark[2], 0.4)
        self.assertEqual(light[3], 0.4)
        self.assertAlmostEqual(light[0], 0.6)
        self.assertAlmostEqual(light[1], 0.75)
        self.assertAlmostEqual(light[2], 0.9)

    def test_edge_shading_selects_unlit_outline_or_lit_chamfer_material(
        self,
    ) -> None:
        dependencies = TrimeshPyrenderDependencies(
            numpy=None,
            pillow_image=None,
            pyrender=types.SimpleNamespace(MetallicRoughnessMaterial=_FakeMaterial),
            trimesh=None,
        )
        object_material = ResolvedPbrMaterial((0.2, 0.5, 0.8, 0.4))

        relative_material, naturally_shaded = _make_edge_material(
            EdgeStyle(RelativeEdgeShading(-0.25)),
            object_material,
            dependencies,
        )
        natural_material, natural_is_shaded = _make_edge_material(
            EdgeStyle(NaturalChamferShading()),
            object_material,
            dependencies,
        )

        self.assertFalse(naturally_shaded)
        self.assertEqual(relative_material.baseColorFactor, (0.0, 0.0, 0.0, 0.4))
        self.assertTrue(relative_material.doubleSided)
        self.assertTrue(natural_is_shaded)
        self.assertEqual(natural_material.baseColorFactor, object_material.rgba)

    def _mm(self, value: str) -> Distance:
        return Distance(decimal.Decimal(value), DistanceUnit.MILLIMETERS)

    def _degrees(self, value: str) -> Angle:
        return Angle(decimal.Decimal(value), AngleUnit.DEGREES)

    def _none(self, value: str) -> Number:
        return Number(decimal.Decimal(value))


class _FakeScene:
    def __init__(self) -> None:
        self.converted_units: list[str] = []

    def convert_units(self, desired: str) -> "_FakeScene":
        self.converted_units.append(desired)
        return self

    def copy(self) -> "_FakeScene":
        return self


class _FakeMesh:
    pass


class _FakeMaterial:
    def __init__(self, **properties) -> None:
        self.__dict__.update(properties)


class _FakePrimitive:
    def __init__(self, **properties) -> None:
        self.__dict__.update(properties)


class _FakePyrenderMesh:
    def __init__(self, primitives) -> None:
        self.primitives = primitives


def _loaded_mesh_with_edges(
    vertices: list[tuple[int, int, int]],
    edges: list[tuple[int, int]],
):
    return types.SimpleNamespace(
        mesh=types.SimpleNamespace(
            vertices=vertices,
            edges_unique=edges,
            face_adjacency_edges=[],
            face_adjacency_angles=[],
            faces=[tuple(range(len(vertices)))],
            face_normals=[(0, 0, 1)],
        )
    )
