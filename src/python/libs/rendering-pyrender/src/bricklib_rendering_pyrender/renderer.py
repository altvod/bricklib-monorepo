from __future__ import annotations

import colorsys
import contextlib
import copy
import ctypes
import dataclasses
import fcntl
import io
import math
import os
import threading
import time
from pathlib import Path
from typing import Any

from bricklib_core.colors.model import RgbaColor, RgbColor
from bricklib_rendering.camera import (
    DirectionalCamera,
    PositionalCamera,
)
from bricklib_rendering.engines import DEFAULT_RENDERER, Configuration
from bricklib_rendering.errors import (
    InvalidRenderOutputError,
    RenderBackendError,
    UnsupportedRenderFramingError,
    UnsupportedRenderGeometryError,
)
from bricklib_rendering.framing import (
    CameraFraming,
    FitCameraFraming,
    FixedCameraFraming,
    ResolvedOrthographicCameraFrame,
)
from bricklib_rendering.incremental import (
    AddRenderObject,
    RemoveRenderObject,
    RenderSceneDelta,
    UpdateRenderObject,
)
from bricklib_rendering.lighting import AmbientLight, DirectionalLight, PointLight
from bricklib_rendering.material import RenderMaterialLibrary
from bricklib_rendering.output import ImageSize, ResolvedRenderOutput
from bricklib_rendering.renderer import Renderer, RendererSession
from bricklib_rendering.result import RenderResult
from bricklib_rendering.scene import (
    EdgeStyle,
    FixedEdgeShading,
    FloorSettings,
    NaturalChamferShading,
    NoEdgeShading,
    RelativeEdgeShading,
    RenderObject,
    RenderRequest,
    RenderScene,
    ScenePreset,
)
from bricklib_rendering_pyrender.ambient import (
    ambient_terms,
    install_ambient,
    specialize_ambient,
)
from bricklib_rendering_pyrender.annotations import arrow_mesh
from bricklib_rendering_pyrender.dependencies import (
    OpenGlPlatform,
    TrimeshPyrenderDependencies,
    import_trimesh_pyrender_dependencies,
    pyopengl_platform_environment,
)
from bricklib_rendering_pyrender.finish import (
    finish_geometry,
    line_strips,
    specialize_edges,
)
from bricklib_rendering_pyrender.material import (
    RenderMaterialResolver,
    ResolvedPbrMaterial,
    linear_channel,
    make_pyrender_material,
)
from bricklib_rendering_pyrender.matrix import (
    Bounds,
    Matrix4,
    Vector3,
    add_vectors,
    bounds_center,
    combine_bounds,
    cross_vectors,
    direction_to_tuple,
    distance_to_length,
    dot_vectors,
    make_look_at_pose,
    normalize,
    number_to_angle_radians,
    point_to_tuple,
    scale_vector,
    subtract_vectors,
    transform_bounds,
    transformation_to_matrix,
)
from bricklib_rendering_pyrender.mesh_extraction import (
    TrimeshLoadedMesh,
    extract_meshes,
)
from bricklib_rendering_pyrender.model_cache import TrimeshModelCache
from bricklib_rendering_pyrender.shadows import (
    fitted_light_matrices,
    install_shadow_controls,
    specialize_shadows,
)
from bricklib_rendering_pyrender.specks import speck_uniforms
from bricklib_rendering_pyrender.surface import (
    install_surface_programs,
    specialize_program,
)
from bricklib_rendering_pyrender.transmission import (
    shadow_fraction,
    specialize_shadow_transmission,
    specialize_transmission,
)

_EDGE_LINE_MODE = 1
_TRIANGLE_MODE = 4
_EDGE_STRIP_MODE = _TRIANGLE_MODE
_EDGE_KEY_DIGITS = 6
_EDGE_DEPTH_BIAS = (-1.0, -1.0)
_EDGE_DEPTH_BIAS_ATTRIBUTE = "_bricklib_edge_depth_bias"
_DRAW_ELEMENTS_PATCH_ATTRIBUTE = "_bricklib_null_index_pointer_patch"
_GL_GENERATOR_PATCH_ATTRIBUTE = "_bricklib_gl_generator_patch"
_PYOPENGL_PLATFORM_ENV = "PYOPENGL_PLATFORM"
_NATIVE_OPENGL_CONTEXT_LOCK_ENV = "BRICKLIB_NATIVE_OPENGL_CONTEXT_LOCK_FILE"
_NATIVE_OPENGL_CONTEXT_TIMEOUT_SECONDS = 60.0
_NATIVE_OPENGL_DISPLAY_RETRY_ATTEMPTS = 8
_NATIVE_OPENGL_DISPLAY_RETRY_SECONDS = 0.25
_PYRENDER_GL_GENERATORS = {
    "primitive": ("glGenBuffers", "glGenVertexArrays"),
    "renderer": ("glGenFramebuffers", "glGenRenderbuffers"),
    "texture": ("glGenTextures",),
}


@dataclasses.dataclass(frozen=True)
class _LoadedObject:
    """
    Render object plus extracted mesh and bounds data.
    """

    render_object: RenderObject
    transform: Matrix4
    meshes: tuple[TrimeshLoadedMesh, ...]
    bounds: Bounds


@dataclasses.dataclass(frozen=True)
class _SceneObjectNodes:
    """
    Pyrender nodes for one render object.
    """

    object_node: Any
    edge_node: Any | None = None


