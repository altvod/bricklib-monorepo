from __future__ import annotations

import abc
import dataclasses
import decimal

from bricklib_core.colors.model import RgbaColor, RgbColor
from bricklib_core.geometry.primitives.quantity import Distance, DistanceUnit
from bricklib_core.geometry.primitives.transformation import Transformation
from bricklib_core.models.reference import ModelReference
from bricklib_rendering.camera import Camera
from bricklib_rendering.engines import Configuration
from bricklib_rendering.errors import UnknownRenderObjectError
from bricklib_rendering.framing import (
    CameraFraming,
    FrameObjects,
    FrameVisibleObjects,
    FrameWholeScene,
    FramingTarget,
)
from bricklib_rendering.lighting import Light, ReflectionEnvironment
from bricklib_rendering.materialization import RenderMaterialization
from bricklib_rendering.output import RenderOutput


def millimeters(value: str | int | decimal.Decimal) -> Distance:
    """
    Create a millimeter distance value for render environment settings.
    """
    return Distance(decimal.Decimal(value), DistanceUnit.MILLIMETERS)


class EdgeShading(abc.ABC):
    """
    Base class for feature-edge rendering styles.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize an edge shading style.
        """


@dataclasses.dataclass(frozen=True)
class FixedEdgeShading(EdgeShading):
    """
    Draw feature edges with one explicit color.
    """

    color: RgbaColor


@dataclasses.dataclass(frozen=True)
class RelativeEdgeShading(EdgeShading):
    """
    Draw feature edges by lightening or darkening their object's color.
    """

    lightness_delta: float = -0.25

    def __post_init__(self) -> None:
        if not -1.0 <= self.lightness_delta <= 1.0:
            raise ValueError("Edge lightness delta must be between -1 and 1")


@dataclasses.dataclass(frozen=True)
class NaturalChamferShading(EdgeShading):
    """
    Shade feature edges as virtual chamfers under the scene lighting.
    """


@dataclasses.dataclass(frozen=True)
class NoEdgeShading(EdgeShading):
    """
    Do not draw feature-edge lines.
    """


@dataclasses.dataclass(frozen=True)
class EdgeStyle:
    """
    Per-object feature-edge overlay settings.

    When ``width_mm`` is set, feature edges are rendered as narrow strips
    centered on the edge in model-space millimeters. ``surface_offset_mm`` is
    the only control that displaces those strips from the original geometry.
    """

    shading: EdgeShading
    crease_angle_degrees: float = 30.0
    include_boundary_edges: bool = True
    surface_offset_mm: float = 0.03
    width_mm: float | None = None

    def __post_init__(self) -> None:
        if not 0.0 <= self.crease_angle_degrees <= 180.0:
            raise ValueError("Edge crease angle must be between 0 and 180 degrees")
        if self.surface_offset_mm < 0.0:
            raise ValueError("Edge surface offset cannot be negative")
        if self.width_mm is not None and self.width_mm <= 0.0:
            raise ValueError("Edge width must be positive when configured")


class Emphasis(abc.ABC):
    """
    Base class for per-object visual emphasis.
    """

    @abc.abstractmethod
    def is_visible(self) -> bool:
        """
        Return whether an object with this emphasis should be rendered.
        """

    @abc.abstractmethod
    def apply_to_color(self, color: RgbColor) -> RgbColor:
        """
        Return the color adjusted by this emphasis.
        """

    @abc.abstractmethod
    def apply_to_opacity(self, opacity: float) -> float:
        """
        Return the opacity adjusted by this emphasis.
        """


@dataclasses.dataclass(frozen=True)
class Invisible(Emphasis):
    """
    Hide an object from rendering and visible-object framing.
    """

    def is_visible(self) -> bool:
        """
        Return whether an invisible object should be rendered.
        """
        return False

    def apply_to_color(self, color: RgbColor) -> RgbColor:
        """
        Leave color unchanged for invisible objects.
        """
        return color

    def apply_to_opacity(self, opacity: float) -> float:
        """
        Collapse opacity to zero for invisible objects.
        """
        return 0.0


@dataclasses.dataclass(frozen=True)
class Normal(Emphasis):
    """
    Render an object with its regular material color and opacity.
    """

    def is_visible(self) -> bool:
        """
        Return whether a normally emphasized object should be rendered.
        """
        return True

    def apply_to_color(self, color: RgbColor) -> RgbColor:
        """
        Leave color unchanged.
        """
        return color

    def apply_to_opacity(self, opacity: float) -> float:
        """
        Leave opacity unchanged.
        """
        return opacity


@dataclasses.dataclass(frozen=True)
class Transparent(Emphasis):
    """
    Render an object with a material opacity multiplier.
    """

    opacity: float

    def __post_init__(self) -> None:
        if not 0.0 <= self.opacity <= 1.0:
            raise ValueError("Transparent opacity must be between 0 and 1")

    def is_visible(self) -> bool:
        """
        Return whether the transparency leaves the object visible.
        """
        return self.opacity > 0.0

    def apply_to_color(self, color: RgbColor) -> RgbColor:
        """
        Leave color unchanged.
        """
        return color

    def apply_to_opacity(self, opacity: float) -> float:
        """
        Apply the configured opacity multiplier.
        """
        return opacity * self.opacity


