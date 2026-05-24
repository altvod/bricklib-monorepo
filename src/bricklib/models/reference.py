from __future__ import annotations

import dataclasses


@dataclasses.dataclass(frozen=True)
class ModelReference:
    """
    Identifies a 3D model without loading or interpreting its geometry.
    """

    filename: str
