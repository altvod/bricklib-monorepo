from __future__ import annotations

import dataclasses
import decimal
import enum

from bricklib.asset_library.tags import normalize_tags
from bricklib.colors.model import RgbaColor
from bricklib.geometry.primitives.quantity import Distance, DistanceUnit
from bricklib.ids.asset_library import ScenePresetId
from bricklib.ids.project import PageFormatId
from bricklib.rendering.composition.model import (
    DefaultFont,
    FontSelector,
    RasterImage,
    TextStyle,
)
from bricklib.rendering.framing import CameraFraming
from bricklib.rendering.output import OutputResolution, PhysicalSize, RenderOutput


def millimeters(value: str | int | decimal.Decimal) -> Distance:
    """
    Create a millimeter distance value for document layout.
    """
    return Distance(decimal.Decimal(value), DistanceUnit.MILLIMETERS)


@dataclasses.dataclass(frozen=True)
class PhysicalPadding:
    """
    Physical inset values used for page margins, bleed, and safe areas.
    """

    top: Distance
    right: Distance
    bottom: Distance
    left: Distance

    @classmethod
    def zero(cls) -> PhysicalPadding:
        """
        Create a zero physical padding.
        """
        zero = millimeters("0")
        return cls(zero, zero, zero, zero)


@dataclasses.dataclass(frozen=True)
class PhysicalAxisSpacing:
    """
    Symmetric physical spacing around an item on horizontal and vertical axes.
    """

    horizontal: Distance
    vertical: Distance

    def __post_init__(self) -> None:
        if self.horizontal.value < 0 or self.vertical.value < 0:
            raise ValueError("Physical axis spacing cannot be negative")

    @classmethod
    def zero(cls) -> PhysicalAxisSpacing:
        """
        Create zero physical axis spacing.
        """
        zero = millimeters("0")
        return cls(zero, zero)


@dataclasses.dataclass(frozen=True)
class PhysicalBox:
    """
    Physical rectangle on a document page.
    """

    x: Distance
    y: Distance
    width: Distance
    height: Distance

    def __post_init__(self) -> None:
        if self.width.value <= 0 or self.height.value <= 0:
            raise ValueError("Physical box dimensions must be positive")


@dataclasses.dataclass(frozen=True)
class PageMarginPolicy:
    """
    Page margin settings that may vary between odd and even pages.
    """

    default: PhysicalPadding = dataclasses.field(default_factory=PhysicalPadding.zero)
    odd: PhysicalPadding | None = None
    even: PhysicalPadding | None = None

    def for_page(self, page_index: int) -> PhysicalPadding:
        """
        Return the effective margins for a one-based page index.
        """
        if page_index <= 0:
            raise ValueError("Page index must be positive")
        if page_index % 2 == 1 and self.odd is not None:
            return self.odd
        if page_index % 2 == 0 and self.even is not None:
            return self.even
        return self.default


@dataclasses.dataclass(frozen=True)
class PageSetup:
    """
    Resolved document-wide physical page setup.
    """

    trim_size: PhysicalSize
    resolution: OutputResolution
    margins: PageMarginPolicy | PhysicalPadding = dataclasses.field(
        default_factory=PageMarginPolicy
    )
    bleed: PhysicalPadding = dataclasses.field(default_factory=PhysicalPadding.zero)
    safe_area: PhysicalPadding = dataclasses.field(default_factory=PhysicalPadding.zero)

    def __post_init__(self) -> None:
        if isinstance(self.margins, PhysicalPadding):
            object.__setattr__(
                self,
                "margins",
                PageMarginPolicy(default=self.margins),
            )

    def margins_for_page(self, page_index: int) -> PhysicalPadding:
        """
        Return the effective margins for a one-based page index.
        """
        return self.margins.for_page(page_index)


@dataclasses.dataclass(frozen=True)
class PageFormat:
    """
    Reusable project page format that resolves to a document page setup.
    """

    id: PageFormatId
    page_size: PhysicalSize
    resolution: OutputResolution
    margins: PageMarginPolicy = dataclasses.field(default_factory=PageMarginPolicy)
    bleed: PhysicalPadding = dataclasses.field(default_factory=PhysicalPadding.zero)
    safe_area: PhysicalPadding = dataclasses.field(default_factory=PhysicalPadding.zero)
    description: str | None = None
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "tags", normalize_tags(self.tags))

    def to_page_setup(self) -> PageSetup:
        """
        Convert the reusable format into a resolved document page setup.
        """
        return PageSetup(
            trim_size=self.page_size,
            resolution=self.resolution,
            margins=self.margins,
            bleed=self.bleed,
            safe_area=self.safe_area,
        )


