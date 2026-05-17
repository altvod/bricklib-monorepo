from __future__ import annotations

import dataclasses

from bricklib.assembly.brick import ModelReference
from bricklib.geometry.primitives.transformation import Transformation
from bricklib.registry.materialization import Materialization
from bricklib.rendering.camera import (
    Camera,
    FitObjects,
    FitTarget,
    FitVisibleObjects,
    FitWholeScene,
)
from bricklib.rendering.errors import UnknownRenderObjectError
from bricklib.rendering.lighting import Light
from bricklib.rendering.material import Color
from bricklib.rendering.output import RenderOutput


@dataclasses.dataclass(frozen=True)
class RenderStyle:
    """
    Per-object rendering style overrides.
    """

    visible: bool = True
    opacity_multiplier: float = 1.0
    highlight: Color | None = None
    ghosted: bool = False


@dataclasses.dataclass(frozen=True)
class RenderObject:
    """
    One renderable object in a scene.
    """

    id: str
    model: ModelReference
    materialization: Materialization
    transform: Transformation
    style: RenderStyle = dataclasses.field(default_factory=RenderStyle)


@dataclasses.dataclass(frozen=True)
class RenderScene:
    """
    Renderer-facing scene containing objects and background color.
    """

    objects: tuple[RenderObject, ...]
    background: Color

    def get_fit_objects(self, target: FitTarget) -> tuple[RenderObject, ...]:
        """
        Return the objects that should be used for camera fitting.
        """
        if isinstance(target, FitWholeScene):
            return self.objects

        if isinstance(target, FitVisibleObjects):
            return tuple(
                render_object
                for render_object in self.objects
                if render_object.style.visible
            )

        if isinstance(target, FitObjects):
            objects_by_id = {
                render_object.id: render_object for render_object in self.objects
            }
            missing_ids = [
                object_id
                for object_id in target.object_ids
                if object_id not in objects_by_id
            ]
            if missing_ids:
                raise UnknownRenderObjectError(
                    f"Unknown render object IDs: {', '.join(missing_ids)}"
                )

            return tuple(objects_by_id[object_id] for object_id in target.object_ids)

        raise UnknownRenderObjectError(
            f"Unsupported fit target {type(target).__name__}"
        )


@dataclasses.dataclass(frozen=True)
class RenderPreset:
    """
    Rendering settings shared across a render request.
    """

    name: str
    output: RenderOutput
    camera: Camera
    lights: tuple[Light, ...]


@dataclasses.dataclass(frozen=True)
class RenderRequest:
    """
    Complete renderer input: scene plus selected render settings.
    """

    scene: RenderScene
    preset: RenderPreset
