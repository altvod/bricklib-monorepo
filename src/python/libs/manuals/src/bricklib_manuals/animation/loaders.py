from __future__ import annotations

from pathlib import Path

import yaml

from bricklib_manuals.animation.style import ManualAnimationStyle
from bricklib_manuals.serialization.schemas.manual_animation import (
    ManualAnimationStyleSchema,
)


class ManualAnimationStyleLoader:
    """
    Loads reusable manual animation style YAML files.
    """

    def load(self, path: Path | str) -> ManualAnimationStyle:
        """
        Load one reusable manual animation style.
        """
        data = yaml.safe_load(Path(path).read_text())
        if not isinstance(data, dict):
            raise ValueError("Manual animation style YAML must contain a mapping")
        return ManualAnimationStyleSchema().load(data)
