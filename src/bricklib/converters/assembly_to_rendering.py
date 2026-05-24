from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from types import MappingProxyType

from bricklib.assembly.state import AssemblyState, PlacedBrick
from bricklib.converters.render_reference import BrickRenderReference
from bricklib.ids.assembly import AssemblyPartId, BrickInstanceId
from bricklib.rendering.material import Color
from bricklib.rendering.scene import RenderObject, RenderScene, RenderStyle


class MissingRenderReferenceError(Exception):
    """
    Raised when a placed assembly brick has no renderer-facing assets.
    """


@dataclasses.dataclass(frozen=True)
class AssemblyRenderSceneSpec:
    """
    Describes how placed assembly objects should be projected into a render scene.
    """

    background: Color
    render_references: Mapping[BrickInstanceId, BrickRenderReference]
    assembly_part_id: AssemblyPartId | None = None
    styles: Mapping[BrickInstanceId, RenderStyle] = dataclasses.field(
        default_factory=dict
    )

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "render_references",
            MappingProxyType(dict(self.render_references)),
        )
        object.__setattr__(self, "styles", MappingProxyType(dict(self.styles)))


class AssemblyRenderSceneBuilder:
    """
    Builds renderer-facing scenes from assembly state and render references.
    """

    def build_scene(
        self,
        state: AssemblyState,
        spec: AssemblyRenderSceneSpec,
    ) -> RenderScene:
        """
        Build a render scene from placed assembly objects.
        """
        return RenderScene(
            objects=tuple(
                self._make_render_object(placed_brick, spec)
                for placed_brick in state.get_objects(spec.assembly_part_id)
            ),
            background=spec.background,
        )

    def _make_render_object(
        self,
        placed_brick: PlacedBrick,
        spec: AssemblyRenderSceneSpec,
    ) -> RenderObject:
        render_reference = self._get_render_reference(
            placed_brick.brick_instance_id,
            spec.render_references,
        )
        return RenderObject(
            id=placed_brick.brick_instance_id.value,
            model=render_reference.model,
            materialization=render_reference.materialization,
            transform=placed_brick.transform,
            style=spec.styles.get(placed_brick.brick_instance_id, RenderStyle()),
        )

    def _get_render_reference(
        self,
        brick_instance_id: BrickInstanceId,
        render_references: Mapping[BrickInstanceId, BrickRenderReference],
    ) -> BrickRenderReference:
        try:
            return render_references[brick_instance_id]
        except KeyError:
            raise MissingRenderReferenceError(
                f"No render reference configured for brick {brick_instance_id.value!r}"
            ) from None