class MissingPhysicalSizeMode(enum.Enum):
    """
    Controls how actual-size image placement handles pixel-only images.
    """

    FAIL = "fail"
    USE_DOCUMENT_RESOLUTION = "use-document-resolution"


@dataclasses.dataclass(frozen=True)
class RasterImagePolicy:
    """
    Policy for interpreting raster images without physical metadata.
    """

    missing_physical_size: MissingPhysicalSizeMode = (
        MissingPhysicalSizeMode.USE_DOCUMENT_RESOLUTION
    )


class BorderLineStyle(enum.Enum):
    """
    Stroke pattern used for document image borders.
    """

    SOLID = "solid"
    DOTTED = "dotted"
    DASHED = "dashed"
    LONG_DASHED = "long-dashed"
    DASH_DOT = "dash-dot"
    DASH_DOT_DOT = "dash-dot-dot"


class TileCornerShape(enum.Enum):
    """
    Corner shape used for document tile frames.
    """

    SQUARE = "square"
    ROUNDED = "rounded"
    CUT = "cut"


class CountLabelMode(enum.Enum):
    """
    Controls when inventory count labels are shown.
    """

    NONE = "none"
    ALWAYS = "always"
    ONLY_MULTIPLE = "only-multiple"


class TileLabelPlacement(enum.Enum):
    """
    Tile-relative placement for inventory count labels.
    """

    TOP_LEFT = "top-left"
    TOP_CENTER = "top-center"
    TOP_RIGHT = "top-right"
    CENTER_LEFT = "center-left"
    CENTER = "center"
    CENTER_RIGHT = "center-right"
    BOTTOM_LEFT = "bottom-left"
    BOTTOM_CENTER = "bottom-center"
    BOTTOM_RIGHT = "bottom-right"


@dataclasses.dataclass(frozen=True)
class InventoryCountLabelPlacement:
    """
    Anchor and physical offsets for set inventory count labels.
    """

    anchor: TileLabelPlacement = TileLabelPlacement.BOTTOM_RIGHT
    offset_x: Distance = dataclasses.field(default_factory=lambda: millimeters("-1"))
    offset_y: Distance = dataclasses.field(default_factory=lambda: millimeters("-1"))


@dataclasses.dataclass(frozen=True)
class ImageBorderStyle:
    """
    Border drawn around a displayed document image.
    """

    width: Distance
    color: RgbaColor
    style: BorderLineStyle = BorderLineStyle.SOLID

    def __post_init__(self) -> None:
        if self.width.value <= 0:
            raise ValueError("Image border width must be positive")


@dataclasses.dataclass(frozen=True)
class TileCornerStyle:
    """
    Corner styling for document tile frames.
    """

    shape: TileCornerShape = TileCornerShape.SQUARE
    radius: Distance = dataclasses.field(default_factory=lambda: millimeters("0"))

    def __post_init__(self) -> None:
        if self.radius.value < 0:
            raise ValueError("Tile corner radius cannot be negative")


@dataclasses.dataclass(frozen=True)
class TileFrameStyle:
    """
    Frame styling for document tiles.
    """

    border: ImageBorderStyle | None = None
    corners: TileCornerStyle = dataclasses.field(default_factory=TileCornerStyle)


@dataclasses.dataclass(frozen=True)
class InventoryTileStyle:
    """
    Visual styling for one set inventory tile.
    """

    spacing: PhysicalAxisSpacing = dataclasses.field(
        default_factory=PhysicalAxisSpacing.zero
    )
    frame: TileFrameStyle = dataclasses.field(default_factory=TileFrameStyle)


@dataclasses.dataclass(frozen=True)
class InventoryCountLabel:
    """
    Count label settings for set inventory tiles.
    """

    mode: CountLabelMode = CountLabelMode.ONLY_MULTIPLE
    template: str = "x {count}"
    style: DocumentTextStyle | None = None
    placement: InventoryCountLabelPlacement = dataclasses.field(
        default_factory=InventoryCountLabelPlacement
    )

    def __post_init__(self) -> None:
        if "{count}" not in self.template:
            raise ValueError("Inventory count label template must contain {count}")


