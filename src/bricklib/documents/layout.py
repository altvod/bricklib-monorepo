from __future__ import annotations

import abc
import dataclasses
import enum

from bricklib.documents.model import PhysicalBox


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


@dataclasses.dataclass(frozen=True)
class GridSectionLayout(SectionLayout):
    """
    Place section images into a fixed page grid.
    """

    columns: int
    rows: int
    image_scaling: ImageScaling = dataclasses.field(default_factory=ImageScaling)
    require_aspect_match: bool = False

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
class LayeredPageLayout(SectionLayout):
    """
    Place source images as independently positioned layers on one page.
    """

    layers: tuple[ImageLayerSpec, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "layers", tuple(self.layers))
