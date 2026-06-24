from __future__ import annotations

from pathlib import Path

import yaml

from bricklib.serialization.schemas.video import VideoExportProfileSchema, VideoSchema
from bricklib.videos.export_profiles import VideoExportProfile
from bricklib.videos.model import Video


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
