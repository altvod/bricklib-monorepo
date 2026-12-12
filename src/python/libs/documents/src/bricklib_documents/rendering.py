from __future__ import annotations

import dataclasses
import decimal
import inspect

from bricklib_core.colors.model import RgbaColor
from bricklib_core.geometry.primitives.quantity import Distance, DistanceUnit
from bricklib_core.orchestration.cancellation import raise_if_cancelled
from bricklib_documents.errors import DocumentLayoutError
from bricklib_documents.layout import AutoTileGridLayout, ImageLayerSpec
from bricklib_documents.model import (
    BorderLineStyle as DocumentBorderLineStyle,
)
from bricklib_documents.model import (
    CountLabelMode,
    DocumentTextStyle,
    GallerySection,
    InventoryCountLabel,
    InventoryCountLabelPlacement,
    LayeredPageSection,
    ManualSection,
    PagedDocument,
    PagedDocumentSpec,
    SetInventorySection,
    TileCornerShape,
    TileFrameStyle,
    TileLabelPlacement,
)
from bricklib_documents.pagination import DocumentPaginator, ResolvedDocumentSection
from bricklib_documents.progress import (
    DocumentProgress,
    DocumentProgressReporter,
    NullDocumentProgressReporter,
)
from bricklib_documents.sources import (
    DocumentSourceError,
    DocumentSourceResolver,
    InventoryContentResolver,
    ResolvedInventoryItem,
    ResolvedSectionContent,
)
from bricklib_manuals.progress import ManualProgress, ManualProgressReporter
from bricklib_rendering.composition.composer import ImageComposer
from bricklib_rendering.composition.model import (
    BorderLineStyle as CompositionBorderLineStyle,
)
from bricklib_rendering.composition.model import (
    BottomCenterTextAnchor,
    BottomLeftTextAnchor,
    BottomRightTextAnchor,
    CanvasSpec,
    CenterImageAnchor,
    CenterLeftTextAnchor,
    CenterRightTextAnchor,
    CenterTextAnchor,
    CornerShape,
    HorizontalCollageLayout,
    ImageCollageRequest,
    ImageCompositionRequest,
    ImageLayer,
    ImageLayerBorder,
    ImageLayerCorners,
    ImageLayerFrame,
    ImagePlacement,
    ImageTile,
    RasterImage,
    TextPlacement,
    TextStyle,
    TopCenterTextAnchor,
    TopLeftTextAnchor,
    TopRightTextAnchor,
)
from bricklib_rendering.composition.pillow import PillowImageComposer
from bricklib_rendering.output import ImageSize, OutputResolution, PhysicalSize

_TRANSPARENT = RgbaColor(0.0, 0.0, 0.0, 0.0)


@dataclasses.dataclass(frozen=True)
class BuildPagedDocumentRequest:
    """
    Request to resolve sources and paginate a document spec.
    """

    spec: PagedDocumentSpec
    current_set_id: str | None = None
    progress_reporter: DocumentProgressReporter = dataclasses.field(
        default_factory=NullDocumentProgressReporter
    )


