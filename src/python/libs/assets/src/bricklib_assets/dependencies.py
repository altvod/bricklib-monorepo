from __future__ import annotations

import dataclasses

from bricklib_assets.references import AssetRef
from bricklib_expressions.evaluation.nodes import FormulaSourceSpan


@dataclasses.dataclass(frozen=True)
class AssetReferenceOccurrence:
    """
    One extracted reference between shared asset references.
    """

    source: AssetRef
    target: AssetRef
    field_path: str
    raw_value: str
    resolved: bool
    source_span: FormulaSourceSpan | None = None
    message: str | None = None
