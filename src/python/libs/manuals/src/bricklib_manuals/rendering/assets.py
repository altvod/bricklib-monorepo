from __future__ import annotations

import abc
import dataclasses

from bricklib_core.geometry.primitives.transformation import Transformation
from bricklib_core.models.asset_reference import MaterializedBrickAssetReference
from bricklib_core.models.reference import ModelReference
from bricklib_rendering.materialization import RenderMaterialization


def _identity_transform() -> Transformation:
    return Transformation(())


@dataclasses.dataclass(frozen=True)
class StepRenderAsset:
    """
    Renderer-facing assets for one materialized brick definition.
    """

    model: ModelReference
    materialization: RenderMaterialization
    model_offset: Transformation = dataclasses.field(
        default_factory=_identity_transform
    )


class StepRenderAssetResolver(abc.ABC):
    """
    Resolves manual step materialized-brick references to render assets.
    """

    @abc.abstractmethod
    def resolve_asset(
        self,
        materialized_brick_id: MaterializedBrickAssetReference,
    ) -> StepRenderAsset:
        """
        Resolve assets for one materialized brick ID.
        """
