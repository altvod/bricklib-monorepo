from __future__ import annotations

import abc
import dataclasses
import enum

from bricklib.documents.model import (
    DocumentTextPlacement,
    DocumentTextStyle,
    ImageBorderStyle,
    PhysicalBox,
    PhysicalPadding,
)
from bricklib.geometry.primitives.quantity import Distance


class SectionLayout(abc.ABC):
    """
    Base class for document section layout definitions.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a section layout definition.
        """


class ImageScalingMode(enum.Enum):
    """
    Preserved-aspect raster image scaling modes.
    """

    FIT = "fit"
    ACTUAL_SIZE = "actual-size"


@dataclasses.dataclass(frozen=True)
class ImageScaling:
    """
    Scaling settings for placed section images.
    """

    mode: ImageScalingMode = ImageScalingMode.FIT


class GridFillMode(enum.Enum):
    """
    Controls whether grid tiles fill the content box or stay grouped together.
    """

    STICKY = "sticky"
    SPACED = "spaced"


class GridHorizontalAlignment(enum.Enum):
    """
    Horizontal alignment for sticky grid tile groups.
    """

    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"


class GridVerticalAlignment(enum.Enum):
    """
    Vertical alignment for sticky grid tile groups.
    """

    TOP = "top"
    CENTER = "center"
    BOTTOM = "bottom"


@dataclasses.dataclass(frozen=True)
class GridAlignment:
    """
    Alignment for sticky grid tile groups inside the page content box.
    """

    horizontal: GridHorizontalAlignment = GridHorizontalAlignment.CENTER
    vertical: GridVerticalAlignment = GridVerticalAlignment.CENTER


@dataclasses.dataclass(frozen=True)
class GridTileSize:
    """
    Physical size of one grid image tile.
    """

    width: Distance
    height: Distance

    def __post_init__(self) -> None:
        if self.width.value <= 0 or self.height.value <= 0:
            raise ValueError("Grid tile dimensions must be positive")


@dataclasses.dataclass(frozen=True)
class GridSectionLayout(SectionLayout):
    """
    Place section images into a fixed page grid.
    """

    columns: int
    rows: int
    image_scaling: ImageScaling = dataclasses.field(default_factory=ImageScaling)
    require_aspect_match: bool = False
    fill_mode: GridFillMode = GridFillMode.STICKY
    alignment: GridAlignment = dataclasses.field(default_factory=GridAlignment)
    tile_size: GridTileSize | None = None
    column_gap: Distance | None = None
    row_gap: Distance | None = None
    tile_border: ImageBorderStyle | None = None
    cell_padding: PhysicalPadding = dataclasses.field(
        default_factory=PhysicalPadding.zero
    )

    def __post_init__(self) -> None:
        if self.columns <= 0 or self.rows <= 0:
            raise ValueError("Document grid rows and columns must be positive")

    @property
    def images_per_page(self) -> int:
        """
        Return the number of image tiles per page.
        """
        return self.columns * self.rows


@dataclasses.dataclass(frozen=True)
class ImageLayerSpec:
    """
    One image layer in a fixed layered page layout.
    """

    image_index: int
    box: PhysicalBox
    image_scaling: ImageScaling = dataclasses.field(default_factory=ImageScaling)
    require_aspect_match: bool = False
    opacity: float = 1.0

    def __post_init__(self) -> None:
        if self.image_index < 0:
            raise ValueError("Image layer index cannot be negative")
        if not 0.0 <= self.opacity <= 1.0:
            raise ValueError("Image layer opacity must be between 0 and 1")


@dataclasses.dataclass(frozen=True)
class TextLayerSpec:
    """
    One text layer in a fixed layered page layout.
    """

    text: str
    placement: DocumentTextPlacement
    style: DocumentTextStyle

    def __post_init__(self) -> None:
        if not self.text:
            raise ValueError("Text layer text cannot be empty")


@dataclasses.dataclass(frozen=True)
class LayeredPageLayout(SectionLayout):
    """
    Place source images as independently positioned layers on one page.
    """

    layers: tuple[ImageLayerSpec, ...]
    text_layers: tuple[TextLayerSpec, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "layers", tuple(self.layers))
        object.__setattr__(self, "text_layers", tuple(self.text_layers))
