from __future__ import annotations

import dataclasses
import importlib
from typing import Any

from bricklib.rendering.errors import MissingRenderDependencyError


@dataclasses.dataclass(frozen=True)
class TrimeshPyrenderDependencies:
    """
    Lazily imported third-party modules used by the trimesh/pyrender backend.
    """

    numpy: Any
    pillow_image: Any
    pyrender: Any
    trimesh: Any


def import_trimesh_pyrender_dependencies() -> TrimeshPyrenderDependencies:
    """
    Import optional backend dependencies and report a backend-specific error.
    """
    try:
        numpy = importlib.import_module("numpy")
        pillow_image = importlib.import_module("PIL.Image")
        pyrender = importlib.import_module("pyrender")
        trimesh = importlib.import_module("trimesh")
    except ImportError as exc:
        raise MissingRenderDependencyError(
            "The trimesh/pyrender backend requires the 'rendering' extra: "
            "numpy, Pillow, trimesh, and pyrender."
        ) from exc

    return TrimeshPyrenderDependencies(
        numpy=numpy,
        pillow_image=pillow_image,
        pyrender=pyrender,
        trimesh=trimesh,
    )
