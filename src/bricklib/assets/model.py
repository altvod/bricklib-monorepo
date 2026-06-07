from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Any

from bricklib.assets.references import AssetRef, EntityRef


@dataclasses.dataclass(frozen=True)
class Asset:
    """
    Loaded asset with shared identity, source, and structural placement metadata.
    """

    ref: AssetRef
    source_path: Path | None
    value: Any
    structural_parent: EntityRef | None = None

    @property
    def source_filename(self) -> str | None:
        """
        Return the source filename when the asset is file-backed.
        """
        return self.source_path.name if self.source_path is not None else None