class PagedDocumentBuilder:
    """
    Orchestrates source resolution and pagination for paged documents.
    """

    def __init__(
        self,
        source_resolver: DocumentSourceResolver,
        inventory_resolver: InventoryContentResolver | None = None,
        paginator: DocumentPaginator | None = None,
        inventory_tile_composer: InventoryTileImageComposer | None = None,
    ) -> None:
        self._source_resolver = source_resolver
        self._inventory_resolver = inventory_resolver
        self._paginator = paginator or DocumentPaginator()
        self._inventory_tile_composer = (
            inventory_tile_composer or InventoryTileImageComposer()
        )

    def build(self, request: BuildPagedDocumentRequest) -> PagedDocument:
        """
        Resolve all section content and paginate the document.
        """
        resolved_sections = []
        section_total = len(request.spec.sections)
        request.progress_reporter.update(
            DocumentProgress(
                stage_id="resolve_sections",
                stage_label="Resolving document sections",
                stage_completed=0,
                stage_total=section_total if section_total else None,
            )
        )
        for section_index, section in enumerate(request.spec.sections, start=1):
            raise_if_cancelled()
            request.progress_reporter.update(
                DocumentProgress(
                    stage_id="resolve_sections",
                    stage_label=f"Resolving section {section_index} of {section_total}",
                    stage_completed=section_index - 1,
                    stage_total=section_total,
                )
            )
            if isinstance(section, ManualSection):
                manual_label = section.manual.id.value
                content = _resolve_manual_section(
                    self._source_resolver,
                    section.manual,
                    manual_style=section.manual_style,
                    progress_reporter=_DocumentSectionManualProgressReporter(
                        request.progress_reporter,
                        section_index=section_index,
                        section_total=section_total,
                        manual_label=manual_label,
                    ),
                )
            elif isinstance(section, GallerySection):
                content = self._source_resolver.resolve(section.source)
            elif isinstance(section, LayeredPageSection):
                content = ResolvedSectionContent(
                    tuple(
                        self._source_resolver.resolve_image_path(layer.path)
                        for layer in section.layers
                        if isinstance(layer, ImageLayerSpec)
                    )
                )
            elif isinstance(section, SetInventorySection):
                if self._inventory_resolver is None:
                    raise DocumentSourceError(
                        "Set inventory sections require an inventory resolver"
                    )
                content = self._inventory_resolver.resolve_inventory(
                    section,
                    current_set_id=request.current_set_id,
                )
                content = self._inventory_tile_composer.compose(
                    request.spec,
                    section,
                    content,
                )
            else:
                raise TypeError(
                    f"Unsupported document section {type(section).__name__}"
                )
            resolved_sections.append(
                ResolvedDocumentSection(
                    section=section,
                    content=content,
                )
            )
            request.progress_reporter.update(
                DocumentProgress(
                    stage_id="resolve_sections",
                    stage_label=f"Resolved section {section_index} of {section_total}",
                    stage_completed=section_index,
                    stage_total=section_total,
                )
            )
            raise_if_cancelled()

        request.progress_reporter.update(
            DocumentProgress(
                stage_id="paginate_document",
                stage_label="Paginating document",
                stage_completed=0,
                stage_total=1,
            )
        )
        document = self._paginator.paginate(
            request.spec,
            tuple(resolved_sections),
        )
        raise_if_cancelled()
        request.progress_reporter.update(
            DocumentProgress(
                stage_id="paginate_document",
                stage_label="Paginated document",
                stage_completed=1,
                stage_total=1,
            )
        )
        return document


class _DocumentSectionManualProgressReporter(ManualProgressReporter):
    """
    Copies manual progress into the active document section stage.
    """

    def __init__(
        self,
        document_progress_reporter: DocumentProgressReporter,
        *,
        section_index: int,
        section_total: int,
        manual_label: str,
    ) -> None:
        self._document_progress_reporter = document_progress_reporter
        self._section_index = section_index
        self._section_total = section_total
        self._manual_label = manual_label

    def update(self, progress: ManualProgress) -> None:
        """
        Forward one manual progress update as document section progress.
        """
        self._document_progress_reporter.update(
            DocumentProgress(
                stage_id="resolve_sections",
                stage_label=(
                    f"Section {self._section_index} of {self._section_total}: "
                    f"{self._manual_label}"
                ),
                stage_completed=progress.stage_completed,
                stage_total=progress.stage_total,
                message=progress.message or progress.stage_label,
            )
        )


def _resolve_manual_section(
    source_resolver: DocumentSourceResolver,
    manual,
    *,
    manual_style,
    progress_reporter: ManualProgressReporter,
):
    resolve_manual = source_resolver.resolve_manual
    if "progress_reporter" in inspect.signature(resolve_manual).parameters:
        return resolve_manual(
            manual,
            manual_style=manual_style,
            progress_reporter=progress_reporter,
        )
    return resolve_manual(manual, manual_style=manual_style)


class InventoryTileImageComposer:
    """
    Materializes set inventory items as framed tile rasters before pagination.
    """

    def __init__(self, image_composer: ImageComposer | None = None) -> None:
        self._image_composer = image_composer

    def compose(
        self,
        spec: PagedDocumentSpec,
        section: SetInventorySection,
        content: ResolvedSectionContent,
    ) -> ResolvedSectionContent:
        """
        Replace inventory item images with tile-level composed images.
        """
        if not content.inventory_items:
            return content
        if spec.page_setup is None:
            raise DocumentLayoutError("Paged document spec has unresolved page format")
        if not isinstance(section.layout, AutoTileGridLayout):
            raise DocumentLayoutError("Set inventory sections require auto tile grids")

        image_size, physical_size = _inventory_tile_output_size(
            section,
            spec.page_setup.resolution.dpi,
        )
        composer = self._composer()
        items = tuple(
            dataclasses.replace(
                item,
                image=_compose_inventory_tile(
                    composer,
                    section,
                    item,
                    image_size,
                    physical_size,
                    spec.page_setup.resolution,
                ),
            )
            for item in content.inventory_items
        )
        return dataclasses.replace(content, inventory_items=items)

    def _composer(self) -> ImageComposer:
        if self._image_composer is None:
            self._image_composer = PillowImageComposer()
        return self._image_composer


