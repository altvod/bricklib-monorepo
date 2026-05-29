from __future__ import annotations

import abc
import dataclasses
import enum
from collections.abc import Mapping
from types import MappingProxyType

from bricklib.geometry.primitives.transformation import Transformation
from bricklib.ids.assembly import BrickInstanceId
from bricklib.ids.registry import MaterializedBrickId
from bricklib.manual.buffer import BufferedBrickItem
from bricklib.models.reference import ModelReference
from bricklib.rendering.scene import RenderStyle


class StepOutput(abc.ABC):
    """
    Base class for declarative manual step outputs.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a manual step output.
        """


@dataclasses.dataclass(frozen=True)
class NoStepOutput(StepOutput):
    """
    Hidden manual step that intentionally produces no rendered output.
    """


@dataclasses.dataclass(frozen=True)
class AssemblyObjectSnapshot:
    """
    Snapshot of one placed assembly object for later step-output rendering.
    """

    brick_instance_id: BrickInstanceId
    materialized_brick_id: MaterializedBrickId
    model: ModelReference
    transform: Transformation


@dataclasses.dataclass(frozen=True)
class AssemblyPartStepOutput(StepOutput):
    """
    Declarative output for rendering a current assembly part snapshot.
    """

    assembly_part_name: str
    objects: tuple[AssemblyObjectSnapshot, ...]
    styles: Mapping[BrickInstanceId, RenderStyle] = dataclasses.field(
        default_factory=dict
    )

    def __post_init__(self) -> None:
        if not self.assembly_part_name:
            raise ValueError("Assembly part output name cannot be empty")

        object.__setattr__(self, "objects", tuple(self.objects))
        object.__setattr__(self, "styles", MappingProxyType(dict(self.styles)))


@dataclasses.dataclass(frozen=True)
class AssemblyPartMultiplicationStepOutput(StepOutput):
    """
    Declarative output for rendering one assembly part with a total-copy count.
    """

    assembly_part_name: str
    objects: tuple[AssemblyObjectSnapshot, ...]
    total_count: int
    styles: Mapping[BrickInstanceId, RenderStyle] = dataclasses.field(
        default_factory=dict
    )

    def __post_init__(self) -> None:
        if not self.assembly_part_name:
            raise ValueError("Assembly part multiplication output name cannot be empty")
        if self.total_count <= 1:
            raise ValueError(
                "Assembly part multiplication count must be greater than 1"
            )

        object.__setattr__(self, "objects", tuple(self.objects))
        object.__setattr__(self, "styles", MappingProxyType(dict(self.styles)))


class BufferLayout(abc.ABC):
    """
    Base class for 2D layout strategies used to compose buffer renderings.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a buffer layout strategy.
        """


@dataclasses.dataclass(frozen=True)
class HorizontalBufferLayout(BufferLayout):
    """
    Place rendered buffer items in one horizontal row.
    """

    spacing_px: int = 24

    def __post_init__(self) -> None:
        _validate_non_negative_spacing(self.spacing_px)


@dataclasses.dataclass(frozen=True)
class VerticalBufferLayout(BufferLayout):
    """
    Place rendered buffer items in one vertical column.
    """

    spacing_px: int = 24

    def __post_init__(self) -> None:
        _validate_non_negative_spacing(self.spacing_px)


@dataclasses.dataclass(frozen=True)
class GridBufferLayout(BufferLayout):
    """
    Place rendered buffer items in a fixed-column grid.
    """

    columns: int
    spacing_px: int = 24

    def __post_init__(self) -> None:
        if self.columns <= 0:
            raise ValueError("Grid buffer layout column count must be positive")
        _validate_non_negative_spacing(self.spacing_px)


class BufferView(abc.ABC):
    """
    Base class for declarative buffer rendering views.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a buffer rendering view.
        """


class CountLabelMode(enum.Enum):
    """
    Controls when counted buffer views show quantity labels.
    """

    NONE = "none"
    ALL = "all"
    ONLY_MULTIPLE = "only_multiple"


@dataclasses.dataclass(frozen=True)
class LooseBrickBufferView(BufferView):
    """
    Render every buffered brick as a separate composed item.
    """

    layout: BufferLayout


@dataclasses.dataclass(frozen=True)
class CountedBrickTypeBufferView(BufferView):
    """
    Render each buffered brick type once with an optional quantity label.
    """

    layout: BufferLayout
    count_label_mode: CountLabelMode = CountLabelMode.ALL


@dataclasses.dataclass(frozen=True)
class BufferStepOutput(StepOutput):
    """
    Declarative output for rendering the current brick buffer contents.
    """

    items: tuple[BufferedBrickItem, ...]
    view: BufferView

    def __post_init__(self) -> None:
        object.__setattr__(self, "items", tuple(self.items))


@dataclasses.dataclass(frozen=True)
class ManualPlanProcessorStepResult:
    """
    Result of finalizing one manual plan processor step.
    """

    step_name: str
    output: StepOutput

    def __post_init__(self) -> None:
        if not self.step_name:
            raise ValueError("Manual plan processor step name cannot be empty")


def _validate_non_negative_spacing(spacing_px: int) -> None:
    if spacing_px < 0:
        raise ValueError("Buffer layout spacing cannot be negative")
