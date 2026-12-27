from __future__ import annotations

import abc
import dataclasses

from bricklib_assets.asset_library.geometry.point import RawPoint
from bricklib_assets.asset_library.geometry.vector import RawDirectionVector
from bricklib_assets.asset_library.tags import normalize_tags
from bricklib_core.colors.model import RgbColor
from bricklib_core.formula.formula import Formula
from bricklib_core.geometry.primitives.quantity import Distance
from bricklib_core.ids.asset_library import (
    CameraPresetId,
    LightingPresetId,
    RendererPresetId,
    ScenePresetId,
)
from bricklib_core.models.identified import IdentifiedItem
from bricklib_rendering.lighting import ReflectionEnvironment
from bricklib_rendering.scene import EdgeStyle, millimeters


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
    hemisphere_strength: float = 0.65
    occlusion_strength: float = 0.85
    reflection_strength: float = 0.65


@dataclasses.dataclass(frozen=True)
class DirectionalLightDefinition(LightDefinition):
    """
    Formula-based directional light configuration.
    """

    color: RgbColor
    intensity: float
    direction: RawDirectionVector
    casts_shadows: bool = True
    angular_size_degrees: float = 6.0


@dataclasses.dataclass(frozen=True)
class PointLightDefinition(LightDefinition):
    """
    Formula-based point light configuration.
    """

    color: RgbColor
    intensity: float
    position: RawPoint
    casts_shadows: bool = True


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
class RendererPreset(IdentifiedItem[RendererPresetId]):
    engine: str
    settings: dict = dataclasses.field(default_factory=dict)
    source_filename: str | None = None
    tags: tuple[str, ...] = ()

    def __post_init__(self):
        object.__setattr__(self, "tags", normalize_tags(self.tags))


@dataclasses.dataclass(frozen=True)
class LightingPreset(IdentifiedItem[LightingPresetId]):
    """
    User-defined reusable lighting configuration.
    """

    lights: tuple[LightDefinition, ...]
    tags: tuple[str, ...] = ()
    source_filename: str | None = None
    reflection_environment: ReflectionEnvironment | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "lights", tuple(self.lights))
        object.__setattr__(self, "tags", normalize_tags(self.tags))


@dataclasses.dataclass(frozen=True)
class SceneShadowDefinition:
    """
    User-defined reusable shadow settings in a scene preset.
    """

    enabled: bool = False


@dataclasses.dataclass(frozen=True)
class SceneFloorDefinition:
    """
    User-defined reusable floor settings in a scene preset.
    """

    enabled: bool = False
    offset_z: Distance = dataclasses.field(default_factory=lambda: millimeters("0"))
    padding: Distance = dataclasses.field(default_factory=lambda: millimeters("40"))

    def __post_init__(self) -> None:
        if self.offset_z.value < 0:
            raise ValueError("Scene floor offset_z cannot be negative")
        if self.padding.value < 0:
            raise ValueError("Scene floor padding cannot be negative")


@dataclasses.dataclass(frozen=True)
class SceneEnvironmentDefinition:
    """
    User-defined reusable non-object scene environment settings.
    """

    shadows: SceneShadowDefinition = dataclasses.field(
        default_factory=SceneShadowDefinition
    )
    floor: SceneFloorDefinition = dataclasses.field(
        default_factory=SceneFloorDefinition
    )


@dataclasses.dataclass(frozen=True)
class ScenePreset(IdentifiedItem[ScenePresetId]):
    """
    User-defined reusable scene configuration.
    """

    camera_preset_id: CameraPresetId
    lighting_preset_id: LightingPresetId
    edge_style: EdgeStyle | None = None
    environment: SceneEnvironmentDefinition = dataclasses.field(
        default_factory=SceneEnvironmentDefinition
    )
    tags: tuple[str, ...] = ()
    source_filename: str | None = None

    preview_renderer_preset_id: RendererPresetId | None = None
    export_renderer_preset_id: RendererPresetId | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "tags", normalize_tags(self.tags))
