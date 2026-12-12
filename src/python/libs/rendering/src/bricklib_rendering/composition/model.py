from __future__ import annotations

import abc
import dataclasses
import enum

from bricklib_core.colors.model import RgbaColor
from bricklib_rendering.output import (
    ImageSize,
    OutputResolution,
    PhysicalSize,
    PixelPadding,
)


@dataclasses.dataclass(frozen=True)
class RasterImage:
    """
    Raster image bytes with rendering metadata.
    """

    image: bytes
    mime_type: str
    pixel_size: ImageSize
    physical_size: PhysicalSize | None = None
    resolution: OutputResolution | None = None

    def __post_init__(self) -> None:
        if not self.image:
            raise ValueError("Raster image bytes cannot be empty")
        if not self.mime_type:
            raise ValueError("Raster image MIME type cannot be empty")


@dataclasses.dataclass(frozen=True)
class CanvasSpec:
    """
    Pixel canvas and output metadata for image composition.
    """

    size: ImageSize
    background: RgbaColor
    physical_size: PhysicalSize | None = None
    resolution: OutputResolution | None = None


class ImageAnchor(abc.ABC):
    """
    Base class for image layer anchors.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize an image anchor.
        """


@dataclasses.dataclass(frozen=True)
class TopLeftImageAnchor(ImageAnchor):
    """
    Anchor an image layer to a container's top-left corner.
    """


@dataclasses.dataclass(frozen=True)
class TopCenterImageAnchor(ImageAnchor):
    """
    Anchor an image layer to a container's top edge center.
    """


@dataclasses.dataclass(frozen=True)
class TopRightImageAnchor(ImageAnchor):
    """
    Anchor an image layer to a container's top-right corner.
    """


@dataclasses.dataclass(frozen=True)
class CenterLeftImageAnchor(ImageAnchor):
    """
    Anchor an image layer to a container's left edge center.
    """


@dataclasses.dataclass(frozen=True)
class CenterRightImageAnchor(ImageAnchor):
    """
    Anchor an image layer to a container's right edge center.
    """


@dataclasses.dataclass(frozen=True)
class BottomLeftImageAnchor(ImageAnchor):
    """
    Anchor an image layer to a container's bottom-left corner.
    """


@dataclasses.dataclass(frozen=True)
class CenterImageAnchor(ImageAnchor):
    """
    Anchor an image layer to a container's center.
    """


@dataclasses.dataclass(frozen=True)
class BottomCenterImageAnchor(ImageAnchor):
    """
    Anchor an image layer to a container's bottom edge center.
    """


@dataclasses.dataclass(frozen=True)
class BottomRightImageAnchor(ImageAnchor):
    """
    Anchor an image layer to a container's bottom-right corner.
    """


class TextAnchor(abc.ABC):
    """
    Base class for text anchors.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a text anchor.
        """


@dataclasses.dataclass(frozen=True)
class TopLeftTextAnchor(TextAnchor):
    """
    Anchor text to a container's top-left corner.
    """


@dataclasses.dataclass(frozen=True)
class TopCenterTextAnchor(TextAnchor):
    """
    Anchor text to a container's top edge center.
    """


@dataclasses.dataclass(frozen=True)
class TopRightTextAnchor(TextAnchor):
    """
    Anchor text to a container's top-right corner.
    """


@dataclasses.dataclass(frozen=True)
class CenterLeftTextAnchor(TextAnchor):
    """
    Anchor text to a container's left edge center.
    """


@dataclasses.dataclass(frozen=True)
class CenterTextAnchor(TextAnchor):
    """
    Anchor text to a container's center.
    """


@dataclasses.dataclass(frozen=True)
class CenterRightTextAnchor(TextAnchor):
    """
    Anchor text to a container's right edge center.
    """


@dataclasses.dataclass(frozen=True)
class BottomLeftTextAnchor(TextAnchor):
    """
    Anchor text to a container's bottom-left corner.
    """


@dataclasses.dataclass(frozen=True)
class BottomCenterTextAnchor(TextAnchor):
    """
    Anchor text to a container's bottom edge center.
    """


@dataclasses.dataclass(frozen=True)
class BottomRightTextAnchor(TextAnchor):
    """
    Anchor text to a container's bottom-right corner.
    """


@dataclasses.dataclass(frozen=True)
class ImagePlacement:
    """
    Places an image layer using an anchor and pixel offsets.
    """

    anchor: ImageAnchor = dataclasses.field(default_factory=TopLeftImageAnchor)
    offset_x_px: int = 0
    offset_y_px: int = 0


