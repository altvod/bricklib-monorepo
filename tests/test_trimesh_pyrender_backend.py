import ctypes
import decimal
import os
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
import trimesh

from bricklib_core.colors.model import RgbaColor, RgbColor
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
from bricklib_core.ids.asset_library import MaterialId
from bricklib_core.models.reference import FileModelReference
from bricklib_rendering.errors import (
    RenderBackendError,
    UnsupportedRenderGeometryError,
    UnsupportedRenderMaterialError,
)
from bricklib_rendering.lighting import AmbientLight, DirectionalLight, PointLight
from bricklib_rendering.material import (
    RenderMaterial,
    RenderMaterialLibrary,
    RenderSpeck,
)
from bricklib_rendering.materialization import MultiRenderMaterial, SingleRenderMaterial
from bricklib_rendering.renderer import Renderer
from bricklib_rendering.scene import (
    EdgeStyle,
    Faded,
    FixedEdgeShading,
    FloorSettings,
    NaturalChamferShading,
    NoEdgeShading,
    RelativeEdgeShading,
    RenderEnvironment,
    RenderStyle,
    ShadowSettings,
    Transparent,
)
from bricklib_rendering_pyrender.ambient import ambient_terms, install_ambient
from bricklib_rendering_pyrender.dependencies import (
    OpenGlPlatform,
    TrimeshPyrenderDependencies,
    pyopengl_platform_environment,
)
from bricklib_rendering_pyrender.finish import finish_geometry
from bricklib_rendering_pyrender.material import (
    RenderMaterialResolver,
    ResolvedPbrMaterial,
)
from bricklib_rendering_pyrender.matrix import (
    apply_matrix_to_point,
    transformation_to_matrix,
)
from bricklib_rendering_pyrender.model_cache import TrimeshModelCache
from bricklib_rendering_pyrender.model_inspection.trimesh import TrimeshModelInspector
from bricklib_rendering_pyrender.renderer import (
    TrimeshPyrenderRenderer,
    _ContextPrograms,
    _effective_edge_style,
    _feature_edge_geometry,
    _feature_edges,
    _format_pyrender_render_error,
    _make_edge_material,
    _make_edge_mesh,
    _make_floor_mesh,
    _make_offscreen_renderer,
    _native_opengl_context_initialization,
    _patch_numpy_removed_aliases,
    _patch_pyrender_draw_elements_instanced,
    _patch_pyrender_gl_generators,
    _relative_edge_color,
    _render_flags,
    _shared_mesh_edge_keys,
)
from bricklib_rendering_pyrender.shadows import (
    fitted_light_matrices,
    install_shadow_controls,
)


