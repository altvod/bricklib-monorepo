from __future__ import annotations

import dataclasses
import io
import math
from pathlib import Path
from typing import Any

from bricklib.rendering.backends.trimesh_pyrender.dependencies import (
    TrimeshPyrenderDependencies,
    import_trimesh_pyrender_dependencies,
)
from bricklib.rendering.backends.trimesh_pyrender.material import (
    RenderMaterialResolver,
    make_pyrender_material,
)
from bricklib.rendering.backends.trimesh_pyrender.matrix import (
    Bounds,
    Matrix4,
    Vector3,
    bounds_center,
    combine_bounds,
    cross_vectors,
    direction_to_tuple,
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
from bricklib.rendering.backends.trimesh_pyrender.model_cache import TrimeshModelCache
from bricklib.rendering.camera import (
    DirectionalCamera,
    PositionalCamera,
)
from bricklib.rendering.errors import (
    InvalidRenderOutputError,
    RenderBackendError,
    UnsupportedRenderFramingError,
    UnsupportedRenderGeometryError,
)
from bricklib.rendering.framing import CameraFraming, FitCameraFraming
from bricklib.rendering.lighting import AmbientLight, DirectionalLight, PointLight
from bricklib.rendering.material import Color, RenderMaterialLibrary
from bricklib.rendering.output import ResolvedRenderOutput
from bricklib.rendering.renderer import Renderer
from bricklib.rendering.result import RenderResult
from bricklib.rendering.scene import RenderObject, RenderRequest


@dataclasses.dataclass(frozen=True)
class _LoadedMesh:
    """
    One trimesh mesh extracted from a model scene.
    """

    part_id: str | None
    mesh: Any
    bounds: Bounds


@dataclasses.dataclass(frozen=True)
class _LoadedObject:
    """
    Render object plus extracted mesh and bounds data.
    """

    render_object: RenderObject
    transform: Matrix4
    meshes: tuple[_LoadedMesh, ...]
    bounds: Bounds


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
        smooth: bool = False,
    ) -> None:
        self._dependencies = dependencies
        self._model_cache = model_cache or TrimeshModelCache(
            model_base_path,
            dependencies=dependencies,
        )
        self._material_resolver = RenderMaterialResolver(material_library)
        self._smooth = smooth

    @property
    def dependencies(self) -> TrimeshPyrenderDependencies:
        """
        Return lazily imported backend dependencies.
        """
        if self._dependencies is None:
            self._dependencies = import_trimesh_pyrender_dependencies()

        return self._dependencies

    def render(self, request: RenderRequest) -> RenderResult:
        """
        Render the requested scene to PNG bytes.
        """
        dependencies = self.dependencies
        resolved_output = request.preset.output.resolve()
        _validate_content_area(resolved_output)
        loaded_objects = self._load_objects(request.scene.objects)
        pyrender_scene = self._create_pyrender_scene(request, dependencies)
        self._add_mesh_nodes(pyrender_scene, loaded_objects, dependencies)
        self._add_camera(
            pyrender_scene,
            request,
            loaded_objects,
            resolved_output,
            dependencies,
        )
        self._add_lights(pyrender_scene, request, dependencies)

        renderer = dependencies.pyrender.OffscreenRenderer(
            viewport_width=resolved_output.pixel_size.width_px,
            viewport_height=resolved_output.pixel_size.height_px,
        )
        try:
            color, _depth = renderer.render(
                pyrender_scene,
                flags=dependencies.pyrender.RenderFlags.RGBA,
            )
            image = _encode_png(color, dependencies)
        except Exception as exc:
            raise RenderBackendError("pyrender failed to render the scene") from exc
        finally:
            renderer.delete()

        return RenderResult(
            image=image,
            mime_type="image/png",
            pixel_size=resolved_output.pixel_size,
            physical_size=resolved_output.physical_size,
            resolution=resolved_output.resolution,
        )

    def _load_objects(
        self,
        render_objects: tuple[RenderObject, ...],
    ) -> tuple[_LoadedObject, ...]:
        loaded_objects = []
        for render_object in render_objects:
            model_scene = self._model_cache.load(render_object.model)
            transform = transformation_to_matrix(render_object.transform)
            meshes = self._extract_meshes(model_scene)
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

    def _extract_meshes(self, model_scene: Any) -> tuple[_LoadedMesh, ...]:
        dependencies = self.dependencies
        if isinstance(model_scene, dependencies.trimesh.Trimesh):
            return (
                _LoadedMesh(
                    part_id=_mesh_part_id(model_scene),
                    mesh=model_scene,
                    bounds=_mesh_bounds(model_scene),
                ),
            )

        if not isinstance(model_scene, dependencies.trimesh.Scene):
            raise UnsupportedRenderGeometryError(
                f"Unsupported loaded model type {type(model_scene).__name__}"
            )

        meshes = self._extract_scene_graph_meshes(model_scene)
        if meshes:
            return tuple(meshes)

        meshes = self._dump_scene_meshes(model_scene)
        if meshes:
            return tuple(meshes)

        raise UnsupportedRenderGeometryError("Loaded model scene contains no meshes")

    def _extract_scene_graph_meshes(self, model_scene: Any) -> list[_LoadedMesh]:
        meshes: list[_LoadedMesh] = []
        for node_name in getattr(model_scene.graph, "nodes_geometry", []):
            try:
                transform, geometry_name = model_scene.graph[node_name]
            except Exception:
                continue

            try:
                mesh = model_scene.geometry[geometry_name].copy()
            except KeyError:
                continue

            if transform is not None:
                mesh.apply_transform(transform)

            part_id = _mesh_part_id(
                mesh,
                node_name=node_name,
                geometry_name=geometry_name,
            )
            meshes.append(
                _LoadedMesh(part_id=part_id, mesh=mesh, bounds=_mesh_bounds(mesh))
            )

        return meshes

    def _dump_scene_meshes(self, model_scene: Any) -> list[_LoadedMesh]:
        try:
            dumped = model_scene.dump(concatenate=False)
        except Exception:
            return []

        if dumped is None:
            return []

        if isinstance(dumped, list | tuple):
            meshes = list(dumped)
        else:
            meshes = [dumped]

        return [
            _LoadedMesh(
                part_id=_mesh_part_id(mesh),
                mesh=mesh,
                bounds=_mesh_bounds(mesh),
            )
            for mesh in meshes
        ]

    def _create_pyrender_scene(
        self,
        request: RenderRequest,
        dependencies: TrimeshPyrenderDependencies,
    ) -> Any:
        return dependencies.pyrender.Scene(
            bg_color=_color_to_rgba(request.scene.background),
            ambient_light=_ambient_light(request),
        )

    def _add_mesh_nodes(
        self,
        pyrender_scene: Any,
        loaded_objects: tuple[_LoadedObject, ...],
        dependencies: TrimeshPyrenderDependencies,
    ) -> None:
        for loaded_object in loaded_objects:
            render_object = loaded_object.render_object
            if not render_object.style.visible:
                continue

            pose = _matrix_to_numpy(loaded_object.transform, dependencies)
            for mesh in loaded_object.meshes:
                material = self._material_resolver.resolve(
                    render_object.materialization,
                    render_object.style,
                    part_id=mesh.part_id,
                )
                pyrender_mesh = dependencies.pyrender.Mesh.from_trimesh(
                    mesh.mesh,
                    material=make_pyrender_material(dependencies.pyrender, material),
                    smooth=self._smooth,
                )
                pyrender_scene.add(pyrender_mesh, pose=pose)

    def _add_camera(
        self,
        pyrender_scene: Any,
        request: RenderRequest,
        loaded_objects: tuple[_LoadedObject, ...],
        resolved_output: ResolvedRenderOutput,
        dependencies: TrimeshPyrenderDependencies,
    ) -> None:
        camera = request.preset.camera
        if isinstance(camera, PositionalCamera):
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

        pyrender_scene.add(pyrender_camera, pose=_matrix_to_numpy(pose, dependencies))

    def _add_lights(
        self,
        pyrender_scene: Any,
        request: RenderRequest,
        dependencies: TrimeshPyrenderDependencies,
    ) -> None:
        for light in request.preset.lights:
            if isinstance(light, AmbientLight):
                continue

            if isinstance(light, DirectionalLight):
                pyrender_light = dependencies.pyrender.DirectionalLight(
                    color=_color_to_rgb(light.color),
                    intensity=light.intensity,
                )
                pose = _direction_pose(direction_to_tuple(light.direction))
                pyrender_scene.add(
                    pyrender_light,
                    pose=_matrix_to_numpy(pose, dependencies),
                )
                continue

            if isinstance(light, PointLight):
                pyrender_light = dependencies.pyrender.PointLight(
                    color=_color_to_rgb(light.color),
                    intensity=light.intensity,
                )
                pose = _translation_pose(point_to_tuple(light.position))
                pyrender_scene.add(
                    pyrender_light,
                    pose=_matrix_to_numpy(pose, dependencies),
                )
                continue

            raise UnsupportedRenderGeometryError(
                f"Unsupported light type {type(light).__name__}"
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
    loaded_objects: tuple[_LoadedObject, ...],
    resolved_output: ResolvedRenderOutput,
    dependencies: TrimeshPyrenderDependencies,
) -> tuple[Any, Matrix4]:
    framing = _expect_fit_camera_framing(request.preset.framing)
    framing_object_ids = {
        render_object.id
        for render_object in request.scene.get_framing_objects(framing.target)
    }
    bounds_by_id = {
        loaded_object.render_object.id: loaded_object.bounds
        for loaded_object in loaded_objects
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
    pyrender_camera = dependencies.pyrender.OrthographicCamera(
        xmag=half_width,
        ymag=half_height,
        znear=0.01,
        zfar=max(distance + depth * 2 + 100.0, 1000.0),
    )
    return pyrender_camera, make_look_at_pose(eye, camera_center, up)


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


def _mesh_bounds(mesh: Any) -> Bounds:
    bounds = getattr(mesh, "bounds", None)
    if bounds is None:
        raise UnsupportedRenderGeometryError("Mesh has no bounds")

    return (
        (float(bounds[0][0]), float(bounds[0][1]), float(bounds[0][2])),
        (float(bounds[1][0]), float(bounds[1][1]), float(bounds[1][2])),
    )


def _mesh_part_id(
    mesh: Any,
    node_name: Any | None = None,
    geometry_name: Any | None = None,
) -> str | None:
    metadata = getattr(mesh, "metadata", {}) or {}
    name = metadata.get("name") or node_name or geometry_name
    if name is None:
        return None

    return str(name)


def _ambient_light(request: RenderRequest) -> tuple[float, float, float]:
    red = green = blue = 0.0
    for light in request.preset.lights:
        if isinstance(light, AmbientLight):
            red += light.color.red * light.intensity
            green += light.color.green * light.intensity
            blue += light.color.blue * light.intensity

    return (_clamp(red), _clamp(green), _clamp(blue))


def _color_to_rgba(color: Color) -> tuple[float, float, float, float]:
    return (
        _clamp(color.red),
        _clamp(color.green),
        _clamp(color.blue),
        _clamp(color.alpha),
    )


def _color_to_rgb(color: Color) -> tuple[float, float, float]:
    return (_clamp(color.red), _clamp(color.green), _clamp(color.blue))


def _clamp(value: float) -> float:
    return min(1.0, max(0.0, value))


def _matrix_to_numpy(
    matrix: Matrix4,
    dependencies: TrimeshPyrenderDependencies,
) -> Any:
    return dependencies.numpy.array(matrix, dtype=float)


def _encode_png(color: Any, dependencies: TrimeshPyrenderDependencies) -> bytes:
    image_buffer = io.BytesIO()
    dependencies.pillow_image.fromarray(color).save(image_buffer, format="PNG")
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
