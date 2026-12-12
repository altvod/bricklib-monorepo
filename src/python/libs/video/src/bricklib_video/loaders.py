from __future__ import annotations

from pathlib import Path

import yaml

from bricklib_video.export_profiles import VideoExportProfile
from bricklib_video.model import Video
from bricklib_video.serialization.schemas.video import (
    VideoExportProfileSchema,
    VideoSchema,
)


class VideoConfigLoader:
    """
    Loads project video YAML files.
    """

    def load(self, path: Path | str) -> Video:
        """
        Load one project video composition file.
        """
        data = yaml.safe_load(Path(path).read_text())
        if not isinstance(data, dict):
            raise ValueError("Video YAML must contain a mapping")
        return VideoSchema().load(data)


class VideoExportProfileLoader:
    """
    Loads reusable video export-profile YAML files.
    """

    def load(self, path: Path | str) -> VideoExportProfile:
        """
        Load one reusable video export profile.
        """
        data = yaml.safe_load(Path(path).read_text())
        if not isinstance(data, dict):
            raise ValueError("Video export-profile YAML must contain a mapping")
        return VideoExportProfileSchema().load(data)