class TrimeshPyrenderBackendTest(unittest.TestCase):
    def test_finish_smooths_cylinder_walls_and_keeps_sharp_caps(self):
        cylinder = trimesh.creation.cylinder(radius=2, height=3, sections=64)
        normals, distances = finish_geometry(cylinder, np)
        caps = np.repeat(abs(cylinder.face_normals[:, 2]) > 0.9, 3)
        expected = cylinder.triangles.reshape(-1, 3).copy()
        expected[:, 2] = 0
        expected /= 2
        expected[caps] = np.repeat(cylinder.face_normals, 3, axis=0)[caps]
        np.testing.assert_allclose(normals, expected, atol=1e-6)
        # Each wall triangle touches one rim, with no bevel on the diagonal.
        wall = distances[~caps, :3].reshape(-1, 3, 3)
        self.assertTrue(np.all((wall == 0).sum(axis=(1, 2)) == 2))

    def test_finish_excludes_concave_edges_and_open_boundaries(self):
        mesh = trimesh.Trimesh(
            vertices=[[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]],
            faces=[[0, 1, 2], [1, 0, 3]],
            process=False,
        )
        normals, edges = finish_geometry(mesh, np)
        np.testing.assert_allclose(normals, np.repeat(mesh.face_normals, 3, axis=0))
        self.assertTrue((edges[:, :3] > 1).all())
        mesh = trimesh.Trimesh(mesh.vertices, mesh.faces[:, ::-1], process=False)
        _, edges = finish_geometry(mesh, np)
        self.assertEqual((edges[:, :3] == 0).sum(), 4)

    def test_ambient_controls_combine_per_light_in_linear_color(self):
        terms = ambient_terms(
            [
                AmbientLight(RgbColor(1, 0, 0), 0.25, 1, 0, 0),
                AmbientLight(RgbColor(0, 1, 0), 0.5, 0, 1),
                AmbientLight(RgbColor(0, 0, 1), 2, 0.5, 0.75),
            ],
            np,
        )
        base, hemisphere, occluded, cross, reflected, blocked = terms
        np.testing.assert_allclose(reflected, [0, 0.325, 0.65])
        np.testing.assert_allclose(blocked, [0, 0.325, 0.4875])
        np.testing.assert_allclose(base, [0.25, 0.5, 1])
        np.testing.assert_allclose(base - hemisphere, [0, 0.5, 0.5])
        np.testing.assert_allclose(base - occluded, [0.25, 0, 0.25])
        np.testing.assert_allclose(base - hemisphere - occluded + cross, [0, 0, 0.125])

    def test_ambient_depth_skipped_for_masks_and_unoccluded_lighting(self):
        renderer = Mock()
        forward = renderer._forward_pass
        backend = Mock(RenderFlags=types.SimpleNamespace(SEG=1, DEPTH_ONLY=2, FLAT=4))
        install_ambient(renderer, backend)
        scene = Mock(mesh_nodes=[])
        scene._bricklib_ambient = ambient_terms(
            [AmbientLight(RgbColor(1, 1, 1), 1)], np
        )
        for flag in (1, 2, 4):
            renderer._forward_pass(scene, flag)
        scene._bricklib_ambient = ambient_terms(
            [AmbientLight(RgbColor(1, 1, 1), 1, 0.6, 0)], np
        )
        renderer._forward_pass(scene, 0)
        backend.Texture.assert_not_called()
        self.assertEqual(forward.call_count, 4)

    def test_shadow_fit_ignores_floor_and_refreshes_for_moving_bricks(self):
        brick = types.SimpleNamespace(
            mesh=types.SimpleNamespace(
                is_visible=True, bounds=[[-2, -1, 0], [2, 1, 0]]
            ),
            pose=np.eye(4),
        )
        floor = types.SimpleNamespace(
            mesh=types.SimpleNamespace(is_visible=True, _bricklib_floor=True),
            pose=np.eye(4),
        )
        scene = types.SimpleNamespace(
            mesh_nodes=[brick, floor], get_pose=lambda node: node.pose
        )
        light = Mock(pose=np.eye(4))
        light.pose[:2, :2] = [[0, -1], [1, 0]]
        fallback = Mock()
        frame = fitted_light_matrices(scene, np, fallback)
        view, projection = frame(scene, light, 0)
        self.assertIs(frame(scene, light, 0)[0], view)
        # A rotated light swaps the two footprint axes, including for a flat mesh.
        corner = projection @ view @ [2, 1, 0, 1]
        np.testing.assert_allclose(corner, [1 / 1.02, -1 / 1.02, 0, 1])
        brick.pose[:3, 3] = [20, 10, 5]
        view, projection = fitted_light_matrices(scene, np, fallback)(scene, light, 0)
        np.testing.assert_allclose(projection @ view @ [20, 10, 5, 1], [0, 0, 0, 1])
        brick.mesh.is_visible = False
        self.assertIs(fitted_light_matrices(scene, np, fallback), fallback)

    def test_shadow_shader_composes_with_specks_and_leaves_depth_pass_alone(self):
        from importlib.util import find_spec

        shaders = Path(find_spec("pyrender").origin).parent / "shaders"
        backend = Mock()
        backend.get_program.side_effect = lambda *args: types.SimpleNamespace(
            _load=lambda name: (shaders / name).read_text()
        )
        cache = _ContextPrograms(backend)
        cache.specks = (1,)
        cache.grain = np.array([0.15, 0.05, 0.05, 0.04])
        defines = {"DIRECTIONAL_LIGHT_SHADOWS": 1, "TANGENT_LOC": 2}
        shader = cache.get_program("mesh.vert", "mesh.frag", defines=defines)
        source = shader._load("mesh.frag")
        self.assertIn("bricklibShadow(directional_lights[i].light_matrix", source)
        self.assertIn("speckled(base_color.rgb)", source)
        self.assertIn("surfaceNoise()", source)
        self.assertIn("grainFrame = mat3(N)", shader._load("mesh.vert"))
        self.assertIn("objectPosition = position;", shader._load("mesh.vert"))
        self.assertIn("indirectLight(n, base_color.rgb, metallic, roughness)", source)
        self.assertIn("studioReflection(shadingNormal", source)
        self.assertIn("edgeDistances = tangent.xyz", shader._load("mesh.vert"))
        self.assertIn("dFdx(edgeDistances)", source)
        self.assertIn("ambientOcclusion(normal)", source)
        depth = cache.get_program("mesh_depth.vert", "mesh_depth.frag", defines=defines)
        self.assertEqual(
            depth._load("mesh_depth.frag"), (shaders / "mesh_depth.frag").read_text()
        )

    def test_grain_uniforms_reuse_shaders_and_leave_plain_materials_untouched(self):
        backend = Mock()
        backend.get_program.side_effect = lambda *args: Mock()
        cache = _ContextPrograms(backend)
        plain = cache.get_program("mesh.vert", "mesh.frag")
        depth = cache.get_program("mesh_depth.vert", "mesh_depth.frag")
        cache.grain = np.array([0.15, 0.055, 0.055, 0.045])
        grain = cache.get_program("mesh.vert", "mesh.frag")
        self.assertIsNot(plain, grain)
        self.assertIs(depth, cache.get_program("mesh_depth.vert", "mesh_depth.frag"))
        cache.grain = np.array([0.45, 0, 0, 0.2])
        self.assertIs(grain, cache.get_program("mesh.vert", "mesh.frag"))
        self.assertIs(grain._bricklib_grain, cache.grain)
        cache.grain = None
        self.assertIs(plain, cache.get_program("mesh.vert", "mesh.frag"))

    def test_transmission_program_isolated_from_opaque_materials(self):
        backend = Mock()
        backend.get_program.side_effect = lambda *args: Mock()
        cache = _ContextPrograms(backend)
        plain = cache.get_program("mesh.vert", "mesh.frag")
        cache.transmission = True
        glass = cache.get_program("mesh.vert", "mesh.frag")
        self.assertIsNot(plain, glass)
        self.assertIs(glass, cache.get_program("mesh.vert", "mesh.frag"))
        cache.transmission = False
        self.assertIs(plain, cache.get_program("mesh.vert", "mesh.frag"))

    def test_transmission_composes_with_surface_shading_and_filtered_shadow_maps(self):
        from importlib.util import find_spec

        from bricklib_rendering_pyrender.transmission import (
            dielectric_f0,
            shadow_fraction,
        )

        self.assertAlmostEqual(dielectric_f0(1.5, 0.5), 0.04)
        self.assertAlmostEqual(dielectric_f0(1.5, 1), 0.08)
        self.assertEqual(dielectric_f0(1.47, 0), 0)

        shaders = Path(find_spec("pyrender").origin).parent / "shaders"
        backend = Mock()
        backend.get_program.side_effect = lambda *args: types.SimpleNamespace(
            _load=lambda name: (shaders / name).read_text()
        )
        cache = _ContextPrograms(backend)
        cache.layers = object()
        opaque = cache.get_program("mesh.vert", "mesh.frag")
        self.assertIn("printedNormal(n, relief.x)", opaque._load("mesh.frag"))
        self.assertIn("roughness += relief.y", opaque._load("mesh.frag"))
        self.assertIn("base_color.rgb *= 1.0 - relief.z", opaque._load("mesh.frag"))
        self.assertNotIn("opaqueColor", opaque._load("mesh.frag"))
        cache.layers = None
        self.assertNotIn(
            "printedNormal",
            cache.get_program("mesh.vert", "mesh.frag")._load("mesh.frag"),
        )
        cache.layers = object()
        cache.transmission = True
        cache.grain = np.array([0.15, 0.05, 0.05, 0.04])
        cache.specks = (1,)
        program = cache.get_program(
            "mesh.vert", "mesh.frag", defines={"TANGENT_LOC": 2}
        )
        source = program._load("mesh.frag")
        self.assertIn("printedNormal(n, relief.x)", source)
        self.assertIn("speckled(base_color.rgb)", source)
        self.assertIn("textureLod(opaqueColor", source)
        self.assertIn("uniform float transmissionHaze", source)
        self.assertIn("return lit + weight * (1.0 - fresnel) * transmitted", source)
        self.assertIn("vec3 dialectric_spec = vec3(dielectricF0)", source)
        self.assertIn("dot(position, printDirection)", program._load("mesh.vert"))
        self.assertIn("mat3(N) * printDirection", program._load("mesh.vert"))
        depth = cache.get_program("mesh_depth.vert", "mesh_depth.frag")
        self.assertIn("lightThrough", depth._load("mesh_depth.frag"))
        primitive = types.SimpleNamespace(
            material=types.SimpleNamespace(
                baseColorFactor=[1, 1, 1, 1], roughnessFactor=0, metallicFactor=0
            ),
            _bricklib_transmission=types.SimpleNamespace(weight=0.9, ior=1.5),
        )
        self.assertAlmostEqual(shadow_fraction(primitive), (0.9 * 0.96) ** 2)
        primitive.material.metallicFactor = 1
        self.assertEqual(shadow_fraction(primitive), 0)

    def test_shader_variants_are_scoped_to_one_context(self):
        backend = Mock()
        cache = _ContextPrograms(backend)
        for _ in range(200):
            cache.get_program("mesh.vert", "mesh.frag", defines={"lights": 1})
        backend.get_program.assert_called_once()
        cache.get_program("mesh.vert", "mesh.frag", defines={"lights": 2})
        cache.clear()
        backend.clear.assert_called_once()
        cache.get_program("mesh.vert", "mesh.frag", defines={"lights": 1})
        self.assertEqual(backend.get_program.call_count, 3)

    def test_speck_shader_is_isolated_from_plain_and_depth_passes(self):
        backend = Mock()
        backend.get_program.side_effect = lambda *args: Mock()
        cache = _ContextPrograms(backend)
        plain = cache.get_program("mesh.vert", "mesh.frag")
        depth = cache.get_program("mesh_depth.vert", "mesh_depth.frag")
        cache.specks = (1, 2)
        speckled = cache.get_program("mesh.vert", "mesh.frag")
        self.assertIsNot(plain, speckled)
        self.assertIs(depth, cache.get_program("mesh_depth.vert", "mesh_depth.frag"))
        cache.specks = (3, 4)
        self.assertIs(speckled, cache.get_program("mesh.vert", "mesh.frag"))
        self.assertEqual(speckled._bricklib_values, (3, 4))
        cache.specks = ()
        self.assertIs(plain, cache.get_program("mesh.vert", "mesh.frag"))

    def test_native_offscreen_renderer_retries_empty_display_list(self) -> None:
        renderer = object()
        offscreen_renderer = Mock(
            side_effect=[
                IndexError("list index out of range"),
                IndexError("list index out of range"),
                renderer,
            ]
        )
        dependencies = types.SimpleNamespace(
            pyrender=types.SimpleNamespace(OffscreenRenderer=offscreen_renderer)
        )
        output = types.SimpleNamespace(
            pixel_size=types.SimpleNamespace(width_px=1920, height_px=1080)
        )

        with patch("bricklib_rendering_pyrender.renderer.time.sleep"):
            result = _make_offscreen_renderer(
                output,
                dependencies,
                OpenGlPlatform.NATIVE,
            )

        self.assertIs(result, renderer)
        self.assertEqual(offscreen_renderer.call_count, 3)

    def test_native_offscreen_renderer_does_not_retry_unrelated_index_error(
        self,
    ) -> None:
        offscreen_renderer = Mock(side_effect=IndexError("unrelated"))
        dependencies = types.SimpleNamespace(
            pyrender=types.SimpleNamespace(OffscreenRenderer=offscreen_renderer)
        )
        output = types.SimpleNamespace(
            pixel_size=types.SimpleNamespace(width_px=1920, height_px=1080)
        )

        with self.assertRaisesRegex(IndexError, "unrelated"):
            _make_offscreen_renderer(
                output,
                dependencies,
                OpenGlPlatform.NATIVE,
            )

        self.assertEqual(offscreen_renderer.call_count, 1)

    def test_session_start_reports_native_display_failure(self) -> None:
        renderer = TrimeshPyrenderRenderer(
            model_base_path=".",
            material_library=RenderMaterialLibrary({}),
            opengl_platform=OpenGlPlatform.NATIVE,
        )

        with (
            patch(
                "bricklib_rendering_pyrender.renderer.TrimeshPyrenderRenderSession",
                side_effect=IndexError("list index out of range"),
            ),
            self.assertRaisesRegex(
                RenderBackendError,
                "native.*could not create an offscreen context",
            ),
        ):
            renderer.begin_session(Mock())

    def test_native_opengl_context_initialization_is_serialized(self) -> None:
        active = 0
        maximum_active = 0
        state_lock = threading.Lock()
        errors: list[Exception] = []

        def initialize() -> None:
            nonlocal active, maximum_active
            try:
                with _native_opengl_context_initialization(OpenGlPlatform.NATIVE):
                    with state_lock:
                        active += 1
                        maximum_active = max(maximum_active, active)
                    time.sleep(0.05)
                    with state_lock:
                        active -= 1
            except Exception as exc:  # pragma: no cover - assertion reports detail
                errors.append(exc)

        with tempfile.TemporaryDirectory() as temporary_directory:
            lock_file = Path(temporary_directory) / "native-opengl.lock"
            with patch.dict(
                os.environ,
                {"BRICKLIB_NATIVE_OPENGL_CONTEXT_LOCK_FILE": str(lock_file)},
            ):
                threads = [threading.Thread(target=initialize) for _ in range(2)]
                for thread in threads:
                    thread.start()
                for thread in threads:
                    thread.join()

        self.assertEqual(errors, [])
        self.assertEqual(maximum_active, 1)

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
            FileModelReference("brick.3mf")
        )

        self.assertEqual(loaded_scene.converted_units, ["millimeters"])
        self.assertIsInstance(result, _FakeScene)

    def test_model_inspector_returns_distinct_scene_graph_mesh_part_ids(self) -> None:
        loaded_scene = _FakePartScene()
        dependencies = TrimeshPyrenderDependencies(
            numpy=None,
            pillow_image=None,
            pyrender=None,
            trimesh=types.SimpleNamespace(
                Scene=_FakePartScene,
                Trimesh=_FakePartMesh,
                load=lambda *_args, **_kwargs: loaded_scene,
            ),
        )

        inspection = TrimeshModelInspector(".", dependencies=dependencies).inspect(
            FileModelReference("brick.3mf")
        )

        self.assertEqual(
            [part.id for part in inspection.parts],
            ["front", "node-back"],
        )
        self.assertEqual(
            [part.source for part in inspection.parts],
            ["mesh[1]", "mesh[2]"],
        )

    def test_transformation_matrix_applies_complex_transformations_in_order(
        self,
    ) -> None:
        transformation = Transformation(
            [
                TranslationStep(
                    DistanceVector(self._mm("1"), self._mm("0"), self._mm("0"))
                ),
                RotationStep(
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
                        color=RgbColor(1.0, 0.0, 0.0),
                        opacity=0.5,
                        metallic=0.3,
                        roughness=0.9,
                    )
                }
            )
        )

        material = resolver.resolve(
            SingleRenderMaterial(material_id),
            RenderStyle(Transparent(0.5)),
        )

        self.assertEqual(material.rgba, (1.0, 0.0, 0.0, 0.25))
        self.assertEqual(material.metallic, 0.3)
        self.assertEqual(material.roughness, 0.9)

    def test_material_resolver_applies_faded_emphasis(self) -> None:
        material_id = MaterialId("red")
        resolver = RenderMaterialResolver(
            RenderMaterialLibrary(
                {
                    material_id: RenderMaterial(
                        color=RgbColor(1.0, 0.0, 0.0),
                        opacity=0.5,
                        specks=(RenderSpeck(RgbColor(0, 0, 1), 0.2, 0.1),),
                    )
                }
            )
        )

        material = resolver.resolve(
            SingleRenderMaterial(material_id),
            RenderStyle(Faded(RgbColor(0.0, 1.0, 0.0), 1.0)),
        )

        self.assertEqual(material.rgba, (0.0, 1.0, 0.0, 0.5))
        self.assertEqual(material.specks, (RenderSpeck(RgbColor(0, 1, 0), 0.2, 0.1),))

    def test_material_resolver_supports_named_model_parts(self) -> None:
        first_id = MaterialId("first")
        second_id = MaterialId("second")
        resolver = RenderMaterialResolver(
            RenderMaterialLibrary(
                {
                    first_id: RenderMaterial(RgbColor(1.0, 0.0, 0.0)),
                    second_id: RenderMaterial(RgbColor(0.0, 0.0, 1.0)),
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
                    FixedEdgeShading(RgbaColor(0.0, 0.0, 0.0)),
                    crease_angle_degrees=30,
                ),
            ),
            [(1, 2), (2, 3)],
        )
        self.assertEqual(
            _feature_edges(
                mesh,
                EdgeStyle(
                    FixedEdgeShading(RgbaColor(0.0, 0.0, 0.0)),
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
                FixedEdgeShading(RgbaColor(0.0, 0.0, 0.0)),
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
                FixedEdgeShading(RgbaColor(0.0, 0.0, 0.0)),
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

    def test_render_flags_include_shadows_for_scene_light_sources(self) -> None:
        dependencies = TrimeshPyrenderDependencies(
            numpy=None,
            pillow_image=None,
            pyrender=types.SimpleNamespace(
                RenderFlags=types.SimpleNamespace(
                    RGBA=1,
                    SHADOWS_DIRECTIONAL=2,
                    SHADOWS_POINT=4,
                    SHADOWS_ALL=8,
                )
            ),
            trimesh=None,
        )

        self.assertEqual(
            _render_flags(
                types.SimpleNamespace(
                    environment=RenderEnvironment(),
                    scene_preset=types.SimpleNamespace(lights=()),
                ),
                dependencies,
            ),
            1,
        )
        self.assertEqual(
            _render_flags(
                types.SimpleNamespace(
                    environment=RenderEnvironment(shadows=ShadowSettings(enabled=True)),
                    scene_preset=types.SimpleNamespace(
                        lights=(
                            AmbientLight(RgbColor(1.0, 1.0, 1.0), intensity=0.2),
                            DirectionalLight(
                                RgbColor(1.0, 1.0, 1.0),
                                intensity=1.0,
                                direction=DirectionVector(
                                    self._none("0"),
                                    self._none("0"),
                                    self._none("-1"),
                                ),
                            ),
                        )
                    ),
                ),
                dependencies,
            ),
            3,
        )

    def test_directional_light_can_illuminate_without_casting_shadows(self):
        light = DirectionalLight(
            RgbColor(1, 1, 1),
            1.0,
            DirectionVector(self._none("0"), self._none("0"), self._none("-1")),
            casts_shadows=False,
        )
        request = types.SimpleNamespace(
            environment=RenderEnvironment(shadows=ShadowSettings(enabled=True)),
            scene_preset=types.SimpleNamespace(lights=(light,)),
        )
        deps = Mock()
        deps.pyrender.RenderFlags.RGBA = 1
        deps.pyrender.RenderFlags.SHADOWS_DIRECTIONAL = 2
        self.assertEqual(_render_flags(request, deps), 1)

    def test_shadow_controls_follow_light_slots_and_respect_limit(self):
        renderer = Mock()
        install_shadow_controls(renderer)
        lights = [Mock() for _ in range(3)]
        for node, radius in zip(lights, [0.0, -1.0, 0.1], strict=True):
            node.light._bricklib_shadow_radius = radius
        scene = Mock(light_nodes=lights)
        renderer._sorted_nodes_by_distance.return_value = lights[::-1]
        program = Mock(
            defines={"DIRECTIONAL_LIGHT_SHADOWS": 1, "MAX_DIRECTIONAL_LIGHTS": 2}
        )
        renderer._bind_lighting(scene, program, Mock(), 1)
        self.assertEqual(program.set_uniform.call_count, 2)
        program.set_uniform.assert_any_call("directional_lights[0].shadow_radius", 0.1)
        program.set_uniform.assert_any_call("directional_lights[1].shadow_radius", -1.0)

    def test_render_flags_reject_unsupported_point_light_shadows(self) -> None:
        dependencies = TrimeshPyrenderDependencies(
            numpy=None,
            pillow_image=None,
            pyrender=types.SimpleNamespace(
                RenderFlags=types.SimpleNamespace(
                    RGBA=1,
                    SHADOWS_DIRECTIONAL=2,
                    SHADOWS_POINT=4,
                    SHADOWS_ALL=8,
                )
            ),
            trimesh=None,
        )

        fill = PointLight(
            RgbColor(1.0, 1.0, 1.0),
            intensity=1.0,
            position=Point(self._mm("0"), self._mm("0"), self._mm("1")),
            casts_shadows=False,
        )
        request = types.SimpleNamespace(
            environment=RenderEnvironment(shadows=ShadowSettings(enabled=True)),
            scene_preset=types.SimpleNamespace(lights=(fill,)),
        )
        self.assertEqual(_render_flags(request, dependencies), 1)
        with self.assertRaisesRegex(
            UnsupportedRenderGeometryError,
            "Point light shadows are not supported",
        ):
            _render_flags(
                types.SimpleNamespace(
                    environment=RenderEnvironment(shadows=ShadowSettings(enabled=True)),
                    scene_preset=types.SimpleNamespace(
                        lights=(
                            PointLight(
                                RgbColor(1.0, 1.0, 1.0),
                                intensity=1.0,
                                position=Point(
                                    self._mm("0"),
                                    self._mm("0"),
                                    self._mm("1"),
                                ),
                            ),
                        )
                    ),
                ),
                dependencies,
            )
        self.assertEqual(
            _render_flags(
                types.SimpleNamespace(
                    environment=RenderEnvironment(shadows=ShadowSettings(enabled=True)),
                    scene_preset=types.SimpleNamespace(lights=()),
                ),
                dependencies,
            ),
            1,
        )

    def test_pyrender_draw_patch_normalizes_null_index_pointer(self) -> None:
        calls = []

        def draw_elements_instanced(
            mode,
            count,
            index_type,
            indices,
            instance_count,
        ):
            calls.append((mode, count, index_type, indices, instance_count))

        renderer_module = types.SimpleNamespace(
            glDrawElementsInstanced=draw_elements_instanced
        )
        dependencies = TrimeshPyrenderDependencies(
            numpy=None,
            pillow_image=None,
            pyrender=types.SimpleNamespace(renderer=renderer_module),
            trimesh=None,
        )

        _patch_pyrender_draw_elements_instanced(dependencies)
        _patch_pyrender_draw_elements_instanced(dependencies)

        renderer_module.glDrawElementsInstanced(
            4,
            36,
            5125,
            ctypes.c_void_p(0),
            1,
        )
        renderer_module.glDrawElementsInstanced(
            4,
            36,
            5125,
            ctypes.c_void_p(8),
            1,
        )

        self.assertEqual(calls[0], (4, 36, 5125, None, 1))
        self.assertIsInstance(calls[1][3], ctypes.c_void_p)
        self.assertEqual(calls[1][3].value, 8)

    def test_pyrender_gl_generator_patch_uses_ctypes_output_arrays(self) -> None:
        calls = []

        def generate_object_ids(count, output):
            calls.append((count, type(output).__name__))
            for index in range(count):
                output[index] = 20 + index

        texture_module = types.SimpleNamespace(
            glGenTextures=types.SimpleNamespace(wrappedOperation=generate_object_ids)
        )
        dependencies = TrimeshPyrenderDependencies(
            numpy=None,
            pillow_image=None,
            pyrender=types.SimpleNamespace(texture=texture_module),
            trimesh=None,
        )

        _patch_pyrender_gl_generators(dependencies)
        _patch_pyrender_gl_generators(dependencies)

        self.assertEqual(texture_module.glGenTextures(1), 20)
        self.assertEqual(texture_module.glGenTextures(3), (20, 21, 22))
        self.assertEqual(calls, [(1, "c_uint_Array_1"), (3, "c_uint_Array_3")])

    def test_numpy_alias_patch_restores_infty_for_pyrender(self) -> None:
        numpy = types.SimpleNamespace(inf=float("inf"))
        dependencies = TrimeshPyrenderDependencies(
            numpy=numpy,
            pillow_image=None,
            pyrender=None,
            trimesh=None,
        )

        _patch_numpy_removed_aliases(dependencies)
        _patch_numpy_removed_aliases(dependencies)

        self.assertEqual(numpy.infty, numpy.inf)

    def test_pyopengl_platform_environment_temporarily_sets_platform(self) -> None:
        old_value = os.environ.get("PYOPENGL_PLATFORM")
        os.environ["PYOPENGL_PLATFORM"] = "egl"
        try:
            with pyopengl_platform_environment(OpenGlPlatform.OSMESA):
                self.assertEqual(os.environ["PYOPENGL_PLATFORM"], "osmesa")

            self.assertEqual(os.environ["PYOPENGL_PLATFORM"], "egl")

            with pyopengl_platform_environment(OpenGlPlatform.NATIVE):
                self.assertNotIn("PYOPENGL_PLATFORM", os.environ)

            self.assertEqual(os.environ["PYOPENGL_PLATFORM"], "egl")
        finally:
            if old_value is None:
                os.environ.pop("PYOPENGL_PLATFORM", None)
            else:
                os.environ["PYOPENGL_PLATFORM"] = old_value

    def test_pyrender_context_failure_message_mentions_display_and_headless(
        self,
    ) -> None:
        message = _format_pyrender_render_error(
            IndexError("list index out of range"),
            OpenGlPlatform.NATIVE,
        )

        self.assertIn("native", message)
        self.assertIn("display", message)
        self.assertIn("EGL or OSMesa", message)

    def test_floor_mesh_uses_bounds_padding_and_material(self) -> None:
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

        floor_mesh = _make_floor_mesh(
            FloorSettings(
                enabled=True,
                color=RgbColor(0.8, 0.9, 1.0),
                offset_z=self._mm("2"),
                padding=self._mm("10"),
            ),
            ((0.0, 5.0, 4.0), (20.0, 30.0, 15.0)),
            dependencies,
        )

        primitive = floor_mesh.primitives[0]
        self.assertEqual(
            primitive.positions,
            [
                (-10.0, -5.0, 2.0),
                (30.0, -5.0, 2.0),
                (30.0, 40.0, 2.0),
                (-10.0, 40.0, 2.0),
            ],
        )
        self.assertTrue(floor_mesh._bricklib_floor)
        self.assertTrue(primitive._bricklib_floor)
        self.assertEqual(primitive.indices, [(0, 1, 2), (0, 2, 3)])
        self.assertEqual(primitive.mode, 4)
        self.assertEqual(
            primitive.material.baseColorFactor,
            (0.6038273388553378, 0.7874122893956174, 1.0, 1.0),
        )
        self.assertEqual(primitive.material.metallicFactor, 0.0)
        self.assertEqual(primitive.material.roughnessFactor, 0.65)

    def test_fixed_floor_ignores_bounds_and_preset_offset(self):
        deps = Mock()
        deps.numpy.asarray.side_effect = lambda value, dtype: value
        _make_floor_mesh(
            FloorSettings(
                position="fixed", fixed_z=self._mm("-1"), offset_z=self._mm("2")
            ),
            ((0, 0, -10), (1, 1, 2)),
            deps,
        )
        self.assertEqual(
            {p[2] for p in deps.pyrender.Primitive.call_args.kwargs["positions"]},
            {-1.0},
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
        preset_style = EdgeStyle(FixedEdgeShading(RgbaColor(0.0, 0.0, 0.0)))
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
        self.assertEqual(
            natural_material.baseColorFactor,
            (0.033104766570885055, 0.21404114048223255, 0.6038273388553378, 0.4),
        )
        self.assertEqual(natural_material.metallicFactor, object_material.metallic)
        self.assertEqual(natural_material.roughnessFactor, object_material.roughness)

    def _mm(self, value: str) -> Distance:
        return Distance(decimal.Decimal(value), DistanceUnit.MILLIMETERS)

    def _degrees(self, value: str) -> Angle:
        return Angle(decimal.Decimal(value), AngleUnit.DEGREES)

    def _none(self, value: str) -> Number:
        return Number(decimal.Decimal(value))


class _FakeScene:
    def __init__(self) -> None:
        self.converted_units: list[str] = []

    def convert_units(self, desired: str) -> _FakeScene:
        self.converted_units.append(desired)
        return self

    def copy(self) -> _FakeScene:
        return self


class _FakeMesh:
    pass


class _FakePartGraph:
    nodes_geometry = ("node-front", "node-back")

    def __getitem__(self, node_name):
        return None, {
            "node-front": "front-geometry",
            "node-back": "back-geometry",
        }[node_name]


class _FakePartScene:
    def __init__(self) -> None:
        self.converted_units: list[str] = []
        self.graph = _FakePartGraph()
        self.geometry = {
            "front-geometry": _FakePartMesh("front"),
            "back-geometry": _FakePartMesh(None),
        }

    def convert_units(self, desired: str) -> _FakePartScene:
        self.converted_units.append(desired)
        return self

    def copy(self) -> _FakePartScene:
        return self


class _FakePartMesh:
    bounds = ((0, 0, 0), (1, 1, 1))

    def __init__(self, name: str | None) -> None:
        self.metadata = {"name": name} if name is not None else {}

    def copy(self) -> _FakePartMesh:
        clone = _FakePartMesh(self.metadata.get("name"))
        return clone

    def apply_transform(self, _transform) -> None:
        return None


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
