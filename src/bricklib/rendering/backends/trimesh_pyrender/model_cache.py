from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from bricklib.geometry.primitives.quantity import Distance, DistanceUnit
from bricklib.models.reference import (
    FileModelReference,
    GeneratedRegularObjectModelReference,
    GeneratedRegularObjectType,
    ModelReference,
)
from bricklib.rendering.backends.trimesh_pyrender.dependencies import (
    OpenGlPlatform,
    TrimeshPyrenderDependencies,
    import_trimesh_pyrender_dependencies,
)
from bricklib.rendering.errors import ModelLoadError

_RENDERER_LENGTH_UNIT = "millimeters"


class TrimeshModelCache:
    """
    Loads model references with trimesh and keeps immutable scene templates.
    """

    def __init__(
        self,
        model_base_path: str | Path,
        dependencies: TrimeshPyrenderDependencies | None = None,
        opengl_platform: OpenGlPlatform | None = None,
    ) -> None:
        self._model_base_path = Path(model_base_path)
        self._dependencies = dependencies
        self._opengl_platform = opengl_platform
        self._cache: dict[object, Any] = {}

    def load(self, model_reference: ModelReference) -> Any:
        """
        Load a model reference and return a fresh copy of the cached scene.
        """
        if isinstance(model_reference, GeneratedRegularObjectModelReference):
            key = _generated_cache_key(model_reference)
            if key not in self._cache:
                self._cache[key] = self._generate_regular_object(model_reference)

            return self._cache[key].copy()

        if not isinstance(model_reference, FileModelReference):
            raise ModelLoadError(
                f"Unsupported model reference type {type(model_reference).__name__}"
            )

        path = self.resolve_path(model_reference)
        if path not in self._cache:
            self._cache[path] = self._load_scene(path)

        return self._cache[path].copy()

    def resolve_path(self, model_reference: ModelReference) -> Path:
        """
        Resolve a model reference against the configured model base path.
        """
        if not isinstance(model_reference, FileModelReference):
            raise ModelLoadError(
                f"Cannot resolve non-file model reference "
                f"{type(model_reference).__name__}"
            )
        path = Path(model_reference.filename)
        if not path.is_absolute():
            path = self._model_base_path / path

        return path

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

    def _load_scene(self, path: Path) -> Any:
        dependencies = self.dependencies
        try:
            loaded = dependencies.trimesh.load(
                str(path),
                force="scene",
                process=False,
            )
        except Exception as exc:
            raise ModelLoadError(f"Could not load model {path}") from exc

        if isinstance(loaded, dependencies.trimesh.Scene):
            return self._convert_to_renderer_units(path, loaded)

        if isinstance(loaded, dependencies.trimesh.Trimesh):
            return self._convert_to_renderer_units(
                path,
                dependencies.trimesh.Scene(loaded),
            )

        raise ModelLoadError(
            f"Model {path} loaded as unsupported type {type(loaded).__name__}"
        )

    def _convert_to_renderer_units(self, path: Path, scene: Any) -> Any:
        try:
            return scene.convert_units(_RENDERER_LENGTH_UNIT)
        except Exception as exc:
            raise ModelLoadError(
                f"Could not convert model {path} to {_RENDERER_LENGTH_UNIT}"
            ) from exc

    def _generate_regular_object(
        self,
        model_reference: GeneratedRegularObjectModelReference,
    ) -> Any:
        dependencies = self.dependencies
        dimension = _distance_to_millimeters(model_reference.dimension)
        if dimension <= 0:
            raise ModelLoadError("Generated regular object dimension must be positive")

        if model_reference.shape == GeneratedRegularObjectType.CUBE:
            mesh = dependencies.trimesh.creation.box(
                extents=(dimension, dimension, dimension)
            )
        elif model_reference.shape == GeneratedRegularObjectType.SPHERE:
            mesh = dependencies.trimesh.creation.icosphere(
                subdivisions=3,
                radius=dimension / 2,
            )
        elif model_reference.shape == GeneratedRegularObjectType.DODECAHEDRON:
            mesh = _generate_dodecahedron_mesh(dependencies, dimension)
        else:
            raise ModelLoadError(
                f"Unsupported generated regular object shape "
                f"{model_reference.shape.value!r}"
            )

        mesh.metadata["name"] = f"generated-{model_reference.shape.value}"
        scene = dependencies.trimesh.Scene(mesh)
        scene.units = _RENDERER_LENGTH_UNIT
        return scene


def _generated_cache_key(
    model_reference: GeneratedRegularObjectModelReference,
) -> tuple[str, str, str]:
    return (
        "generated-regular-object",
        model_reference.shape.value,
        str(_distance_to_millimeters(model_reference.dimension)),
    )


def _distance_to_millimeters(distance: Distance) -> float:
    if distance.unit == DistanceUnit.MILLIMETERS:
        return float(distance.value)
    if distance.unit == DistanceUnit.METERS:
        return float(distance.value * 1000)
    raise ModelLoadError(f"Unsupported generated object distance unit {distance.unit}")


def _generate_dodecahedron_mesh(
    dependencies: TrimeshPyrenderDependencies,
    dimension: float,
) -> Any:
    phi = (1 + math.sqrt(5)) / 2
    inverse_phi = 1 / phi
    vertices = [
        (x, y, z) for x in (-1.0, 1.0) for y in (-1.0, 1.0) for z in (-1.0, 1.0)
    ]
    vertices.extend(
        [(0.0, y * inverse_phi, z * phi) for y in (-1.0, 1.0) for z in (-1.0, 1.0)]
    )
    vertices.extend(
        [(x * inverse_phi, y * phi, 0.0) for x in (-1.0, 1.0) for y in (-1.0, 1.0)]
    )
    vertices.extend(
        [(x * phi, 0.0, z * inverse_phi) for x in (-1.0, 1.0) for z in (-1.0, 1.0)]
    )
    mesh = dependencies.trimesh.Trimesh(
        vertices=dependencies.numpy.array(vertices, dtype=float),
        process=True,
    ).convex_hull
    extents = getattr(mesh, "extents", None)
    current_dimension = float(max(extents)) if extents is not None else 0.0
    if current_dimension <= 0:
        raise ModelLoadError("Could not generate dodecahedron preview mesh")

    mesh.apply_scale(dimension / current_dimension)
    return mesh
