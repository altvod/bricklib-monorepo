from __future__ import annotations

import dataclasses

from bricklib.ids.registry import CameraPresetId, LightingPresetId, RenderPresetId
from bricklib.registry.registry_item import RegistryItem
from bricklib.rendering.camera import Camera
from bricklib.rendering.lighting import Light
from bricklib.rendering.scene import EdgeStyle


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