@dataclasses.dataclass(frozen=True)
class Faded(Emphasis):
    """
    Blend an object's material color toward a target color.
    """

    target_color: RgbColor
    coefficient: float

    def __post_init__(self) -> None:
        if not 0.0 <= self.coefficient <= 1.0:
            raise ValueError("Faded coefficient must be between 0 and 1")

    def is_visible(self) -> bool:
        """
        Return whether a faded object should be rendered.
        """
        return True

    def apply_to_color(self, color: RgbColor) -> RgbColor:
        """
        Linearly blend color channels toward the target color.
        """
        return RgbColor(
            _blend(color.red, self.target_color.red, self.coefficient),
            _blend(color.green, self.target_color.green, self.coefficient),
            _blend(color.blue, self.target_color.blue, self.coefficient),
        )

    def apply_to_opacity(self, opacity: float) -> float:
        """
        Leave opacity unchanged.
        """
        return opacity


@dataclasses.dataclass(frozen=True)
class RenderStyle:
    """
    Per-object rendering style overrides.
    """

    emphasis: Emphasis = dataclasses.field(default_factory=Normal)
    edge_style: EdgeStyle | None = None


@dataclasses.dataclass(frozen=True)
class ShadowSettings:
    """
    Renderer-facing shadow settings.
    """

    enabled: bool = False


@dataclasses.dataclass(frozen=True)
class FloorSettings:
    """
    Procedural floor plane settings for grounding rendered objects.
    """

    enabled: bool = False
    color: RgbColor = dataclasses.field(
        default_factory=lambda: RgbColor(242 / 255, 242 / 255, 242 / 255)
    )
    offset_z: Distance = dataclasses.field(default_factory=lambda: millimeters("0"))
    padding: Distance = dataclasses.field(default_factory=lambda: millimeters("40"))
    position: str = "bounds"
    fixed_z: Distance = dataclasses.field(default_factory=lambda: millimeters("0"))

    def __post_init__(self) -> None:
        if self.position not in ("bounds", "geometry", "fixed"):
            raise ValueError("Invalid floor position")
        if self.offset_z.value < 0:
            raise ValueError("Floor offset_z cannot be negative")
        if self.padding.value < 0:
            raise ValueError("Floor padding cannot be negative")


@dataclasses.dataclass(frozen=True)
class RenderEnvironment:
    """
    Renderer-facing non-object scene environment settings.
    """

    shadows: ShadowSettings = dataclasses.field(default_factory=ShadowSettings)
    floor: FloorSettings = dataclasses.field(default_factory=FloorSettings)


@dataclasses.dataclass(frozen=True)
class RenderObject:
    """
    One renderable object in a scene.
    """

    id: str
    model: ModelReference
    materialization: RenderMaterialization
    transform: Transformation
    style: RenderStyle = dataclasses.field(default_factory=RenderStyle)


@dataclasses.dataclass(frozen=True)
class RenderScene:
    """
    Renderer-facing scene containing objects and background color.
    """

    objects: tuple[RenderObject, ...]
    background: RgbaColor

    def get_framing_objects(self, target: FramingTarget) -> tuple[RenderObject, ...]:
        """
        Return the objects that should be used for camera framing.
        """
        if isinstance(target, FrameWholeScene):
            return self.objects

        if isinstance(target, FrameVisibleObjects):
            return tuple(
                render_object
                for render_object in self.objects
                if render_object.style.emphasis.is_visible()
            )

        if isinstance(target, FrameObjects):
            objects_by_id = {
                render_object.id: render_object for render_object in self.objects
            }
            missing_ids = [
                object_id
                for object_id in target.object_ids
                if object_id not in objects_by_id
            ]
            if missing_ids:
                raise UnknownRenderObjectError(
                    f"Unknown render object IDs: {', '.join(missing_ids)}"
                )

            return tuple(objects_by_id[object_id] for object_id in target.object_ids)

        raise UnknownRenderObjectError(
            f"Unsupported framing target {type(target).__name__}"
        )


@dataclasses.dataclass(frozen=True)
class ScenePreset:
    """
    Reusable visual settings shared across render requests.
    """

    name: str
    camera: Camera
    lights: tuple[Light, ...]
    edge_style: EdgeStyle | None = None
    reflection_environment: ReflectionEnvironment | None = None
    preview_renderer: Configuration | None = None
    export_renderer: Configuration | None = None


@dataclasses.dataclass(frozen=True)
class RenderRequest:
    """
    Complete renderer input: scene, visual settings, and request-local output.
    """

    scene: RenderScene
    scene_preset: ScenePreset
    output: RenderOutput
    framing: CameraFraming | None = None
    environment: RenderEnvironment = dataclasses.field(
        default_factory=RenderEnvironment
    )
    framing_objects: tuple[RenderObject, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "framing_objects", tuple(self.framing_objects))


def _blend(start: float, end: float, coefficient: float) -> float:
    return start + (end - start) * coefficient