class TrimeshPyrenderRenderer(Renderer):
    """
    Concrete renderer backed by trimesh model loading and pyrender rasterization.
    """

    def __init__(
        self,
        model_base_path: str | Path,
        material_library: RenderMaterialLibrary,
        model_cache: TrimeshModelCache | None = None,
        dependencies: TrimeshPyrenderDependencies | None = None,
        opengl_platform: OpenGlPlatform | None = None,
        smooth: bool | None = None,
    ) -> None:
        self._dependencies = dependencies
        self._opengl_platform = opengl_platform
        self._model_cache = model_cache or TrimeshModelCache(
            model_base_path,
            dependencies=dependencies,
            opengl_platform=opengl_platform,
        )
        self._material_resolver = RenderMaterialResolver(material_library)
        self._smooth = smooth
        self._geometry = {}
        self._configuration = DEFAULT_RENDERER

    def with_configuration(self, config: Configuration):
        """Share material, geometry and model caches without mutating other jobs."""
        if config.engine != "pyrender":
            raise ValueError("Expected a Pyrender configuration.")
        variant = copy.copy(self)
        variant._configuration = config
        return variant

    @property
    def dependencies(self) -> TrimeshPyrenderDependencies:
        """
        Return lazily imported backend dependencies.
        """
        if self._dependencies is None:
            self._dependencies = import_trimesh_pyrender_dependencies(
                self._opengl_platform
            )

        return self._dependencies

    def render(self, request: RenderRequest) -> RenderResult:
        """
        Render the requested scene to PNG bytes.
        """
        with pyopengl_platform_environment(self._opengl_platform):
            return self._render_with_platform(request)

    def begin_session(self, request: RenderRequest) -> RendererSession:
        """
        Begin an incremental pyrender scene session.
        """
        with pyopengl_platform_environment(self._opengl_platform):
            try:
                return TrimeshPyrenderRenderSession(self, request)
            except RenderBackendError:
                raise
            except Exception as exc:
                raise RenderBackendError(
                    _format_pyrender_render_error(exc, self._opengl_platform)
                ) from exc

    def _render_with_platform(self, request: RenderRequest) -> RenderResult:
        """
        Render while the configured OpenGL platform environment is active.
        """
        dependencies = self.dependencies
        _patch_numpy_removed_aliases(dependencies)
        _patch_pyrender_gl_generators(dependencies)
        _patch_pyrender_draw_elements_instanced(dependencies)
        pyrender_scene, resolved_output = self.prepare_scene(request)
        renderer = None
        try:
            renderer = _make_offscreen_renderer(
                resolved_output,
                dependencies,
                self._opengl_platform,
                self._configuration,
            )
            color, _depth = _render_frame(
                renderer,
                pyrender_scene,
                dependencies,
                flags=_render_flags(request, dependencies),
                edge_size=resolved_output.pixel_size
                if dict(self._configuration.settings)["supersampling"] > 1
                else None,
            )
            image = _encode_png(color, dependencies, resolved_output.pixel_size)
        except Exception as exc:
            raise RenderBackendError(
                _format_pyrender_render_error(exc, self._opengl_platform)
            ) from exc
        finally:
            if renderer is not None:
                renderer.delete()

        return RenderResult(
            image=image,
            mime_type="image/png",
            pixel_size=resolved_output.pixel_size,
            physical_size=resolved_output.physical_size,
            resolution=resolved_output.resolution,
        )

    def prepare_scene(self, request: RenderRequest) -> tuple[Any, ResolvedRenderOutput]:
        """Resolve a shared still scene without creating a GL context."""
        dependencies = self.dependencies
        resolved_output = request.output.resolve()
        _validate_content_area(resolved_output)
        loaded_objects = self._load_objects(request.scene.objects)
        loaded_framing_objects = (
            self._load_objects(request.framing_objects)
            if request.framing_objects
            else loaded_objects
        )
        pyrender_scene = self._create_pyrender_scene(request, dependencies)
        self._add_mesh_nodes(request, pyrender_scene, loaded_objects, dependencies)
        self._add_floor_node(request, pyrender_scene, loaded_objects, dependencies)
        self._add_camera(
            pyrender_scene,
            request,
            loaded_framing_objects,
            resolved_output,
            dependencies,
        )
        self._add_lights(pyrender_scene, request, dependencies)

        return pyrender_scene, resolved_output

    def resolve_camera_frame(
        self,
        request: RenderRequest,
    ) -> ResolvedOrthographicCameraFrame:
        """
        Resolve a directional orthographic camera frame for a render request.
        """
        if isinstance(request.framing, FixedCameraFraming):
            return request.framing.frame

        camera = request.scene_preset.camera
        if not isinstance(camera, DirectionalCamera):
            raise UnsupportedRenderFramingError(
                "Camera frame resolution requires DirectionalCamera"
            )

        resolved_output = request.output.resolve()
        _validate_content_area(resolved_output)
        loaded_objects = (
            self._load_objects(request.framing_objects)
            if request.framing_objects
            else self._load_objects(request.scene.objects)
        )
        return _resolve_directional_camera_frame(
            camera,
            request,
            loaded_objects,
            resolved_output,
        )

    def _load_objects(
        self,
        render_objects: tuple[RenderObject, ...],
    ) -> tuple[_LoadedObject, ...]:
        loaded_objects = []
        for render_object in render_objects:
            if render_object.model not in self._geometry:
                model_scene = self._model_cache.load(render_object.model)
                self._geometry[render_object.model] = extract_meshes(
                    model_scene, self.dependencies
                )
            transform = transformation_to_matrix(render_object.transform)
            meshes = self._geometry[render_object.model]
            transformed_bounds = [
                transform_bounds(mesh.bounds, transform) for mesh in meshes
            ]
            loaded_objects.append(
                _LoadedObject(
                    render_object=render_object,
                    transform=transform,
                    meshes=meshes,
                    bounds=combine_bounds(transformed_bounds),
                )
            )

        return tuple(loaded_objects)

    def camera_projection(self, request: RenderRequest):
        """Return world-to-clip coordinates for annotations on the rendered image."""
        camera = request.scene_preset.camera
        if isinstance(camera, PositionalCamera):
            lens, pose = _create_positional_camera(camera, self.dependencies)
        else:
            lens, pose = _create_orthographic_camera_from_frame(
                self.resolve_camera_frame(request), self.dependencies
            )
        size = request.output.resolve().pixel_size
        projection = lens.get_projection_matrix(size.width_px, size.height_px)
        return projection @ self.dependencies.numpy.linalg.inv(pose)

    def model_meshes(self, obj: RenderObject):
        """Yield world vertices and topology with the exact render transform."""
        (loaded,) = self._load_objects((obj,))
        matrix = self.dependencies.numpy.asarray(loaded.transform)
        for mesh in loaded.meshes:
            vertices = mesh.mesh.vertices @ matrix[:3, :3].T + matrix[:3, 3]
            yield vertices, mesh.mesh.faces

    def model_bounds(self, obj: RenderObject) -> Bounds:
        """Measure the transformed mesh itself for dimension labels."""
        bounds = [
            (tuple(v.min(axis=0)), tuple(v.max(axis=0)))
            for v, _ in self.model_meshes(obj)
        ]
        return combine_bounds(bounds)

    def _create_pyrender_scene(
        self,
        request: RenderRequest,
        dependencies: TrimeshPyrenderDependencies,
    ) -> Any:
        scene = dependencies.pyrender.Scene(
            bg_color=_color_to_rgba(request.scene.background)
        )
        scene._bricklib_reflections = request.scene_preset.reflection_environment
        scene._bricklib_ambient = ambient_terms(
            request.scene_preset.lights, dependencies.numpy
        )
        scene.ambient_light = scene._bricklib_ambient[0]
        return scene

    def _add_mesh_nodes(
        self,
        request: RenderRequest,
        pyrender_scene: Any,
        loaded_objects: tuple[_LoadedObject, ...],
        dependencies: TrimeshPyrenderDependencies,
    ) -> None:
        prototypes = {}
        for loaded_object in loaded_objects:
            self._add_loaded_object_nodes(
                request,
                pyrender_scene,
                loaded_object,
                dependencies,
                prototypes,
            )

    def _add_loaded_object_nodes(
        self,
        request: RenderRequest,
        pyrender_scene: Any,
        loaded_object: _LoadedObject,
        dependencies: TrimeshPyrenderDependencies,
        prototypes: dict,
    ) -> tuple[_SceneObjectNodes, ...]:
        render_object = loaded_object.render_object
        if not render_object.style.emphasis.is_visible():
            return ()

        edge_style = _effective_edge_style(render_object, request.scene_preset)
        # Mesh primitives own GL handles. Share only within this scene/context.
        materials = tuple(
            self._material_resolver.resolve(
                render_object.materialization,
                render_object.style,
                part_id=mesh.part_id,
                bevel_override=getattr(render_object.model, "bevel_radius_mm", None),
            )
            for mesh in loaded_object.meshes
        )
        # A geometry override rotates the ridges of every enabled material.
        # Resolve before caching prototypes, without mutating shared filaments.
        if direction := getattr(render_object.model, "print_direction", None):
            materials = tuple(
                dataclasses.replace(
                    material,
                    print_layers=dataclasses.replace(
                        material.print_layers, direction=direction
                    ),
                )
                if material.print_layers
                else material
                for material in materials
            )
        if any(
            material.specks
            or material.surface_texture
            or material.transmission
            or material.print_layers
            for material in materials
        ):
            pyrender_scene._bricklib_has_surface_effects = True
        key = (render_object.model, materials, edge_style)
        pose = _matrix_to_numpy(loaded_object.transform, dependencies)
        if key not in prototypes:
            parts = self._build_prototype(
                loaded_object, materials, edge_style, dependencies
            )
            # Long video sessions may cycle through many appearances.
            if len(prototypes) >= 128:
                prototypes.pop(next(iter(prototypes)))
            prototypes[key] = parts
        nodes = []
        for index, (surface, edge) in enumerate(prototypes[key]):
            name = f"{render_object.id}/{index}"
            object_node = pyrender_scene.add(surface, pose=pose, name=name)
            edge_node = (
                pyrender_scene.add(edge, pose=pose, name=name + "/edge")
                if edge is not None
                else None
            )
            nodes.append(_SceneObjectNodes(object_node, edge_node))
        return tuple(nodes)

    def _build_prototype(self, loaded_object, materials, edge_style, dependencies):
        parts = []
        shared_edge_keys = (
            _shared_mesh_edge_keys(loaded_object.meshes)
            if edge_style is not None and not _is_no_edge_shading(edge_style)
            else set()
        )
        for mesh, material in zip(loaded_object.meshes, materials, strict=True):
            pyrender_mesh = dependencies.pyrender.Mesh.from_trimesh(
                mesh.mesh,
                material=make_pyrender_material(dependencies.pyrender, material),
                smooth=self._smooth is True,
            )
            pyrender_mesh._bricklib_surface = True
            pyrender_mesh._bricklib_specular = material.specular_strength
            pyrender_mesh._bricklib_bevel_radius = material.bevel_radius_mm
            if self._smooth is None:
                primitive = pyrender_mesh.primitives[0]
                primitive.normals, primitive.tangents = finish_geometry(
                    mesh.mesh, dependencies.numpy
                )
            if layers := material.print_layers:
                for primitive in pyrender_mesh.primitives:
                    primitive._bricklib_layers = layers
            if material.transmission:
                pyrender_mesh._bricklib_transmission = material.transmission
                pyrender_mesh._bricklib_thickness = float(min(mesh.mesh.extents))
                for primitive in pyrender_mesh.primitives:
                    primitive._bricklib_transmission = material.transmission
                    primitive._bricklib_specular = material.specular_strength
            if material.surface_texture:
                surface = material.surface_texture
                params = dependencies.numpy.array(
                    [
                        surface.scale_mm,
                        surface.color_variation,
                        surface.roughness_variation,
                        surface.normal_strength,
                    ],
                    dtype=float,
                )
                for primitive in pyrender_mesh.primitives:
                    primitive._bricklib_grain = params
            if material.specks:
                values = speck_uniforms(material.specks, dependencies.numpy)
                for primitive in pyrender_mesh.primitives:
                    primitive._bricklib_specks = values
            edge_mesh = None
            if edge_style is not None:
                edge_mesh = _make_edge_mesh(
                    mesh.mesh,
                    edge_style,
                    material,
                    dependencies,
                    shared_edge_keys,
                )
            parts.append((pyrender_mesh, edge_mesh))
        return parts

    def _add_camera(
        self,
        pyrender_scene: Any,
        request: RenderRequest,
        loaded_objects: tuple[_LoadedObject, ...],
        resolved_output: ResolvedRenderOutput,
        dependencies: TrimeshPyrenderDependencies,
    ) -> Any:
        camera = request.scene_preset.camera
        if isinstance(request.framing, FixedCameraFraming):
            pyrender_camera, pose = _create_orthographic_camera_from_frame(
                request.framing.frame,
                dependencies,
            )
        elif isinstance(camera, PositionalCamera):
            pyrender_camera, pose = _create_positional_camera(camera, dependencies)
        elif isinstance(camera, DirectionalCamera):
            pyrender_camera, pose = _create_directional_camera(
                camera,
                request,
                loaded_objects,
                resolved_output,
                dependencies,
            )
        else:
            raise UnsupportedRenderGeometryError(
                f"Unsupported camera type {type(camera).__name__}"
            )

        return pyrender_scene.add(
            pyrender_camera,
            pose=_matrix_to_numpy(pose, dependencies),
        )

    def _add_lights(
        self,
        pyrender_scene: Any,
        request: RenderRequest,
        dependencies: TrimeshPyrenderDependencies,
    ) -> tuple[Any, ...]:
        nodes: list[Any] = []
        for light in request.scene_preset.lights:
            if isinstance(light, AmbientLight):
                continue

            if isinstance(light, DirectionalLight):
                pyrender_light = dependencies.pyrender.DirectionalLight(
                    color=_color_to_rgb(light.color),
                    intensity=light.intensity,
                )
                pyrender_light._bricklib_shadow_radius = (
                    math.tan(math.radians(light.angular_size_degrees) / 2)
                    if light.casts_shadows
                    else -1.0
                )
                pose = _direction_pose(direction_to_tuple(light.direction))
                nodes.append(
                    pyrender_scene.add(
                        pyrender_light,
                        pose=_matrix_to_numpy(pose, dependencies),
                    )
                )
                continue

            if isinstance(light, PointLight):
                pyrender_light = dependencies.pyrender.PointLight(
                    color=_color_to_rgb(light.color),
                    intensity=light.intensity,
                )
                pyrender_light._bricklib_casts_shadows = light.casts_shadows
                pose = _translation_pose(point_to_tuple(light.position))
                nodes.append(
                    pyrender_scene.add(
                        pyrender_light,
                        pose=_matrix_to_numpy(pose, dependencies),
                    )
                )
                continue

            raise UnsupportedRenderGeometryError(
                f"Unsupported light type {type(light).__name__}"
            )
        return tuple(nodes)

    def _add_floor_node(
        self,
        request: RenderRequest,
        pyrender_scene: Any,
        loaded_objects: tuple[_LoadedObject, ...],
        dependencies: TrimeshPyrenderDependencies,
    ) -> Any:
        floor = request.environment.floor
        if not floor.enabled:
            return None

        visible = [
            loaded_object
            for loaded_object in loaded_objects
            if loaded_object.render_object.style.emphasis.is_visible()
        ]
        if not visible:
            return None

        bounds = combine_bounds([obj.bounds for obj in visible])
        if floor.position == "geometry":
            # A rotated local bounding box can extend well below the mesh.
            z = min(
                float((part.mesh.vertices @ obj.transform[2][:3]).min())
                + obj.transform[2][3]
                for obj in visible
                for part in obj.meshes
            )
            bounds = ((*bounds[0][:2], z), bounds[1])
        floor_mesh = _make_floor_mesh(
            floor,
            bounds,
            dependencies,
        )
        return pyrender_scene.add(floor_mesh)