class BorderLineStyle(enum.Enum):
    """
    Stroke pattern used for image-layer borders.
    """

    SOLID = "solid"
    DASHED = "dashed"
    DOTTED = "dotted"
    LONG_DASHED = "long-dashed"
    DASH_DOT = "dash-dot"
    DASH_DOT_DOT = "dash-dot-dot"


class CornerShape(enum.Enum):
    """
    Shape applied to image-layer corners.
    """

    SQUARE = "square"
    ROUNDED = "rounded"
    CUT = "cut"


@dataclasses.dataclass(frozen=True)
class ImageLayerBorder:
    """
    Border drawn around an image layer.
    """

    thickness_px: int = 1
    color: RgbaColor = dataclasses.field(
        default_factory=lambda: RgbaColor(0.0, 0.0, 0.0, 1.0)
    )
    style: BorderLineStyle = BorderLineStyle.SOLID

    def __post_init__(self) -> None:
        if self.thickness_px < 0:
            raise ValueError("Image layer border thickness cannot be negative")


@dataclasses.dataclass(frozen=True)
class ImageLayerCorners:
    """
    Corner mask applied to an image layer.
    """

    shape: CornerShape = CornerShape.SQUARE
    size_px: int = 0

    def __post_init__(self) -> None:
        if self.size_px < 0:
            raise ValueError("Image layer corner size cannot be negative")


@dataclasses.dataclass(frozen=True)
class ImageLayerFrame:
    """
    Optional frame styling for an image layer.
    """

    border: ImageLayerBorder | None = None
    corners: ImageLayerCorners = dataclasses.field(default_factory=ImageLayerCorners)


@dataclasses.dataclass(frozen=True)
class TextPlacement:
    """
    Places text using an anchor and pixel offsets.
    """

    anchor: TextAnchor = dataclasses.field(default_factory=TopLeftTextAnchor)
    offset_x_px: int = 0
    offset_y_px: int = 0


@dataclasses.dataclass(frozen=True)
class ImageLayer:
    """
    One raster image layer to draw onto a composition canvas.
    """

    image: RasterImage
    placement: ImagePlacement = dataclasses.field(default_factory=ImagePlacement)
    opacity: float = 1.0
    target_size: ImageSize | None = None
    frame: ImageLayerFrame | None = None

    def __post_init__(self) -> None:
        if not 0.0 <= self.opacity <= 1.0:
            raise ValueError("Image layer opacity must be between 0 and 1")


class ImageAnnotation(abc.ABC):
    """
    Base class for 2D annotations drawn over composed images.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize an image annotation.
        """


class FontWeight(enum.Enum):
    """
    Text font weight requested from a selected font source.
    """

    NORMAL = "normal"
    BOLD = "bold"


class FontSlant(enum.Enum):
    """
    Text font slant requested from a selected font source.
    """

    ROMAN = "roman"
    ITALIC = "italic"
    OBLIQUE = "oblique"


class FontSelector(abc.ABC):
    """
    Base class for selecting fonts used by image composition text.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a font selector.
        """


@dataclasses.dataclass(frozen=True)
class DefaultFont(FontSelector):
    """
    Select the image composer's built-in default font.
    """


@dataclasses.dataclass(frozen=True)
class FontFile(FontSelector):
    """
    Select a font from an explicit font file path.
    """

    path: str

    def __post_init__(self) -> None:
        if not self.path:
            raise ValueError("Font file path cannot be empty")


@dataclasses.dataclass(frozen=True)
class SystemFont(FontSelector):
    """
    Select an installed system font by family name and requested style.
    """

    family: str
    fallbacks: tuple[str, ...] = ()
    weight: FontWeight = FontWeight.NORMAL
    slant: FontSlant = FontSlant.ROMAN

    def __post_init__(self) -> None:
        if not self.family:
            raise ValueError("System font family cannot be empty")

        fallbacks = tuple(self.fallbacks)
        if any(not fallback for fallback in fallbacks):
            raise ValueError("System font fallback family cannot be empty")

        object.__setattr__(self, "fallbacks", fallbacks)


@dataclasses.dataclass(frozen=True)
class TextStyle:
    """
    Text drawing style for image annotations.
    """

    color: RgbaColor
    font_size_px: int = 24
    font: FontSelector = dataclasses.field(default_factory=DefaultFont)

    def __post_init__(self) -> None:
        if self.font_size_px <= 0:
            raise ValueError("Text font size must be positive")


