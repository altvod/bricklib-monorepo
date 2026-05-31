from __future__ import annotations

import abc
import dataclasses

from bricklib.models.asset_reference import MaterializedBrickAssetReference
from bricklib.models.reference import ModelReference
from bricklib.rendering.materialization import RenderMaterialization


@dataclasses.dataclass(frozen=True)
class StepRenderAsset:
    """
    Renderer-facing assets for one materialized brick definition.
    """

    model: ModelReference
    materialization: RenderMaterialization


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
