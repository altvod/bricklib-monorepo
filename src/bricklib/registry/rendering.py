from __future__ import annotations

import dataclasses

from bricklib.registry.registry_item import RegistryItem, RegistryItemId
from bricklib.rendering.camera import Camera
from bricklib.rendering.lighting import Light


@dataclasses.dataclass(frozen=True)
class CameraPresetId(RegistryItemId):
    """
    Identifies a reusable user-defined camera preset.
    """


@dataclasses.dataclass(frozen=True)
class LightingPresetId(RegistryItemId):
    """
    Identifies a reusable user-defined lighting preset.
    """


@dataclasses.dataclass(frozen=True)
class CameraPreset(RegistryItem[CameraPresetId]):
    """
    User-defined reusable camera configuration.
    """

    camera: Camera


@dataclasses.dataclass(frozen=True)
class LightingPreset(RegistryItem[LightingPresetId]):
    """
    User-defined reusable lighting configuration.
    """

    lights: list[Light]
