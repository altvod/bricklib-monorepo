from __future__ import annotations

from pathlib import Path

from bricklib.model_inspection.model import (
    ModelInspection,
    ModelInspectionError,
    ModelInspector,
    ModelPart,
)
from bricklib.models.reference import FileModelReference, ModelReference
from bricklib.rendering.backends.trimesh_pyrender.dependencies import (
    TrimeshPyrenderDependencies,
)
from bricklib.rendering.backends.trimesh_pyrender.mesh_extraction import (
    extract_meshes,
)
from bricklib.rendering.backends.trimesh_pyrender.model_cache import TrimeshModelCache


class TrimeshModelInspector(ModelInspector):
    """
    Inspects model parts by loading models through the trimesh backend.
    """

    def __init__(
        self,
        model_base_path: str | Path,
        *,
        model_cache: TrimeshModelCache | None = None,
        dependencies: TrimeshPyrenderDependencies | None = None,
    ) -> None:
        self._model_cache = model_cache or TrimeshModelCache(
            model_base_path,
            dependencies=dependencies,
        )

    def inspect(self, model: ModelReference) -> ModelInspection:
        """
        Inspect one model reference and return its distinct named parts.
        """
        try:
            loaded = self._model_cache.load(model)
            meshes = extract_meshes(loaded, self._model_cache.dependencies)
        except Exception as exc:
            raise ModelInspectionError(
                f"Could not inspect model {_model_reference_label(model)}"
            ) from exc

        parts_by_id: dict[str, ModelPart] = {}
        unnamed_count = 0
        for index, mesh in enumerate(meshes, start=1):
            part_id = mesh.part_id
            if not part_id:
                unnamed_count += 1
                part_id = f"part-{unnamed_count}"
            parts_by_id.setdefault(
                part_id,
                ModelPart(id=part_id, source=f"mesh[{index}]"),
            )

        return ModelInspection(
            model=model,
            parts=tuple(parts_by_id.values()),
        )


def _model_reference_label(model: ModelReference) -> str:
    if isinstance(model, FileModelReference):
        return model.filename
    return type(model).__name__