class TrimeshPyrenderRenderSession(RendererSession):
    """
    Incremental pyrender scene session for sequential video frames.
    """

    def __init__(
        self,
        owner: TrimeshPyrenderRenderer,
        request: RenderRequest,
    ) -> None:
        self._owner = owner
        self._dependencies = owner.dependencies
        _patch_numpy_removed_aliases(self._dependencies)
        _patch_pyrender_gl_generators(self._dependencies)
        _patch_pyrender_draw_elements_instanced(self._dependencies)
        self._request = request
        self._resolved_output = request.output.resolve()
        _validate_content_area(self._resolved_output)
        self._scene = owner._create_pyrender_scene(request, self._dependencies)
        self._prototypes = {}
        self._loaded_objects: dict[str, _LoadedObject] = {}
        self._object_nodes: dict[str, tuple[_SceneObjectNodes, ...]] = {}
        self._floor_node = None
        self._camera_node = None
        self._light_nodes: tuple[Any, ...] = ()
        for render_object in request.scene.objects:
            self._add_object(render_object)
        self._floor_node = self._owner._add_floor_node(
            request,
            self._scene,
            tuple(self._loaded_objects.values()),
            self._dependencies,
        )
        self._camera_node = self._owner._add_camera(
            self._scene,
            request,
            self._loaded_framing_objects(request),
            self._resolved_output,
            self._dependencies,
        )
        self._light_nodes = self._owner._add_lights(
            self._scene,
            request,
            self._dependencies,
        )

        self._renderer = _make_offscreen_renderer(
            self._resolved_output,
            self._dependencies,
            owner._opengl_platform,
            owner._configuration,
        )

    def apply(self, delta: RenderSceneDelta) -> None:
        """
        Apply object-level changes and refresh frame-dependent scene nodes.
        """
        with pyopengl_platform_environment(self._owner._opengl_platform):
            if delta.full_reset:
                self._reset(delta.request)
                return

            self._request = delta.request
            self._scene.bg_color = _color_to_rgba(delta.request.scene.background)
            self._scene._bricklib_reflections = (
                delta.request.scene_preset.reflection_environment
            )
            self._scene._bricklib_ambient = ambient_terms(
                delta.request.scene_preset.lights, self._dependencies.numpy
            )
            self._scene.ambient_light = self._scene._bricklib_ambient[0]
            for change in delta.object_changes:
                if isinstance(change, AddRenderObject):
                    self._add_object(change.render_object)
                elif isinstance(change, RemoveRenderObject):
                    self._remove_object(change.object_id)
                elif isinstance(change, UpdateRenderObject):
                    self._update_object(change.render_object)

            self._refresh_floor(delta.request)
            self._refresh_camera(delta.request)

    def render(self) -> RenderResult:
        """
        Render the current pyrender scene.
        """
        with pyopengl_platform_environment(self._owner._opengl_platform):
            try:
                color, _depth = _render_frame(
                    self._renderer,
                    self._scene,
                    self._dependencies,
                    flags=_render_flags(self._request, self._dependencies),
                    edge_size=self._resolved_output.pixel_size
                    if dict(self._owner._configuration.settings)["supersampling"] > 1
                    else None,
                )
                image = _encode_png(
                    color, self._dependencies, self._resolved_output.pixel_size
                )
            except Exception as exc:
                raise RenderBackendError(
                    _format_pyrender_render_error(
                        exc,
                        self._owner._opengl_platform,
                    )
                ) from exc

            return RenderResult(
                image=image,
                mime_type="image/png",
                pixel_size=self._resolved_output.pixel_size,
                physical_size=self._resolved_output.physical_size,
                resolution=self._resolved_output.resolution,
            )

    def render_annotated(self, arrows, focus, picking=False):
        """Draw temporary annotation meshes and an optional pixel-aligned ID pass."""
        nodes = []
        lookup = []
        mapping = {}

        def register(node, key):
            index = len(lookup) + 1
            lookup.append(key)
            mapping[node] = [index & 255, (index >> 8) & 255, (index >> 16) & 255]

        try:
            for key, parts in self._object_nodes.items():
                for part in parts:
                    register(part.object_node, ["brick", key])
            for arrow in arrows:
                node = self._scene.add(
                    arrow_mesh(
                        self._dependencies, arrow, self._loaded_objects[focus].bounds
                    ),
                    name="marker/" + arrow.name,
                )
                nodes.append(node)
                register(node, ["port", arrow.name])
            image = self.render().image
            mask = None
            if picking:
                with pyopengl_platform_environment(self._owner._opengl_platform):
                    color, _ = self._renderer.render(
                        self._scene,
                        flags=self._dependencies.pyrender.RenderFlags.SEG,
                        seg_node_map=mapping,
                    )
                    mask = _encode_png(
                        color,
                        self._dependencies,
                        self._resolved_output.pixel_size,
                        picking=True,
                    )
            return image, mask, lookup
        finally:
            for node in nodes:
                self._scene.remove_node(node)

    def close(self) -> None:
        """
        Release the reusable offscreen renderer.
        """
        if self._renderer is not None:
            self._renderer.delete()
            self._renderer = None
            self._prototypes.clear()
            self._object_nodes.clear()
            self._loaded_objects.clear()
            self._scene = None

    def _reset(self, request: RenderRequest) -> None:
        self.close()
        replacement = TrimeshPyrenderRenderSession(self._owner, request)
        self.__dict__.update(replacement.__dict__)

    def _add_object(self, render_object: RenderObject) -> None:
        loaded = self._owner._load_objects((render_object,))[0]
        self._loaded_objects[render_object.id] = loaded
        self._object_nodes[render_object.id] = self._owner._add_loaded_object_nodes(
            self._request,
            self._scene,
            loaded,
            self._dependencies,
            self._prototypes,
        )

    def _remove_object(self, object_id: str) -> None:
        for nodes in self._object_nodes.pop(object_id, ()):
            self._remove_node(nodes.object_node)
            self._remove_node(nodes.edge_node)
        self._loaded_objects.pop(object_id, None)

    def _update_object(self, render_object: RenderObject) -> None:
        loaded = self._loaded_objects.get(render_object.id)
        if loaded is None:
            self._add_object(render_object)
            return

        if _can_update_pose_only(loaded.render_object, render_object):
            transform = transformation_to_matrix(render_object.transform)
            loaded = dataclasses.replace(
                loaded,
                render_object=render_object,
                transform=transform,
                bounds=combine_bounds(
                    [transform_bounds(mesh.bounds, transform) for mesh in loaded.meshes]
                ),
            )
            self._loaded_objects[render_object.id] = loaded
            pose = _matrix_to_numpy(transform, self._dependencies)
            for nodes in self._object_nodes.get(render_object.id, ()):
                self._scene.set_pose(nodes.object_node, pose=pose)
                if nodes.edge_node is not None:
                    self._scene.set_pose(nodes.edge_node, pose=pose)
            return

        self._remove_object(render_object.id)
        self._add_object(render_object)

    def _refresh_floor(self, request: RenderRequest) -> None:
        self._remove_node(self._floor_node)
        self._floor_node = self._owner._add_floor_node(
            request,
            self._scene,
            tuple(self._loaded_objects.values()),
            self._dependencies,
        )

    def _refresh_camera(self, request: RenderRequest) -> None:
        self._remove_node(self._camera_node)
        self._camera_node = self._owner._add_camera(
            self._scene,
            request,
            self._loaded_framing_objects(request),
            self._resolved_output,
            self._dependencies,
        )

    def _loaded_framing_objects(
        self,
        request: RenderRequest,
    ) -> tuple[_LoadedObject, ...]:
        if request.framing_objects:
            return self._owner._load_objects(request.framing_objects)
        return tuple(self._loaded_objects.values())

    def _remove_node(self, node) -> None:
        if node is not None:
            self._scene.remove_node(node)


