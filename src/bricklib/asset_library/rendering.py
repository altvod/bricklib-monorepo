from __future__ import annotations

import abc
import dataclasses

from bricklib.asset_library.geometry.point import RawPoint
from bricklib.asset_library.geometry.vector import RawDirectionVector
from bricklib.asset_library.tags import normalize_tags
from bricklib.colors.model import RgbColor
from bricklib.formula.formula import Formula
from bricklib.ids.asset_library import CameraPresetId, LightingPresetId, ScenePresetId
from bricklib.models.identified import IdentifiedItem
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

    color: RgbColor
    intensity: float


@dataclasses.dataclass(frozen=True)
class DirectionalLightDefinition(LightDefinition):
    """
    Formula-based directional light configuration.
    """

    color: RgbColor
    intensity: float
    direction: RawDirectionVector


@dataclasses.dataclass(frozen=True)
class PointLightDefinition(LightDefinition):
    """
    Formula-based point light configuration.
    """

    color: RgbColor
    intensity: float
    position: RawPoint


@dataclasses.dataclass(frozen=True)
class CameraPreset(IdentifiedItem[CameraPresetId]):
    """
    User-defined reusable camera configuration.
    """

    camera: CameraDefinition
    tags: tuple[str, ...] = ()
    source_filename: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "tags", normalize_tags(self.tags))


@dataclasses.dataclass(frozen=True)
class LightingPreset(IdentifiedItem[LightingPresetId]):
    """
    User-defined reusable lighting configuration.
    """

    lights: tuple[LightDefinition, ...]
    tags: tuple[str, ...] = ()
    source_filename: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "lights", tuple(self.lights))
        object.__setattr__(self, "tags", normalize_tags(self.tags))


@dataclasses.dataclass(frozen=True)
class ScenePreset(IdentifiedItem[ScenePresetId]):
    """
    User-defined reusable scene configuration.
    """

    camera_preset_id: CameraPresetId
    lighting_preset_id: LightingPresetId
    edge_style: EdgeStyle | None = None
    tags: tuple[str, ...] = ()
    source_filename: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "tags", normalize_tags(self.tags))