def _compose_inventory_tile(
    composer: ImageComposer,
    section: SetInventorySection,
    item: ResolvedInventoryItem,
    image_size: ImageSize,
    physical_size: PhysicalSize,
    resolution: OutputResolution,
) -> RasterImage:
    base_tile = _raster_from_composition_result(
        composer.compose(
            ImageCompositionRequest(
                canvas=CanvasSpec(
                    size=image_size,
                    background=_TRANSPARENT,
                    physical_size=physical_size,
                    resolution=resolution,
                ),
                layers=(
                    ImageLayer(
                        image=item.image,
                        placement=ImagePlacement(anchor=CenterImageAnchor()),
                        target_size=_fit_size(item.image.pixel_size, image_size),
                    ),
                ),
            )
        )
    )
    framed = composer.compose_collage(
        ImageCollageRequest(
            tiles=(
                ImageTile(
                    image=base_tile,
                    frame=_composition_tile_frame(
                        section.tile_style.frame,
                        resolution.dpi,
                    ),
                    label=_inventory_count_label_text(section.count_label, item.count),
                    label_placement=_composition_label_placement(
                        section.count_label.placement,
                        resolution.dpi,
                    ),
                ),
            ),
            layout=HorizontalCollageLayout(spacing_px=0),
            background=_TRANSPARENT,
            canvas=CanvasSpec(
                size=image_size,
                background=_TRANSPARENT,
                physical_size=physical_size,
                resolution=resolution,
            ),
            tile_label_style=_composition_label_style(
                section.count_label.style,
                resolution.dpi,
            ),
        )
    )
    return RasterImage(
        image=framed.image,
        mime_type=framed.mime_type,
        pixel_size=framed.pixel_size,
        physical_size=physical_size,
        resolution=resolution,
    )


def _raster_from_composition_result(result) -> RasterImage:
    return RasterImage(
        image=result.image,
        mime_type=result.mime_type,
        pixel_size=result.pixel_size,
        physical_size=result.physical_size,
        resolution=result.resolution,
    )


def _inventory_tile_output_size(
    section: SetInventorySection,
    dpi: int,
) -> tuple[ImageSize, PhysicalSize]:
    layout = section.layout
    if not isinstance(layout, AutoTileGridLayout):
        raise DocumentLayoutError("Set inventory sections require auto tile grids")

    width = _distance_from_mm(
        _distance_to_mm(layout.tile_size)
        - decimal.Decimal("2") * _distance_to_mm(section.tile_style.spacing.horizontal)
    )
    height = _distance_from_mm(
        _distance_to_mm(layout.tile_size)
        - decimal.Decimal("2") * _distance_to_mm(section.tile_style.spacing.vertical)
    )
    if width.value <= 0 or height.value <= 0:
        raise DocumentLayoutError("Inventory tile spacing leaves no tile image area")

    return (
        ImageSize(
            width_px=max(1, _distance_to_pixels(width, dpi)),
            height_px=max(1, _distance_to_pixels(height, dpi)),
        ),
        PhysicalSize(width, height),
    )


def _inventory_count_label_text(
    count_label: InventoryCountLabel,
    count: int,
) -> str | None:
    mode = count_label.mode
    if mode == CountLabelMode.NONE:
        return None
    if mode == CountLabelMode.ONLY_MULTIPLE and count <= 1:
        return None
    if mode not in (CountLabelMode.ALWAYS, CountLabelMode.ONLY_MULTIPLE):
        raise DocumentLayoutError(f"Unsupported inventory count label mode {mode}")
    return count_label.template.format(count=count)


def _composition_label_style(
    style: DocumentTextStyle | None,
    dpi: int,
) -> TextStyle:
    style = style or DocumentTextStyle(
        RgbaColor(0.0, 0.0, 0.0, 1.0),
        font_size_pt=decimal.Decimal("8"),
    )
    return TextStyle(
        color=style.color,
        font_size_px=_font_size_pixels(style.font_size_pt, dpi),
        font=style.font,
    )


def _composition_label_placement(
    placement: InventoryCountLabelPlacement,
    dpi: int,
) -> TextPlacement:
    return TextPlacement(
        anchor=_composition_label_anchor(placement.anchor),
        offset_x_px=_signed_distance_to_pixels(placement.offset_x, dpi),
        offset_y_px=_signed_distance_to_pixels(placement.offset_y, dpi),
    )