@dataclasses.dataclass(frozen=True)
class SetInventoryRendering:
    """
    Rendering settings for set inventory brick preview images.
    """

    scene_preset_id: ScenePresetId | None = None
    output: RenderOutput | None = None
    background: RgbaColor | None = None
    framing: CameraFraming | None = None


@dataclasses.dataclass(frozen=True)
class InventoryTileFrame:
    """
    One semantic tile frame placement on a document page.
    """

    box: PhysicalBox
    style: TileFrameStyle


@dataclasses.dataclass(frozen=True)
class PageCountPolicy:
    """
    Document-level page count constraints.
    """

    multiple_of: int | None = None

    def __post_init__(self) -> None:
        if self.multiple_of is not None and self.multiple_of <= 0:
            raise ValueError("Page count multiple must be positive")


class PageBackground:
    """
    Base class for page backgrounds.
    """


@dataclasses.dataclass(frozen=True)
class ColorPageBackground(PageBackground):
    """
    Solid color page background.
    """

    color: RgbaColor


@dataclasses.dataclass(frozen=True)
class ImagePageBackground(PageBackground):
    """
    Raster image page background.
    """

    image: RasterImage
    opacity: float = 1.0

    def __post_init__(self) -> None:
        if not 0.0 <= self.opacity <= 1.0:
            raise ValueError("Background image opacity must be between 0 and 1")


class PageNumberVisibilityMode(enum.Enum):
    """
    Controls which pages in a section can show page numbers.
    """

    NONE = "none"
    ODD = "odd"
    EVEN = "even"
    ALL = "all"


class PageNumberStyle(enum.Enum):
    """
    Number formatting style for page number values.
    """

    ARABIC = "arabic"
    ROMAN_LOWER = "roman-lower"
    ROMAN_UPPER = "roman-upper"
    ALPHA = "alpha"


class PageNumberContinuity(enum.Enum):
    """
    Controls whether numbering continues across numbered sections.
    """

    CONTINUOUS = "continuous"
    INDEPENDENT = "independent"


@dataclasses.dataclass(frozen=True)
class PageNumberRange:
    """
    Section-relative visible page number range.
    """

    start: int = 1
    end: int | None = None

    def __post_init__(self) -> None:
        if self.start <= 0:
            raise ValueError("Page number visibility range start must be positive")
        if self.end is not None and self.end < self.start:
            raise ValueError("Page number visibility range end cannot precede start")


@dataclasses.dataclass(frozen=True)
class PageNumberVisibility:
    """
    Section-relative page number visibility settings.
    """

    mode: PageNumberVisibilityMode = PageNumberVisibilityMode.ALL
    range: PageNumberRange = dataclasses.field(default_factory=PageNumberRange)


class DocumentTextAnchor(enum.Enum):
    """
    Page-relative anchor for document text placements.
    """

    TOP_LEFT = "top-left"
    TOP_CENTER = "top-center"
    TOP_RIGHT = "top-right"
    CENTER_LEFT = "center-left"
    CENTER = "center"
    CENTER_RIGHT = "center-right"
    BOTTOM_LEFT = "bottom-left"
    BOTTOM_CENTER = "bottom-center"
    BOTTOM_RIGHT = "bottom-right"


class DocumentTextHorizontalAlignment(enum.Enum):
    """
    Horizontal alignment for text within a document text box.
    """

    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"


class DocumentTextVerticalAlignment(enum.Enum):
    """
    Vertical alignment for text within a document text box.
    """

    TOP = "top"
    MIDDLE = "middle"
    BOTTOM = "bottom"


@dataclasses.dataclass(frozen=True)
class DocumentTextBoxSize:
    """
    Physical size of a document text box.
    """

    width: Distance
    height: Distance

    def __post_init__(self) -> None:
        if self.width.value <= 0 or self.height.value <= 0:
            raise ValueError("Document text box dimensions must be positive")


@dataclasses.dataclass(frozen=True)
class DocumentTextOffset:
    """
    Physical offset from a document text anchor.
    """

    x: Distance = dataclasses.field(default_factory=lambda: millimeters("0"))
    y: Distance = dataclasses.field(default_factory=lambda: millimeters("0"))


@dataclasses.dataclass(frozen=True)
class DocumentTextAlignment:
    """
    Alignment for text inside a document text box.
    """

    horizontal: DocumentTextHorizontalAlignment = DocumentTextHorizontalAlignment.CENTER
    vertical: DocumentTextVerticalAlignment = DocumentTextVerticalAlignment.MIDDLE