def _can_update_pose_only(previous: RenderObject, current: RenderObject) -> bool:
    return (
        previous.id == current.id
        and previous.model == current.model
        and previous.materialization == current.materialization
        and previous.style == current.style
    )


def _create_positional_camera(
    camera: PositionalCamera,
    dependencies: TrimeshPyrenderDependencies,
) -> tuple[Any, Matrix4]:
    field_of_view = (
        math.radians(60)
        if camera.field_of_view is None
        else number_to_angle_radians(camera.field_of_view)
    )
    pyrender_camera = dependencies.pyrender.PerspectiveCamera(yfov=field_of_view)
    pose = make_look_at_pose(
        point_to_tuple(camera.position),
        point_to_tuple(camera.target),
        direction_to_tuple(camera.up),
    )
    return pyrender_camera, pose


def _create_directional_camera(
    camera: DirectionalCamera,
    request: RenderRequest,
    loaded_framing_objects: tuple[_LoadedObject, ...],
    resolved_output: ResolvedRenderOutput,
    dependencies: TrimeshPyrenderDependencies,
) -> tuple[Any, Matrix4]:
    frame = _resolve_directional_camera_frame(
        camera,
        request,
        loaded_framing_objects,
        resolved_output,
    )
    return _create_orthographic_camera_from_frame(frame, dependencies)


def _create_orthographic_camera_from_frame(
    frame: ResolvedOrthographicCameraFrame,
    dependencies: TrimeshPyrenderDependencies,
) -> tuple[Any, Matrix4]:
    pyrender_camera = dependencies.pyrender.OrthographicCamera(
        xmag=frame.xmag,
        ymag=frame.ymag,
        znear=frame.znear,
        zfar=frame.zfar,
    )
    return pyrender_camera, make_look_at_pose(frame.eye, frame.target, frame.up)


def _resolve_directional_camera_frame(
    camera: DirectionalCamera,
    request: RenderRequest,
    loaded_framing_objects: tuple[_LoadedObject, ...],
    resolved_output: ResolvedRenderOutput,
) -> ResolvedOrthographicCameraFrame:
    if isinstance(request.framing, FixedCameraFraming):
        return request.framing.frame

    framing = _expect_fit_camera_framing(request.framing)
    framing_scene = (
        RenderScene(
            objects=request.framing_objects,
            background=request.scene.background,
        )
        if request.framing_objects
        else request.scene
    )
    framing_object_ids = {
        render_object.id
        for render_object in framing_scene.get_framing_objects(framing.target)
    }
    bounds_by_id = {
        loaded_object.render_object.id: loaded_object.bounds
        for loaded_object in loaded_framing_objects
    }
    bounds = combine_bounds(
        [
            bounds
            for object_id, bounds in bounds_by_id.items()
            if object_id in framing_object_ids
        ]
    )
    forward = normalize(direction_to_tuple(camera.direction))
    up = _safe_camera_up(forward, direction_to_tuple(camera.up))
    right = normalize(cross_vectors(forward, up))
    true_up = normalize(cross_vectors(right, forward))
    center = bounds_center(bounds)
    half_width, half_height, depth, camera_center = _fit_camera(
        bounds,
        center,
        right,
        true_up,
        forward,
        framing.margin_ratio,
        resolved_output,
    )
    distance = max(depth * 2, half_width * 2, half_height * 2, 100.0)
    eye = subtract_vectors(camera_center, scale_vector(forward, distance))
    return ResolvedOrthographicCameraFrame(
        eye=eye,
        target=camera_center,
        up=up,
        xmag=half_width,
        ymag=half_height,
        znear=0.01,
        zfar=max(distance + depth * 2 + 100.0, 1000.0),
    )


def _expect_fit_camera_framing(framing: CameraFraming | None) -> FitCameraFraming:
    if isinstance(framing, FitCameraFraming):
        return framing

    if framing is None:
        raise UnsupportedRenderFramingError(
            "DirectionalCamera requires FitCameraFraming"
        )

    raise UnsupportedRenderFramingError(
        f"Unsupported camera framing {type(framing).__name__}"
    )


