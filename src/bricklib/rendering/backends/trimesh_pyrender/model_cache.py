from __future__ import annotations

from pathlib import Path
from typing import Any

from bricklib.models.reference import ModelReference
from bricklib.rendering.backends.trimesh_pyrender.dependencies import (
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
    ) -> None:
        self._model_base_path = Path(model_base_path)
        self._dependencies = dependencies
        self._cache: dict[Path, Any] = {}

    def load(self, model_reference: ModelReference) -> Any:
        """
        Load a model reference and return a fresh copy of the cached scene.
        """
        path = self.resolve_path(model_reference)
        if path not in self._cache:
            self._cache[path] = self._load_scene(path)

        return self._cache[path].copy()

    def resolve_path(self, model_reference: ModelReference) -> Path:
        """
        Resolve a model reference against the configured model base path.
        """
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
            self._dependencies = import_trimesh_pyrender_dependencies()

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
