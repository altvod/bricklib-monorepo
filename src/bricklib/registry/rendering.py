from __future__ import annotations

import dataclasses

from bricklib.registry.registry_item import RegistryItem, RegistryItemId
from bricklib.rendering.camera import Camera
from bricklib.rendering.lighting import Light
from bricklib.rendering.scene import EdgeStyle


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
class RenderPresetId(RegistryItemId):
    """
    Identifies a reusable user-defined render preset.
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


@dataclasses.dataclass(frozen=True)
class RenderPreset(RegistryItem[RenderPresetId]):
    """
    User-defined reusable render configuration.
    """

    camera_preset_id: CameraPresetId
    lighting_preset_id: LightingPresetId
    edge_style: EdgeStyle | None = None