def _fit_camera(
    bounds: Bounds,
    center: Vector3,
    right: Vector3,
    up: Vector3,
    forward: Vector3,
    margin_ratio: float,
    resolved_output: ResolvedRenderOutput,
) -> tuple[float, float, float, Vector3]:
    projected_points = [
        subtract_vectors(corner, center) for corner in _bounds_corners(bounds)
    ]
    half_width = max(abs(dot_vectors(point, right)) for point in projected_points)
    half_height = max(abs(dot_vectors(point, up)) for point in projected_points)
    depth_values = [dot_vectors(point, forward) for point in projected_points]
    half_width = max(half_width * (1 + margin_ratio), 1.0)
    half_height = max(half_height * (1 + margin_ratio), 1.0)
    content_width = (
        resolved_output.pixel_size.width_px
        - resolved_output.pixel_padding.left_px
        - resolved_output.pixel_padding.right_px
    )
    content_height = (
        resolved_output.pixel_size.height_px
        - resolved_output.pixel_padding.top_px
        - resolved_output.pixel_padding.bottom_px
    )
    content_aspect = content_width / content_height
    if half_width / half_height < content_aspect:
        half_width = half_height * content_aspect
    else:
        half_height = half_width / content_aspect

    half_width *= resolved_output.pixel_size.width_px / content_width
    half_height *= resolved_output.pixel_size.height_px / content_height
    offset_x = (
        half_width
        * (
            resolved_output.pixel_padding.left_px
            - resolved_output.pixel_padding.right_px
        )
        / resolved_output.pixel_size.width_px
    )
    offset_y = (
        half_height
        * (
            resolved_output.pixel_padding.bottom_px
            - resolved_output.pixel_padding.top_px
        )
        / resolved_output.pixel_size.height_px
    )
    camera_center = subtract_vectors(
        subtract_vectors(center, scale_vector(right, offset_x)),
        scale_vector(up, offset_y),
    )
    return half_width, half_height, max(depth_values) - min(depth_values), camera_center


def _validate_content_area(resolved_output: ResolvedRenderOutput) -> None:
    content_width = (
        resolved_output.pixel_size.width_px
        - resolved_output.pixel_padding.left_px
        - resolved_output.pixel_padding.right_px
    )
    content_height = (
        resolved_output.pixel_size.height_px
        - resolved_output.pixel_padding.top_px
        - resolved_output.pixel_padding.bottom_px
    )
    if content_width <= 0 or content_height <= 0:
        raise InvalidRenderOutputError("Render padding leaves no visible content area")


def _effective_edge_style(
    render_object: RenderObject,
    scene_preset: ScenePreset,
) -> EdgeStyle | None:
    if render_object.style.edge_style is not None:
        return render_object.style.edge_style

    return scene_preset.edge_style


@contextlib.contextmanager
def _pixel_edges(scene, dependencies, size):
    """Expand hairlines for the current camera without changing shared prototypes."""
    if size is None:
        yield
        return
    np = dependencies.numpy
    temporary = []
    try:
        for node in list(scene.mesh_nodes):
            if not (node.name or "").endswith("/edge"):
                continue
            primitive = node.mesh.primitives[0]
            if primitive.mode != _EDGE_LINE_MODE:
                continue
            pose = scene.get_pose(node)
            camera = scene.main_camera_node
            points, faces = line_strips(
                primitive,
                camera.camera,
                np.linalg.inv(pose) @ scene.get_pose(camera),
                size,
                np,
            )
            normals = None
            if primitive.normals is not None:
                indices = np.asarray(primitive.indices, dtype=int).reshape(-1)
                normals = np.repeat(primitive.normals[indices], 2, axis=0)
            strip = dependencies.pyrender.Primitive(
                positions=points,
                normals=normals,
                indices=faces,
                material=primitive.material,
                mode=_EDGE_STRIP_MODE,
            )
            setattr(strip, _EDGE_DEPTH_BIAS_ATTRIBUTE, _EDGE_DEPTH_BIAS)
            mesh = dependencies.pyrender.Mesh(primitives=[strip])
            replacement = scene.add(mesh, pose=pose, name=node.name)
            scene.remove_node(node)
            temporary.append((node, replacement))
        yield
    finally:
        for original, replacement in temporary:
            scene.remove_node(replacement)
            scene.add_node(original)


def _read_rgba_front_buffer(renderer, numpy):
    """Read OSMesa's RGBA pixels while the offscreen context is current."""
    from OpenGL import GL

    width, height = renderer.viewport_width, renderer.viewport_height
    GL.glBindFramebuffer(GL.GL_READ_FRAMEBUFFER, 0)
    GL.glReadBuffer(GL.GL_FRONT)
    pixels = GL.glReadPixels(0, 0, width, height, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE)
    return numpy.frombuffer(pixels, dtype=numpy.uint8).reshape(height, width, 4)[::-1]


def _render_frame(
    offscreen_renderer: Any,
    pyrender_scene: Any,
    dependencies: TrimeshPyrenderDependencies,
    flags: int,
    edge_size: ImageSize | None = None,
) -> Any:
    internal_renderer = getattr(offscreen_renderer, "_renderer", None)
    if internal_renderer is None:
        return offscreen_renderer.render(pyrender_scene, flags=flags)

    if getattr(
        pyrender_scene, "_bricklib_has_surface_effects", False
    ) is True and not getattr(internal_renderer, "_bricklib_surface_installed", False):
        install_surface_programs(internal_renderer)
        internal_renderer._bricklib_surface_installed = True

    render_flags = dependencies.pyrender.RenderFlags
    directional = flags & render_flags.SHADOWS_DIRECTIONAL
    if directional:
        original_matrices = internal_renderer._get_light_cam_matrices
        internal_renderer._get_light_cam_matrices = fitted_light_matrices(
            pyrender_scene, dependencies.numpy, original_matrices
        )
    original_draw_primitive = internal_renderer._bind_and_draw_primitive

    def draw_primitive_with_edge_bias(
        primitive: Any,
        pose: Any,
        program: Any,
        flags: int,
    ) -> Any:
        if flags & render_flags.DEPTH_ONLY and getattr(
            primitive, "_bricklib_floor", False
        ):
            return None
        if flags & render_flags.DEPTH_ONLY and hasattr(
            primitive, "_bricklib_transmission"
        ):
            program.set_uniform("lightThrough", shadow_fraction(primitive))
        edge_depth_bias = getattr(primitive, _EDGE_DEPTH_BIAS_ATTRIBUTE, None)
        if edge_depth_bias is None:
            return original_draw_primitive(primitive, pose, program, flags)

        from OpenGL.GL import (  # noqa: PLC0415
            GL_POLYGON_OFFSET_FILL,
            GL_POLYGON_OFFSET_LINE,
            glDisable,
            glEnable,
            glPolygonOffset,
        )

        offset_mode = (
            GL_POLYGON_OFFSET_LINE
            if getattr(primitive, "mode", None) == _EDGE_LINE_MODE
            else GL_POLYGON_OFFSET_FILL
        )
        glEnable(offset_mode)
        glPolygonOffset(*edge_depth_bias)
        try:
            return original_draw_primitive(primitive, pose, program, flags)
        finally:
            glPolygonOffset(0.0, 0.0)
            glDisable(offset_mode)

    # Pyrender's non-FBO path assumes a display and discards alpha even with
    # RenderFlags.RGBA. OSMesa actually has a four-channel front buffer.
    platform = getattr(offscreen_renderer, "_platform", None)
    original_read = None
    if (
        platform is not None
        and not platform.supports_framebuffers()
        and flags & render_flags.RGBA
        and pyrender_scene.bg_color[3] < 1
    ):
        original_read = internal_renderer.read_color_buf
        internal_renderer.read_color_buf = lambda: _read_rgba_front_buffer(
            internal_renderer, dependencies.numpy
        )
    internal_renderer._bind_and_draw_primitive = draw_primitive_with_edge_bias
    try:
        with _pixel_edges(pyrender_scene, dependencies, edge_size):
            return offscreen_renderer.render(pyrender_scene, flags=flags)
    finally:
        if original_read is not None:
            internal_renderer.read_color_buf = original_read
        internal_renderer._bind_and_draw_primitive = original_draw_primitive
        if directional:
            internal_renderer._get_light_cam_matrices = original_matrices


def _render_flags(
    request: RenderRequest,
    dependencies: TrimeshPyrenderDependencies,
) -> int:
    flags = dependencies.pyrender.RenderFlags.RGBA
    if not request.environment.shadows.enabled:
        return flags

    for light in request.scene_preset.lights:
        if isinstance(light, DirectionalLight) and light.casts_shadows:
            flags |= dependencies.pyrender.RenderFlags.SHADOWS_DIRECTIONAL
        elif isinstance(light, PointLight) and light.casts_shadows:
            raise UnsupportedRenderGeometryError(
                "Point light shadows are not supported by Pyrender. "
                "Disable Cast shadows on the point light or choose Cycles."
            )

    return flags


def _ordered_mesh_nodes(scene):
    """Preserve pyrender depth ordering with stable ties for coplanar parts."""
    camera = scene.get_pose(scene.main_camera_node)[:3, 3]
    return sorted(
        scene.mesh_nodes,
        key=lambda node: (
            bool(getattr(node.mesh, "_bricklib_transmission", None)),
            node.mesh.is_transparent,
            -math.dist(scene.get_pose(node)[:3, 3], camera),
            node.name or "",
        ),
    )


