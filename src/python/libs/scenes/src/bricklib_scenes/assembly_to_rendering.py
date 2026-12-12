from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from types import MappingProxyType

from bricklib_assembly.state import AssemblyState, PlacedBrick
from bricklib_core.colors.model import RgbaColor
from bricklib_core.geometry.preprocessing.transformation import (
    TransformationPreprocessor,
)
from bricklib_core.geometry.primitives.transformation import Transformation
from bricklib_core.ids.assembly import BrickInstanceId, SubassemblyId
from bricklib_rendering.converters.render_reference import BrickRenderReference
from bricklib_rendering.scene import RenderObject, RenderScene, RenderStyle

_TRANSFORMATION_PREPROCESSOR = TransformationPreprocessor()


class MissingRenderReferenceError(Exception):
    """
    Raised when a placed assembly brick has no renderer-facing assets.
    """


@dataclasses.dataclass(frozen=True)
class AssemblyRenderSceneSpec:
    """
    Describes how placed assembly objects should be projected into a render scene.
    """

    background: RgbaColor
    render_references: Mapping[BrickInstanceId, BrickRenderReference]
    subassembly_id: SubassemblyId | None = None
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
                for placed_brick in state.get_objects(spec.subassembly_id)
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
            transform=_compose_transformations(
                placed_brick.model_offset,
                placed_brick.transform,
            ),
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


def _compose_transformations(
    first: Transformation,
    *others: Transformation,
) -> Transformation:
    return _TRANSFORMATION_PREPROCESSOR.compose(first, *others)
