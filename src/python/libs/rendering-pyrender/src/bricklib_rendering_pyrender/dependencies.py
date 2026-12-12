from __future__ import annotations

import dataclasses
import enum
import importlib
import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from bricklib_rendering.errors import MissingRenderDependencyError

_PYOPENGL_PLATFORM_ENV = "PYOPENGL_PLATFORM"


class OpenGlPlatform(enum.Enum):
    """
    OpenGL context platform requested for pyrender offscreen rendering.
    """

    NATIVE = "native"
    EGL = "egl"
    OSMESA = "osmesa"


@dataclasses.dataclass(frozen=True)
class TrimeshPyrenderDependencies:
    """
    Lazily imported third-party modules used by the trimesh/pyrender backend.
    """

    numpy: Any
    pillow_image: Any
    pyrender: Any
    trimesh: Any


def import_trimesh_pyrender_dependencies(
    opengl_platform: OpenGlPlatform | None = None,
) -> TrimeshPyrenderDependencies:
    """
    Import optional backend dependencies and report a backend-specific error.
    """
    try:
        with pyopengl_platform_environment(opengl_platform):
            numpy = importlib.import_module("numpy")
            pillow_image = importlib.import_module("PIL.Image")
            pyrender = importlib.import_module("pyrender")
            trimesh = importlib.import_module("trimesh")
    except ImportError as exc:
        effective_platform = _effective_pyopengl_platform(opengl_platform)
        platform_note = (
            f" for the {effective_platform!r} OpenGL platform"
            if effective_platform is not None
            else ""
        )
        raise MissingRenderDependencyError(
            "The trimesh/pyrender backend requires the 'rendering' extra"
            f"{platform_note}: numpy, Pillow, trimesh, and pyrender. "
            "Headless platforms may also require system EGL or OSMesa libraries."
        ) from exc

    return TrimeshPyrenderDependencies(
        numpy=numpy,
        pillow_image=pillow_image,
        pyrender=pyrender,
        trimesh=trimesh,
    )


def _effective_pyopengl_platform(
    opengl_platform: OpenGlPlatform | None,
) -> str | None:
    if opengl_platform is not None:
        return opengl_platform.value
    return os.environ.get(_PYOPENGL_PLATFORM_ENV)


@contextmanager
def pyopengl_platform_environment(
    opengl_platform: OpenGlPlatform | None,
) -> Iterator[None]:
    """
    Temporarily apply the PyOpenGL platform environment override.
    """
    if opengl_platform is None:
        yield
        return

    old_value = os.environ.get(_PYOPENGL_PLATFORM_ENV)
    if opengl_platform == OpenGlPlatform.NATIVE:
        os.environ.pop(_PYOPENGL_PLATFORM_ENV, None)
    else:
        os.environ[_PYOPENGL_PLATFORM_ENV] = opengl_platform.value

    try:
        yield
    finally:
        if old_value is None:
            os.environ.pop(_PYOPENGL_PLATFORM_ENV, None)
        else:
            os.environ[_PYOPENGL_PLATFORM_ENV] = old_value