class _ContextPrograms:
    """Reuse shader variants within one offscreen GL context.

    OSMesa can return a distinct pointer wrapper for every getContext()
    call. Pyrender includes it in the key and retains a program per draw.
    The internal renderer already has exactly one context and owns deletion.
    """

    def __init__(self, cache, config=DEFAULT_RENDERER):
        # A GL context and its program cache serve one immutable configuration.
        settings = dict(config.settings)
        self._shadow = {"low": 16, "medium": 32, "high": 64, "very-high": 128}[
            settings["shadow_quality"]
        ]
        self._directions = {"low": 8, "medium": 16, "high": 24, "very-high": 48}[
            settings["occlusion_quality"]
        ]
        self._taps = {"low": 5, "medium": 9, "high": 13, "very-high": 25, "ultra": 49}[
            settings["transmission_quality"]
        ]
        self._cache = cache
        self._variants = {}
        self.specks = ()
        self.layers = None
        self.grain = None
        self.transmission = False

    def get_program(
        self, vertex_shader, fragment_shader, geometry_shader=None, defines=None
    ):
        count = len(self.specks) if fragment_shader == "mesh.frag" else 0
        grain = self.grain is not None and fragment_shader == "mesh.frag"
        optical = self.transmission and fragment_shader == "mesh.frag"
        shadow = self.transmission and fragment_shader == "mesh_depth.frag"
        layers = self.layers is not None and fragment_shader == "mesh.frag"
        if layers:
            defines = {**(defines or {}), "BRICKLIB_LAYERS": 1}
        if optical or shadow:
            defines = {**(defines or {}), "BRICKLIB_TRANSMISSION": 1}
        if grain:
            defines = {**(defines or {}), "BRICKLIB_GRAIN": 1}
        if count:
            defines = {**(defines or {}), "BRICKLIB_SPECK_COUNT": count}
        key = (
            vertex_shader,
            fragment_shader,
            geometry_shader,
            tuple(sorted((defines or {}).items())),
        )
        if key not in self._variants:
            self._variants[key] = self._cache.get_program(
                vertex_shader, fragment_shader, geometry_shader, defines
            )
            if fragment_shader == "mesh.frag":
                specialize_ambient(self._variants[key], self._directions)
            if fragment_shader == "mesh.frag" and "DIRECTIONAL_LIGHT_SHADOWS" in (
                defines or {}
            ):
                specialize_shadows(self._variants[key], self._shadow)
            if shadow:
                specialize_shadow_transmission(self._variants[key])
            if optical:
                specialize_transmission(self._variants[key], self._taps)
            if count or grain or layers:
                specialize_program(self._variants[key], count, grain, layers)
            if fragment_shader == "mesh.frag" and "TANGENT_LOC" in (defines or {}):
                specialize_edges(self._variants[key])
        program = self._variants[key]
        if count or grain or layers:
            program._bricklib_values = self.specks
            program._bricklib_layers = self.layers
            program._bricklib_grain = self.grain
        return program

    def clear(self):
        self._variants.clear()
        self._cache.clear()


def _viewport_size(size: ImageSize, config: Configuration) -> ImageSize:
    """Only enlarge the framebuffer. Camera fit and padding use output pixels."""
    scale = dict(config.settings)["supersampling"]
    if scale == 1:
        return size
    width = math.ceil(size.width_px * scale)
    height = math.ceil(size.height_px * scale)
    # Color, depth, multisample and transmission buffers coexist during a draw.
    if max(width, height) > 8192 or width * height > 24_000_000:
        raise InvalidRenderOutputError(
            f"Supersampling requires {width} × {height} pixels. "
            "Reduce the scale or output size to fit 24 MP and 8192 px per side."
        )
    return ImageSize(width, height)


def _make_offscreen_renderer(
    resolved_output: ResolvedRenderOutput,
    dependencies: TrimeshPyrenderDependencies,
    opengl_platform: OpenGlPlatform | None,
    config: Configuration = DEFAULT_RENDERER,
) -> Any:
    size = _viewport_size(resolved_output.pixel_size, config)
    with _native_opengl_context_initialization(opengl_platform):
        for attempt in range(_NATIVE_OPENGL_DISPLAY_RETRY_ATTEMPTS):
            try:
                renderer = dependencies.pyrender.OffscreenRenderer(
                    viewport_width=size.width_px,
                    viewport_height=size.height_px,
                )
                internal = getattr(renderer, "_renderer", None)
                if hasattr(internal, "_sorted_mesh_nodes"):
                    internal._sorted_mesh_nodes = _ordered_mesh_nodes
                if hasattr(internal, "_bind_lighting"):
                    install_shadow_controls(internal)
                    install_ambient(internal, dependencies.pyrender)
                if hasattr(internal, "_program_cache"):
                    internal._program_cache = _ContextPrograms(
                        internal._program_cache, config
                    )
                return renderer
            except IndexError as exc:
                if not _is_native_opengl_display_unavailable(exc, opengl_platform):
                    raise
                if attempt == _NATIVE_OPENGL_DISPLAY_RETRY_ATTEMPTS - 1:
                    raise
                time.sleep(_NATIVE_OPENGL_DISPLAY_RETRY_SECONDS)

    raise AssertionError("Native OpenGL context retry loop did not return")


def _is_native_opengl_display_unavailable(
    exc: IndexError,
    opengl_platform: OpenGlPlatform | None,
) -> bool:
    effective_platform = (
        opengl_platform.value
        if opengl_platform is not None
        else os.environ.get(_PYOPENGL_PLATFORM_ENV, OpenGlPlatform.NATIVE.value)
    )
    return (
        effective_platform == OpenGlPlatform.NATIVE.value
        and str(exc) == "list index out of range"
    )


@contextlib.contextmanager
def _native_opengl_context_initialization(
    opengl_platform: OpenGlPlatform | None,
):
    lock_path = os.environ.get(_NATIVE_OPENGL_CONTEXT_LOCK_ENV)
    if not lock_path or opengl_platform not in {None, OpenGlPlatform.NATIVE}:
        yield
        return

    lock_fd = os.open(lock_path, os.O_WRONLY | os.O_CREAT, 0o644)
    deadline = time.monotonic() + _NATIVE_OPENGL_CONTEXT_TIMEOUT_SECONDS
    try:
        while True:
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise RenderBackendError(
                        "Timed out waiting to initialize a native OpenGL context"
                    ) from None
                time.sleep(0.05)

        watchdog = threading.Timer(
            _NATIVE_OPENGL_CONTEXT_TIMEOUT_SECONDS,
            _abort_stalled_native_opengl_context_initialization,
        )
        watchdog.name = "bricklib-native-opengl-context-watchdog"
        watchdog.daemon = True
        watchdog.start()
        try:
            yield
        finally:
            watchdog.cancel()
            fcntl.flock(lock_fd, fcntl.LOCK_UN)
    finally:
        os.close(lock_fd)


def _abort_stalled_native_opengl_context_initialization() -> None:
    message = (
        "Native OpenGL context initialization exceeded 60 seconds; "
        "terminating the worker process.\n"
    )
    try:
        os.write(2, message.encode("utf-8"))
    finally:
        os._exit(70)


def _format_pyrender_render_error(
    exc: Exception,
    opengl_platform: OpenGlPlatform | None,
) -> str:
    message = f"pyrender failed to render the scene ({type(exc).__name__}: {exc})"
    if isinstance(exc, IndexError) and str(exc) == "list index out of range":
        platform = (
            opengl_platform.value
            if opengl_platform is not None
            else os.environ.get(_PYOPENGL_PLATFORM_ENV, "native")
        )
        message += (
            f"; the {platform!r} OpenGL platform could not create an offscreen "
            "context. Native pyglet rendering requires access to a display; "
            "headless rendering requires a working EGL or OSMesa installation."
        )

    return message


def _patch_numpy_removed_aliases(dependencies: TrimeshPyrenderDependencies) -> None:
    numpy = dependencies.numpy
    if not hasattr(numpy, "infty"):
        numpy.infty = numpy.inf


def _patch_pyrender_draw_elements_instanced(
    dependencies: TrimeshPyrenderDependencies,
) -> None:
    renderer_module = getattr(dependencies.pyrender, "renderer", None)
    if renderer_module is None:
        return

    original = getattr(renderer_module, "glDrawElementsInstanced", None)
    if original is None or getattr(original, _DRAW_ELEMENTS_PATCH_ATTRIBUTE, False):
        return

    def draw_elements_instanced(
        mode: Any,
        count: Any,
        index_type: Any,
        indices: Any,
        instance_count: Any,
    ) -> Any:
        if isinstance(indices, ctypes.c_void_p) and indices.value is None:
            indices = None

        return original(mode, count, index_type, indices, instance_count)

    setattr(draw_elements_instanced, _DRAW_ELEMENTS_PATCH_ATTRIBUTE, True)
    renderer_module.glDrawElementsInstanced = draw_elements_instanced