@dataclasses.dataclass(frozen=True)
class DocumentTextPlacement:
    """
    Anchor-based physical text placement on a document page.
    """

    anchor: DocumentTextAnchor = DocumentTextAnchor.TOP_LEFT
    offset: DocumentTextOffset = dataclasses.field(default_factory=DocumentTextOffset)
    box: DocumentTextBoxSize | None = None
    text_alignment: DocumentTextAlignment = dataclasses.field(
        default_factory=DocumentTextAlignment
    )


@dataclasses.dataclass(frozen=True)
class DocumentTextStyle:
    """
    Text styling for document-native text such as layers and page numbers.
    """

    color: RgbaColor
    font_size_pt: decimal.Decimal = decimal.Decimal("12")
    font: FontSelector = dataclasses.field(default_factory=DefaultFont)

    def __post_init__(self) -> None:
        font_size = decimal.Decimal(self.font_size_pt)
        if font_size <= 0:
            raise ValueError("Document text font size must be positive")
        object.__setattr__(self, "font_size_pt", font_size)

    @classmethod
    def from_text_style(cls, style: TextStyle) -> DocumentTextStyle:
        """
        Create a document text style from a pixel-based composition style.
        """
        return cls(
            color=style.color,
            font_size_pt=decimal.Decimal(style.font_size_px),
            font=style.font,
        )

    def to_text_style(self) -> TextStyle:
        """
        Convert this style to the pixel-based composition text style.
        """
        return TextStyle(
            self.color,
            font_size_px=max(1, int(self.font_size_pt.to_integral_value())),
            font=self.font,
        )


@dataclasses.dataclass(frozen=True)
class PhysicalTextPlacement:
    """
    Physical placement for text on a page.
    """

    box: PhysicalBox
    text_alignment: DocumentTextAlignment = dataclasses.field(
        default_factory=DocumentTextAlignment
    )


@dataclasses.dataclass(frozen=True)
class PageNumbering:
    """
    Page number counter, formatting, visibility, and placement settings.
    """

    enabled: bool = False
    visibility: PageNumberVisibility = dataclasses.field(
        default_factory=PageNumberVisibility
    )
    style: PageNumberStyle = PageNumberStyle.ARABIC
    template: str = "{page}"
    first_value: int = 1
    continuity: PageNumberContinuity = PageNumberContinuity.CONTINUOUS
    text_style: DocumentTextStyle | None = None
    placement: DocumentTextPlacement | None = None

    def __post_init__(self) -> None:
        if self.first_value <= 0:
            raise ValueError("First page number value must be positive")
        if "{page}" not in self.template:
            raise ValueError("Page number template must contain {page}")


@dataclasses.dataclass(frozen=True)
class SectionStretchPolicy:
    """
    Section-level stretching weight for page count adjustment.
    """

    enabled: bool = False
    weight: int = 1

    def __post_init__(self) -> None:
        if self.weight <= 0:
            raise ValueError("Section stretch weight must be positive")


@dataclasses.dataclass(frozen=True)
class SectionPagination:
    """
    Section pagination settings.
    """

    stretch: SectionStretchPolicy = dataclasses.field(
        default_factory=SectionStretchPolicy
    )


@dataclasses.dataclass(frozen=True)
class DocumentSection:
    """
    Base class for configured document sections.
    """

    name: str | None = None
    background: PageBackground | None = None
    page_numbering: PageNumbering = dataclasses.field(default_factory=PageNumbering)
    pagination: SectionPagination = dataclasses.field(default_factory=SectionPagination)

    def __post_init__(self) -> None:
        if self.name == "":
            raise ValueError("Document section name cannot be empty")

    def stretch_policy(self) -> SectionStretchPolicy:
        """
        Return the effective section stretching policy.
        """
        return SectionStretchPolicy(enabled=False)

    def stretch_layout(self) -> object | None:
        """
        Return a layout that can redistribute section content while stretching.
        """
        return None


@dataclasses.dataclass(frozen=True)
class LayeredPageSection(DocumentSection):
    """
    One document section composed from independently placed page layers.
    """

    layers: tuple[object, ...] = dataclasses.field(default_factory=tuple)

    def __post_init__(self) -> None:
        super().__post_init__()
        object.__setattr__(self, "layers", tuple(self.layers))


