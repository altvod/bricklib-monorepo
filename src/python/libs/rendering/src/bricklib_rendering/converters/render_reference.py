from __future__ import annotations

import dataclasses

from bricklib_core.models.reference import ModelReference
from bricklib_rendering.materialization import RenderMaterialization


@dataclasses.dataclass(frozen=True)
class BrickRenderReference:
    """
    Renderer-facing assets associated with one instantiated brick.
    """

    model: ModelReference
    materialization: RenderMaterialization