def _patch_pyrender_gl_generators(
    dependencies: TrimeshPyrenderDependencies,
) -> None:
    for module_name, function_names in _PYRENDER_GL_GENERATORS.items():
        module = getattr(dependencies.pyrender, module_name, None)
        if module is None:
            continue

        for function_name in function_names:
            _patch_pyopengl_gl_generator(module, function_name)


def _patch_pyopengl_gl_generator(module: Any, function_name: str) -> None:
    original = getattr(module, function_name, None)
    if original is None or getattr(original, _GL_GENERATOR_PATCH_ATTRIBUTE, False):
        return

    raw = getattr(original, "wrappedOperation", original)

    def generate(count: Any, output: Any | None = None) -> Any:
        if output is not None:
            return original(count, output)

        count_int = int(count)
        generated = (ctypes.c_uint * count_int)()
        raw(count_int, generated)
        if count_int == 1:
            return int(generated[0])

        return tuple(int(generated[index]) for index in range(count_int))

    setattr(generate, _GL_GENERATOR_PATCH_ATTRIBUTE, True)
    setattr(module, function_name, generate)


def _make_floor_mesh(
    floor: FloorSettings,
    bounds: Bounds,
    dependencies: TrimeshPyrenderDependencies,
) -> Any:
    padding = distance_to_length(floor.padding)
    offset_z = distance_to_length(floor.offset_z)
    min_bounds, max_bounds = bounds
    min_x = min_bounds[0] - padding
    max_x = max_bounds[0] + padding
    min_y = min_bounds[1] - padding
    max_y = max_bounds[1] + padding
    if min_x == max_x:
        min_x -= 1.0
        max_x += 1.0
    if min_y == max_y:
        min_y -= 1.0
        max_y += 1.0
    z = (
        distance_to_length(floor.fixed_z)
        if floor.position == "fixed"
        else min_bounds[2] - offset_z
    )
    positions = [
        (min_x, min_y, z),
        (max_x, min_y, z),
        (max_x, max_y, z),
        (min_x, max_y, z),
    ]
    normals = [(0.0, 0.0, 1.0)] * 4
    indices = [(0, 1, 2), (0, 2, 3)]
    material = make_pyrender_material(
        dependencies.pyrender,
        ResolvedPbrMaterial(
            (
                _clamp(floor.color.red),
                _clamp(floor.color.green),
                _clamp(floor.color.blue),
                1.0,
            )
        ),
    )
    primitive = dependencies.pyrender.Primitive(
        positions=dependencies.numpy.asarray(positions, dtype=float),
        normals=dependencies.numpy.asarray(normals, dtype=float),
        indices=dependencies.numpy.asarray(indices, dtype=int),
        material=material,
        mode=_TRIANGLE_MODE,
    )
    primitive._bricklib_floor = True
    mesh = dependencies.pyrender.Mesh(primitives=[primitive])
    mesh._bricklib_floor = True
    return mesh


def _make_edge_mesh(
    mesh: Any,
    edge_style: EdgeStyle,
    object_material: ResolvedPbrMaterial,
    dependencies: TrimeshPyrenderDependencies,
    shared_edge_keys: set[tuple[Vector3, Vector3]] | None = None,
) -> Any | None:
    if _is_no_edge_shading(edge_style):
        return None

    positions, normals, indices = _feature_edge_geometry(
        mesh,
        edge_style,
        shared_edge_keys or set(),
    )
    if not indices:
        return None

    material, naturally_shaded = _make_edge_material(
        edge_style,
        object_material,
        dependencies,
    )
    primitive = dependencies.pyrender.Primitive(
        positions=dependencies.numpy.asarray(positions, dtype=float),
        normals=(
            dependencies.numpy.asarray(normals, dtype=float)
            if naturally_shaded
            else None
        ),
        indices=dependencies.numpy.asarray(indices, dtype=int),
        material=material,
        mode=_EDGE_LINE_MODE if edge_style.width_mm is None else _EDGE_STRIP_MODE,
    )
    setattr(primitive, _EDGE_DEPTH_BIAS_ATTRIBUTE, _EDGE_DEPTH_BIAS)
    return dependencies.pyrender.Mesh(primitives=[primitive])


def _feature_edge_geometry(
    mesh: Any,
    edge_style: EdgeStyle,
    shared_edge_keys: set[tuple[Vector3, Vector3]] | None = None,
) -> tuple[list[Vector3], list[Vector3], list[tuple[int, ...]]]:
    if _is_no_edge_shading(edge_style):
        return [], [], []

    positions: list[Vector3] = []
    normals: list[Vector3] = []
    indices: list[tuple[int, ...]] = []
    shared_edge_keys = shared_edge_keys or set()
    normals_by_edge = _face_normals_by_edge(mesh)
    interior_directions_by_edge = _face_interior_directions_by_edge(mesh)
    vertices = getattr(mesh, "vertices", [])
    for edge in _feature_edges(mesh, edge_style):
        edge_key = tuple(sorted(edge))
        normal = _edge_surface_normal(normals_by_edge.get(tuple(sorted(edge)), []))
        offset = scale_vector(normal, edge_style.surface_offset_mm)
        seam_side = (
            _edge_seam_side(interior_directions_by_edge.get(edge_key, []))
            if _position_edge_key(vertices, edge) in shared_edge_keys
            else None
        )
        segment_positions, segment_indices = _make_edge_segment_geometry(
            _translate_vertex(vertices[edge[0]], offset),
            _translate_vertex(vertices[edge[1]], offset),
            normal,
            edge_style.width_mm,
            len(positions),
            seam_side,
        )
        positions.extend(segment_positions)
        normals.extend([normal] * len(segment_positions))
        indices.extend(segment_indices)

    return positions, normals, indices


def _shared_mesh_edge_keys(
    meshes: tuple[TrimeshLoadedMesh, ...],
) -> set[tuple[Vector3, Vector3]]:
    counts: dict[tuple[Vector3, Vector3], int] = {}
    for loaded_mesh in meshes:
        vertices = getattr(loaded_mesh.mesh, "vertices", [])
        keys = {
            _position_edge_key(vertices, _edge_tuple(edge))
            for edge in getattr(loaded_mesh.mesh, "edges_unique", [])
        }
        for key in keys:
            counts[key] = counts.get(key, 0) + 1

    return {key for key, count in counts.items() if count > 1}


def _make_edge_segment_geometry(
    start: Vector3,
    end: Vector3,
    normal: Vector3,
    width_mm: float | None,
    vertex_offset: int,
    seam_side: Vector3 | None = None,
) -> tuple[list[Vector3], list[tuple[int, ...]]]:
    if width_mm is None:
        return [start, end], [(vertex_offset, vertex_offset + 1)]

    if seam_side is not None:
        seam_width = scale_vector(seam_side, width_mm)
        positions = [
            start,
            add_vectors(start, seam_width),
            end,
            add_vectors(end, seam_width),
        ]
        return positions, [
            (vertex_offset, vertex_offset + 1, vertex_offset + 2),
            (vertex_offset + 2, vertex_offset + 1, vertex_offset + 3),
        ]

    if seam_side is None:
        edge_direction = normalize(subtract_vectors(end, start))
        seam_side = normalize(cross_vectors(edge_direction, normal))

    half_width = scale_vector(seam_side, width_mm / 2)
    positions = [
        subtract_vectors(start, half_width),
        add_vectors(start, half_width),
        subtract_vectors(end, half_width),
        add_vectors(end, half_width),
    ]
    return positions, [
        (vertex_offset, vertex_offset + 1, vertex_offset + 2),
        (vertex_offset + 2, vertex_offset + 1, vertex_offset + 3),
    ]


def _feature_edges(mesh: Any, edge_style: EdgeStyle) -> list[tuple[int, int]]:
    if _is_no_edge_shading(edge_style):
        return []

    threshold = math.radians(edge_style.crease_angle_degrees)
    adjacency_edges = [
        _edge_tuple(edge) for edge in getattr(mesh, "face_adjacency_edges", [])
    ]
    result = [
        edge
        for edge, angle in zip(
            adjacency_edges,
            getattr(mesh, "face_adjacency_angles", []),
            strict=True,
        )
        if float(angle) >= threshold
    ]

    if edge_style.include_boundary_edges:
        adjacent = {tuple(sorted(edge)) for edge in adjacency_edges}
        result.extend(
            edge
            for edge in (
                _edge_tuple(unique_edge)
                for unique_edge in getattr(mesh, "edges_unique", [])
            )
            if tuple(sorted(edge)) not in adjacent
        )

    return result