@dataclasses.dataclass(frozen=True)
class GridDocumentSection(DocumentSection):
    """
    Base class for document sections laid out as a paged image grid.
    """

    layout: object = None

    def stretch_policy(self) -> SectionStretchPolicy:
        """
        Return grid stretching settings for grid sections.
        """
        layout_policy = getattr(self.layout, "stretch_policy", None)
        if layout_policy is None:
            return SectionStretchPolicy(enabled=False)
        return layout_policy(self.pagination)

    def stretch_layout(self) -> object | None:
        """
        Return the grid layout used for page redistribution.
        """
        if getattr(self.layout, "supports_stretching", False):
            return self.layout
        return None


@dataclasses.dataclass(frozen=True)
class ManualSection(GridDocumentSection):
    """
    One document section populated by rendered pages from a project manual.
    """

    manual: object = None
    manual_style: object = None


@dataclasses.dataclass(frozen=True)
class GallerySection(GridDocumentSection):
    """
    One document section populated by passive gallery source images.
    """

    source: object = None


@dataclasses.dataclass(frozen=True)
class SetInventorySection(DocumentSection):
    """
    One document section containing the materialized bricks used by a set.
    """

    set_id: str | None = None
    layout: object = None
    tile_style: InventoryTileStyle = dataclasses.field(
        default_factory=InventoryTileStyle
    )
    count_label: InventoryCountLabel = dataclasses.field(
        default_factory=InventoryCountLabel
    )
    rendering: SetInventoryRendering = dataclasses.field(
        default_factory=SetInventoryRendering
    )

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.set_id == "":
            raise ValueError("Set inventory section set ID cannot be empty")


@dataclasses.dataclass(frozen=True)
class PagedDocumentSpec:
    """
    Configured paged document before source resolution and pagination.
    """

    page_setup: PageSetup | None = None
    sections: tuple[DocumentSection, ...] = dataclasses.field(default_factory=tuple)
    page_format_id: PageFormatId | None = None
    page_count_policy: PageCountPolicy = dataclasses.field(
        default_factory=PageCountPolicy
    )
    raster_image_policy: RasterImagePolicy = dataclasses.field(
        default_factory=RasterImagePolicy
    )
    background: PageBackground | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "sections", tuple(self.sections))
        if not self.sections:
            raise ValueError("Paged document spec must contain at least one section")
        if self.page_setup is None and self.page_format_id is None:
            raise ValueError(
                "Paged document spec must define page_setup or page_format"
            )
        if self.page_setup is not None and self.page_format_id is not None:
            raise ValueError(
                "Paged document spec cannot define both page_setup and page_format"
            )


@dataclasses.dataclass(frozen=True)
class PlacedImage:
    """
    One semantic raster image placement on a page.
    """

    image: RasterImage
    box: PhysicalBox
    scaling: object
    opacity: float = 1.0
    border: ImageBorderStyle | None = None
    clip_frame: TileFrameStyle | None = None

    def __post_init__(self) -> None:
        if not 0.0 <= self.opacity <= 1.0:
            raise ValueError("Placed image opacity must be between 0 and 1")


@dataclasses.dataclass(frozen=True)
class PlacedText:
    """
    One semantic text placement on a page.
    """

    text: str
    placement: PhysicalTextPlacement
    style: DocumentTextStyle

    def __post_init__(self) -> None:
        if not self.text:
            raise ValueError("Placed text cannot be empty")


@dataclasses.dataclass(frozen=True)
class DocumentPage:
    """
    One paginated document page with semantic placed items.
    """

    index: int
    section_index: int
    section_page_index: int
    background: PageBackground | None
    tile_frames: tuple[InventoryTileFrame, ...] = ()
    images: tuple[PlacedImage, ...] = ()
    texts: tuple[PlacedText, ...] = ()

    def __post_init__(self) -> None:
        if self.index <= 0:
            raise ValueError("Document page index must be positive")
        if self.section_index <= 0:
            raise ValueError("Document section index must be positive")
        if self.section_page_index <= 0:
            raise ValueError("Document section page index must be positive")
        object.__setattr__(self, "tile_frames", tuple(self.tile_frames))
        object.__setattr__(self, "images", tuple(self.images))
        object.__setattr__(self, "texts", tuple(self.texts))


@dataclasses.dataclass(frozen=True)
class PagedDocument:
    """
    Resolved paged document ready for export.
    """

    page_setup: PageSetup
    pages: tuple[DocumentPage, ...]
    background: PageBackground | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "pages", tuple(self.pages))
        if not self.pages:
            raise ValueError("Paged document must contain at least one page")
