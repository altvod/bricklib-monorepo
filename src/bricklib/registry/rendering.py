from __future__ import annotations

import abc
import dataclasses

from bricklib.formula.formula import Formula
from bricklib.ids.registry import CameraPresetId, LightingPresetId, RenderPresetId
from bricklib.registry.geometry.point import RawPoint
from bricklib.registry.geometry.vector import RawDirectionVector
from bricklib.registry.registry_item import RegistryItem
from bricklib.rendering.material import Color
from bricklib.rendering.scene import EdgeStyle


@dataclasses.dataclass(frozen=True)
class CameraDefinition(abc.ABC):
    """
    Base class for formula-based user-defined camera configurations.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a camera definition.
        """


@dataclasses.dataclass(frozen=True)
class PositionalCameraDefinition(CameraDefinition):
    """
    Formula-based positional camera configuration.
    """

    position: RawPoint
    target: RawPoint
    up: RawDirectionVector
    field_of_view: Formula | None = None


@dataclasses.dataclass(frozen=True)
class DirectionalCameraDefinition(CameraDefinition):
    """
    Formula-based directional camera configuration.
    """

    direction: RawDirectionVector
    up: RawDirectionVector


@dataclasses.dataclass(frozen=True)
class LightDefinition(abc.ABC):
    """
    Base class for formula-based user-defined light configurations.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a light definition.
        """


@dataclasses.dataclass(frozen=True)
class AmbientLightDefinition(LightDefinition):
    """
    User-defined ambient light configuration.
    """

    color: Color
    intensity: float


@dataclasses.dataclass(frozen=True)
class DirectionalLightDefinition(LightDefinition):
    """
    Formula-based directional light configuration.
    """

    color: Color
    intensity: float
    direction: RawDirectionVector


@dataclasses.dataclass(frozen=True)
class PointLightDefinition(LightDefinition):
    """
    Formula-based point light configuration.
    """

    color: Color
    intensity: float
    position: RawPoint


@dataclasses.dataclass(frozen=True)
class CameraPreset(RegistryItem[CameraPresetId]):
    """
    User-defined reusable camera configuration.
    """

    camera: CameraDefinition


@dataclasses.dataclass(frozen=True)
class LightingPreset(RegistryItem[LightingPresetId]):
    """
    User-defined reusable lighting configuration.
    """

    lights: tuple[LightDefinition, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "lights", tuple(self.lights))


@dataclasses.dataclass(frozen=True)
class RenderPreset(RegistryItem[RenderPresetId]):
    """
    User-defined reusable render configuration.
    """

    camera_preset_id: CameraPresetId
    lighting_preset_id: LightingPresetId
    edge_style: EdgeStyle | None = None