def _composition_label_anchor(placement: TileLabelPlacement):
    return {
        TileLabelPlacement.TOP_LEFT: TopLeftTextAnchor(),
        TileLabelPlacement.TOP_CENTER: TopCenterTextAnchor(),
        TileLabelPlacement.TOP_RIGHT: TopRightTextAnchor(),
        TileLabelPlacement.CENTER_LEFT: CenterLeftTextAnchor(),
        TileLabelPlacement.CENTER: CenterTextAnchor(),
        TileLabelPlacement.CENTER_RIGHT: CenterRightTextAnchor(),
        TileLabelPlacement.BOTTOM_LEFT: BottomLeftTextAnchor(),
        TileLabelPlacement.BOTTOM_CENTER: BottomCenterTextAnchor(),
        TileLabelPlacement.BOTTOM_RIGHT: BottomRightTextAnchor(),
    }[placement]


def _composition_tile_frame(
    style: TileFrameStyle,
    dpi: int,
) -> ImageLayerFrame | None:
    corner_size_px = _distance_to_pixels(style.corners.radius, dpi)
    corners = ImageLayerCorners(
        shape=_composition_corner_shape(style.corners.shape),
        size_px=corner_size_px,
    )
    if style.border is None:
        if corners.shape == CornerShape.SQUARE or corners.size_px <= 0:
            return None
        return ImageLayerFrame(corners=corners)

    return ImageLayerFrame(
        border=ImageLayerBorder(
            thickness_px=max(1, _distance_to_pixels(style.border.width, dpi)),
            color=style.border.color,
            style=_composition_border_style(style.border.style),
        ),
        corners=corners,
    )


def _composition_border_style(
    style: DocumentBorderLineStyle,
) -> CompositionBorderLineStyle:
    return {
        DocumentBorderLineStyle.SOLID: CompositionBorderLineStyle.SOLID,
        DocumentBorderLineStyle.DOTTED: CompositionBorderLineStyle.DOTTED,
        DocumentBorderLineStyle.DASHED: CompositionBorderLineStyle.DASHED,
        DocumentBorderLineStyle.LONG_DASHED: CompositionBorderLineStyle.LONG_DASHED,
        DocumentBorderLineStyle.DASH_DOT: CompositionBorderLineStyle.DASH_DOT,
        DocumentBorderLineStyle.DASH_DOT_DOT: (CompositionBorderLineStyle.DASH_DOT_DOT),
    }[style]


def _composition_corner_shape(shape: TileCornerShape) -> CornerShape:
    if shape == TileCornerShape.ROUNDED:
        return CornerShape.ROUNDED
    if shape == TileCornerShape.CUT:
        return CornerShape.CUT
    return CornerShape.SQUARE


def _fit_size(image_size: ImageSize, box_size: ImageSize) -> ImageSize:
    width_scale = decimal.Decimal(box_size.width_px) / decimal.Decimal(
        image_size.width_px
    )
    height_scale = decimal.Decimal(box_size.height_px) / decimal.Decimal(
        image_size.height_px
    )
    scale = min(width_scale, height_scale)
    return ImageSize(
        width_px=max(
            1,
            int((decimal.Decimal(image_size.width_px) * scale).to_integral_value()),
        ),
        height_px=max(
            1,
            int((decimal.Decimal(image_size.height_px) * scale).to_integral_value()),
        ),
    )


def _distance_to_pixels(value: Distance, dpi: int) -> int:
    inches = _distance_to_mm(value) / decimal.Decimal("25.4")
    return max(0, int((inches * decimal.Decimal(dpi)).to_integral_value()))


def _signed_distance_to_pixels(value: Distance, dpi: int) -> int:
    inches = _distance_to_mm(value) / decimal.Decimal("25.4")
    return int((inches * decimal.Decimal(dpi)).to_integral_value())


def _font_size_pixels(value: decimal.Decimal, dpi: int) -> int:
    return max(
        1,
        int((value * decimal.Decimal(dpi) / decimal.Decimal("72")).to_integral_value()),
    )


def _distance_to_mm(value: Distance) -> decimal.Decimal:
    if value.unit == DistanceUnit.MILLIMETERS:
        return value.value
    if value.unit == DistanceUnit.METERS:
        return value.value * decimal.Decimal("1000")
    raise DocumentLayoutError(f"Unsupported document distance unit {value.unit.name}")


def _distance_from_mm(value: decimal.Decimal) -> Distance:
    return Distance(value, DistanceUnit.MILLIMETERS)