def _face_normals_by_edge(mesh: Any) -> dict[tuple[int, int], list[Vector3]]:
    normals_by_edge: dict[tuple[int, int], list[Vector3]] = {}
    for face, normal in zip(
        getattr(mesh, "faces", []),
        getattr(mesh, "face_normals", []),
        strict=True,
    ):
        vector = _vector_tuple(normal)
        for index in range(len(face)):
            edge = tuple(sorted((int(face[index - 1]), int(face[index]))))
            normals_by_edge.setdefault(edge, []).append(vector)

    return normals_by_edge


def _face_interior_directions_by_edge(
    mesh: Any,
) -> dict[tuple[int, int], list[Vector3]]:
    directions_by_edge: dict[tuple[int, int], list[Vector3]] = {}
    vertices = getattr(mesh, "vertices", [])
    for face in getattr(mesh, "faces", []):
        face_vertices = [int(index) for index in face]
        centroid = _centroid(vertices, face_vertices)
        for index in range(len(face_vertices)):
            edge = (face_vertices[index - 1], face_vertices[index])
            edge_key = tuple(sorted(edge))
            edge_start = _vertex_tuple(vertices[edge[0]])
            edge_end = _vertex_tuple(vertices[edge[1]])
            edge_direction = normalize(subtract_vectors(edge_end, edge_start))
            midpoint = scale_vector(add_vectors(edge_start, edge_end), 0.5)
            direction = subtract_vectors(centroid, midpoint)
            direction = subtract_vectors(
                direction,
                scale_vector(edge_direction, dot_vectors(direction, edge_direction)),
            )
            try:
                directions_by_edge.setdefault(edge_key, []).append(normalize(direction))
            except UnsupportedRenderGeometryError:
                continue

    return directions_by_edge


def _edge_seam_side(directions: list[Vector3]) -> Vector3 | None:
    if not directions:
        return None

    combined = (
        sum(direction[0] for direction in directions),
        sum(direction[1] for direction in directions),
        sum(direction[2] for direction in directions),
    )
    try:
        return normalize(combined)
    except UnsupportedRenderGeometryError:
        return directions[0]


def _edge_surface_normal(normals: list[Vector3]) -> Vector3:
    if not normals:
        raise UnsupportedRenderGeometryError(
            "Cannot render feature edges for a mesh without face normals"
        )

    combined = (
        sum(normal[0] for normal in normals),
        sum(normal[1] for normal in normals),
        sum(normal[2] for normal in normals),
    )
    try:
        return normalize(combined)
    except UnsupportedRenderGeometryError:
        return normalize(normals[0])


def _make_edge_material(
    edge_style: EdgeStyle,
    object_material: ResolvedPbrMaterial,
    dependencies: TrimeshPyrenderDependencies,
) -> tuple[Any, bool]:
    shading = edge_style.shading
    if isinstance(shading, NoEdgeShading):
        raise UnsupportedRenderGeometryError("No-edge shading has no render material")

    if isinstance(shading, NaturalChamferShading):
        return make_pyrender_material(dependencies.pyrender, object_material), True

    if isinstance(shading, FixedEdgeShading):
        color = _color_to_rgba(shading.color)
        return _make_emissive_edge_material(color, dependencies), False

    if isinstance(shading, RelativeEdgeShading):
        color = _relative_edge_color(object_material.rgba, shading.lightness_delta)
        return _make_emissive_edge_material(color, dependencies), False

    raise UnsupportedRenderGeometryError(
        f"Unsupported edge shading type {type(shading).__name__}"
    )


def _is_no_edge_shading(edge_style: EdgeStyle) -> bool:
    return isinstance(edge_style.shading, NoEdgeShading)


def _relative_edge_color(
    rgba: tuple[float, float, float, float],
    lightness_delta: float,
) -> tuple[float, float, float, float]:
    hue, lightness, saturation = colorsys.rgb_to_hls(*rgba[:3])
    adjusted_lightness = min(1.0, max(0.0, lightness + lightness_delta))
    red, green, blue = colorsys.hls_to_rgb(hue, adjusted_lightness, saturation)
    return red, green, blue, rgba[3]


def _make_emissive_edge_material(
    color: tuple[float, float, float, float],
    dependencies: TrimeshPyrenderDependencies,
) -> Any:
    emissive = tuple(channel**1.1 for channel in color[:3])
    return dependencies.pyrender.MetallicRoughnessMaterial(
        baseColorFactor=(0.0, 0.0, 0.0, color[3]),
        emissiveFactor=emissive,
        metallicFactor=0.0,
        roughnessFactor=1.0,
        alphaMode="BLEND" if color[3] < 1.0 else "OPAQUE",
        doubleSided=True,
    )


def _translate_vertex(vertex: Any, offset: Vector3) -> Vector3:
    return (
        float(vertex[0]) + offset[0],
        float(vertex[1]) + offset[1],
        float(vertex[2]) + offset[2],
    )


def _vertex_tuple(vertex: Any) -> Vector3:
    return float(vertex[0]), float(vertex[1]), float(vertex[2])


def _centroid(vertices: Any, indices: list[int]) -> Vector3:
    return (
        sum(float(vertices[index][0]) for index in indices) / len(indices),
        sum(float(vertices[index][1]) for index in indices) / len(indices),
        sum(float(vertices[index][2]) for index in indices) / len(indices),
    )


def _vector_tuple(vector: Any) -> Vector3:
    return float(vector[0]), float(vector[1]), float(vector[2])


def _edge_tuple(edge: Any) -> tuple[int, int]:
    return int(edge[0]), int(edge[1])


def _position_edge_key(
    vertices: Any,
    edge: tuple[int, int],
) -> tuple[Vector3, Vector3]:
    points = sorted(
        tuple(round(float(channel), _EDGE_KEY_DIGITS) for channel in vertices[index])
        for index in edge
    )
    return points[0], points[1]


def _color_to_rgba(color: RgbaColor) -> tuple[float, float, float, float]:
    return (
        _clamp(color.red),
        _clamp(color.green),
        _clamp(color.blue),
        _clamp(color.alpha),
    )


def _color_to_rgb(color: RgbColor) -> tuple[float, float, float]:
    return (
        linear_channel(color.red),
        linear_channel(color.green),
        linear_channel(color.blue),
    )


def _clamp(value: float) -> float:
    return min(1.0, max(0.0, value))


def _matrix_to_numpy(
    matrix: Matrix4,
    dependencies: TrimeshPyrenderDependencies,
) -> Any:
    return dependencies.numpy.array(matrix, dtype=float)


def _encode_png(
    color: Any,
    dependencies: TrimeshPyrenderDependencies,
    size: ImageSize,
    *,
    picking=False,
) -> bytes:
    image_buffer = io.BytesIO()
    image = dependencies.pillow_image.fromarray(color)
    target = (size.width_px, size.height_px)
    if image.size != target:
        filters = dependencies.pillow_image.Resampling
        # ID masks cannot interpolate. Pillow filters RGBA with premultiplied alpha.
        image = image.resize(target, filters.NEAREST if picking else filters.LANCZOS)
    image.save(image_buffer, format="PNG")
    return image_buffer.getvalue()


def _direction_pose(direction: Vector3) -> Matrix4:
    return make_look_at_pose((0.0, 0.0, 0.0), normalize(direction), _safe_up(direction))


def _translation_pose(position: Vector3) -> Matrix4:
    return (
        (1.0, 0.0, 0.0, position[0]),
        (0.0, 1.0, 0.0, position[1]),
        (0.0, 0.0, 1.0, position[2]),
        (0.0, 0.0, 0.0, 1.0),
    )


def _safe_up(direction: Vector3) -> Vector3:
    normalized = normalize(direction)
    default_up = (0.0, 0.0, 1.0)
    if abs(dot_vectors(normalized, default_up)) < 0.95:
        return default_up

    return (0.0, 1.0, 0.0)


def _safe_camera_up(forward: Vector3, requested_up: Vector3) -> Vector3:
    up = normalize(requested_up)
    if abs(dot_vectors(forward, up)) < 0.95:
        return up

    return _safe_up(forward)


def _bounds_corners(bounds: Bounds) -> list[Vector3]:
    return [
        (x, y, z)
        for x in (bounds[0][0], bounds[1][0])
        for y in (bounds[0][1], bounds[1][1])
        for z in (bounds[0][2], bounds[1][2])
    ]
