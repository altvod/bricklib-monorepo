from __future__ import annotations

import dataclasses
from collections.abc import Mapping

from bricklib.assembly.brick import BrickInstanceId
from bricklib.assembly.state import AssemblyPartId, AssemblyState, PlacedBrick
from bricklib.rendering.material import Color
from bricklib.rendering.scene import RenderObject, RenderScene, RenderStyle


@dataclasses.dataclass(frozen=True)
class AssemblyRenderSceneSpec:
    """
    Describes how placed assembly objects should be projected into a render scene.
    """

    background: Color
    assembly_part_id: AssemblyPartId | None = None
    styles: Mapping[BrickInstanceId, RenderStyle] = dataclasses.field(
        default_factory=dict
    )


class AssemblyRenderSceneBuilder:
    """
    Builds renderer-facing scenes from assembly state.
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
        return RenderObject(
            id=placed_brick.brick_instance_id.value,
            model=placed_brick.model,
            materialization=placed_brick.materialization,
            transform=placed_brick.transform,
            style=spec.styles.get(placed_brick.brick_instance_id, RenderStyle()),
        )