@dataclasses.dataclass(frozen=True)
class TextAnnotation(ImageAnnotation):
    """
    Text annotation drawn over a composed image.
    """

    text: str
    placement: TextPlacement
    style: TextStyle

    def __post_init__(self) -> None:
        if not self.text:
            raise ValueError("Text annotation cannot be empty")


@dataclasses.dataclass(frozen=True)
class ImageCompositionRequest:
    """
    Request to compose image layers and annotations on a canvas.
    """

    canvas: CanvasSpec
    layers: tuple[ImageLayer, ...] = ()
    annotations: tuple[ImageAnnotation, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "layers", tuple(self.layers))
        object.__setattr__(self, "annotations", tuple(self.annotations))


@dataclasses.dataclass(frozen=True)
class ImageCompositionResult:
    """
    Image composition result with output metadata.
    """

    image: bytes
    mime_type: str
    pixel_size: ImageSize
    physical_size: PhysicalSize | None = None
    resolution: OutputResolution | None = None


class CollageLayout(abc.ABC):
    """
    Base class for collage layout strategies.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a collage layout.
        """


class CollageContentFitMode(enum.Enum):
    """
    Controls how collage content is fitted inside a fixed canvas.
    """

    NONE = "none"
    SHRINK_TO_FIT = "shrink-to-fit"
    FIT_TO_CANVAS = "fit-to-canvas"


class CollageHorizontalAlignment(enum.Enum):
    """
    Horizontal placement for collage content inside a fixed canvas.
    """

    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"
    STRETCH = "stretch"


class CollageVerticalAlignment(enum.Enum):
    """
    Vertical placement for collage content inside a fixed canvas.
    """

    TOP = "top"
    CENTER = "center"
    BOTTOM = "bottom"
    STRETCH = "stretch"


@dataclasses.dataclass(frozen=True)
class HorizontalCollageLayout(CollageLayout):
    """
    Place collage tiles in one horizontal row.
    """

    spacing_px: int = 24

    def __post_init__(self) -> None:
        _validate_non_negative_spacing(self.spacing_px)


@dataclasses.dataclass(frozen=True)
class VerticalCollageLayout(CollageLayout):
    """
    Place collage tiles in one vertical column.
    """

    spacing_px: int = 24

    def __post_init__(self) -> None:
        _validate_non_negative_spacing(self.spacing_px)


@dataclasses.dataclass(frozen=True)
class GridCollageLayout(CollageLayout):
    """
    Place collage tiles in a fixed-column grid.
    """

    columns: int
    spacing_px: int = 24

    def __post_init__(self) -> None:
        if self.columns <= 0:
            raise ValueError("Grid collage column count must be positive")
        _validate_non_negative_spacing(self.spacing_px)


@dataclasses.dataclass(frozen=True)
class ImageTile:
    """
    One image tile for collage composition.
    """

    image: RasterImage
    frame: ImageLayerFrame | None = None
    label: str | None = None
    label_placement: TextPlacement = dataclasses.field(
        default_factory=lambda: TextPlacement(
            anchor=BottomRightTextAnchor(),
            offset_x_px=-12,
            offset_y_px=-10,
        )
    )

    def __post_init__(self) -> None:
        if self.label == "":
            raise ValueError("Image tile label cannot be empty")


@dataclasses.dataclass(frozen=True)
class ImageCollageRequest:
    """
    Request to compose image tiles into a collage.
    """

    tiles: tuple[ImageTile, ...]
    layout: CollageLayout
    background: RgbaColor
    padding: PixelPadding = dataclasses.field(default_factory=PixelPadding.zero)
    canvas: CanvasSpec | None = None
    content_anchor: ImageAnchor = dataclasses.field(default_factory=CenterImageAnchor)
    content_horizontal_alignment: CollageHorizontalAlignment | None = None
    content_vertical_alignment: CollageVerticalAlignment | None = None
    content_fit: CollageContentFitMode = CollageContentFitMode.SHRINK_TO_FIT
    tile_label_style: TextStyle = dataclasses.field(
        default_factory=lambda: TextStyle(
            RgbaColor(0.0, 0.0, 0.0, 1.0), font_size_px=24
        )
    )
    physical_size: PhysicalSize | None = None
    resolution: OutputResolution | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "tiles", tuple(self.tiles))
        if not self.tiles:
            raise ValueError("Image collage request needs at least one tile")


def _validate_non_negative_spacing(spacing_px: int) -> None:
    if spacing_px < 0:
        raise ValueError("Collage spacing cannot be negative")
