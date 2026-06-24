from __future__ import annotations

import dataclasses
import decimal
import math

from bricklib.colors.model import RgbaColor
from bricklib.documents.errors import DocumentLayoutError
from bricklib.documents.layout import (
    AutoTileGridLayout,
    GridFillMode,
    GridHorizontalAlignment,
    GridSectionLayout,
    GridVerticalAlignment,
    ImageLayerSpec,
    ImageScaling,
    TextLayerSpec,
)
from bricklib.documents.model import (
    CountLabelMode,
    DocumentPage,
    DocumentSection,
    DocumentTextAlignment,
    DocumentTextAnchor,
    DocumentTextBoxSize,
    DocumentTextHorizontalAlignment,
    DocumentTextOffset,
    DocumentTextPlacement,
    DocumentTextStyle,
    DocumentTextVerticalAlignment,
    GallerySection,
    GridDocumentSection,
    InventoryTileFrame,
    LayeredPageSection,
    ManualSection,
    PagedDocument,
    PagedDocumentSpec,
    PageNumberContinuity,
    PageNumberStyle,
    PageNumberVisibilityMode,
    PhysicalBox,
    PhysicalPadding,
    PhysicalTextPlacement,
    PlacedImage,
    PlacedText,
    SetInventorySection,
    TileLabelPlacement,
    millimeters,
)
from bricklib.documents.sources import ResolvedSectionContent
from bricklib.geometry.primitives.quantity import Distance, DistanceUnit


@dataclasses.dataclass(frozen=True)
class ResolvedDocumentSection:
    """
    Configured section paired with resolved source content.
    """

    section: DocumentSection
    content: ResolvedSectionContent


class DocumentPaginator:
    """
    Paginates resolved section content into semantic document pages.
    """

    def paginate(
        self,
        spec: PagedDocumentSpec,
        sections: tuple[ResolvedDocumentSection, ...],
    ) -> PagedDocument:
        """
        Create a paged document from resolved document sections.
        """
        if len(sections) != len(spec.sections):
            raise DocumentLayoutError("Resolved section count does not match spec")

        pages = []
        for section_index, resolved_section in enumerate(sections, start=1):
            section_pages = self._paginate_section(
                spec,
                section_index,
                resolved_section,
                start_page_index=len(pages) + 1,
            )
            pages.extend(section_pages)

        pages = self._apply_page_count_policy(spec, tuple(pages), sections)
        pages = self._apply_page_numbers(spec, pages, sections)
        return PagedDocument(
            page_setup=_page_setup(spec),
            pages=pages,
            background=spec.background,
        )

    def _apply_page_numbers(
        self,
        spec: PagedDocumentSpec,
        pages: tuple[DocumentPage, ...],
        sections: tuple[ResolvedDocumentSection, ...],
    ) -> tuple[DocumentPage, ...]:
        pages_by_section = {
            section_index: tuple(
                page for page in pages if page.section_index == section_index
            )
            for section_index in range(1, len(sections) + 1)
        }
        continuous_page_number = 1
        numbered_pages = []
        for page in pages:
            page_numbering = sections[page.section_index - 1].section.page_numbering
            texts = list(page.texts)
            if page_numbering.enabled:
                if page_numbering.continuity == PageNumberContinuity.INDEPENDENT:
                    page_value = (
                        page_numbering.first_value + page.section_page_index - 1
                    )
                else:
                    page_value = continuous_page_number
                    continuous_page_number += 1
                if _should_show_page_number(
                    page_numbering,
                    page.section_page_index,
                    len(pages_by_section[page.section_index]),
                ):
                    texts.append(
                        _make_page_number_text(
                            page_numbering,
                            page_value,
                            spec,
                        )
                    )

            numbered_pages.append(dataclasses.replace(page, texts=tuple(texts)))

        return tuple(numbered_pages)

    def _paginate_section(
        self,
        spec: PagedDocumentSpec,
        section_index: int,
        resolved_section: ResolvedDocumentSection,
        *,
        start_page_index: int,
    ) -> tuple[DocumentPage, ...]:
        section = resolved_section.section
        if isinstance(section, GallerySection | ManualSection):
            return self._paginate_grid_section(
                spec,
                section_index,
                section,
                resolved_section.content,
                section.layout,
                start_page_index=start_page_index,
            )
        if isinstance(section, LayeredPageSection):
            return self._paginate_layered_section(
                spec,
                section_index,
                section,
                resolved_section.content,
                start_page_index=start_page_index,
            )
        if isinstance(section, SetInventorySection):
            return self._paginate_set_inventory_section(
                spec,
                section_index,
                section,
                resolved_section.content,
                start_page_index=start_page_index,
            )

        raise DocumentLayoutError(
            f"Unsupported document section {type(section).__name__}"
        )

    def _paginate_grid_section(
        self,
        spec: PagedDocumentSpec,
        section_index: int,
        section: GridDocumentSection,
        content: ResolvedSectionContent,
        layout: GridSectionLayout,
        *,
        start_page_index: int,
    ) -> tuple[DocumentPage, ...]:
        pages = []
        images = content.images
        page_count = max(1, math.ceil(len(images) / layout.images_per_page))
        for page_index in range(page_count):
            boxes = _grid_cell_boxes(
                spec,
                layout,
                images,
                page_index=start_page_index + page_index,
            )
            page_images = []
            for offset in range(layout.images_per_page):
                image_index = page_index * layout.images_per_page + offset
                if image_index >= len(images):
                    break
                box = boxes[offset]
                if layout.require_aspect_match:
                    _ensure_aspect_match(images[image_index].image, box)
                page_images.append(
                    PlacedImage(
                        image=images[image_index].image,
                        box=box,
                        scaling=layout.image_scaling,
                        border=layout.tile_border,
                    )
                )

            pages.append(
                DocumentPage(
                    index=start_page_index + page_index,
                    section_index=section_index,
                    section_page_index=page_index + 1,
                    background=section.background,
                    images=tuple(page_images),
                )
            )

        return tuple(pages)

    def _paginate_set_inventory_section(
        self,
        spec: PagedDocumentSpec,
        section_index: int,
        section: SetInventorySection,
        content: ResolvedSectionContent,
        *,
        start_page_index: int,
    ) -> tuple[DocumentPage, ...]:
        if not isinstance(section.layout, AutoTileGridLayout):
            raise DocumentLayoutError("Set inventory sections require auto tile grids")

        items = content.inventory_items
        grid = _auto_tile_grid(
            spec,
            section.layout,
            page_index=start_page_index,
        )
        page_count = max(1, math.ceil(len(items) / grid.capacity))
        pages = []
        for page_offset in range(page_count):
            page_index = start_page_index + page_offset
            grid = _auto_tile_grid(spec, section.layout, page_index=page_index)
            tile_frames = []
            images = []
            texts = []
            for offset in range(grid.capacity):
                item_index = page_offset * grid.capacity + offset
                if item_index >= len(items):
                    break
                item = items[item_index]
                tile_box = grid.boxes[offset]
                frame_box = _inset_box(
                    tile_box,
                    _tile_spacing_padding(section.tile_style.spacing),
                )
                tile_frames.append(
                    InventoryTileFrame(
                        box=frame_box,
                        style=section.tile_style.frame,
                    )
                )
                images.append(
                    PlacedImage(
                        image=item.image,
                        box=frame_box,
                        scaling=ImageScaling(),
                        clip_frame=section.tile_style.frame,
                    )
                )
                label = _inventory_count_label_text(section, item.count)
                if label is not None:
                    texts.append(
                        _inventory_count_label(
                            section,
                            frame_box,
                            label,
                        )
                    )

            pages.append(
                DocumentPage(
                    index=page_index,
                    section_index=section_index,
                    section_page_index=page_offset + 1,
                    background=section.background,
                    tile_frames=tuple(tile_frames),
                    images=tuple(images),
                    texts=tuple(texts),
                )
            )

        return tuple(pages)

    def _paginate_layered_section(
        self,
        spec: PagedDocumentSpec,
        section_index: int,
        section: LayeredPageSection,
        content: ResolvedSectionContent,
        *,
        start_page_index: int,
    ) -> tuple[DocumentPage, ...]:
        images = []
        image_index = 0
        texts = []
        for layer in section.layers:
            if isinstance(layer, ImageLayerSpec):
                images.append(_make_layer_image(content, layer, image_index))
                image_index += 1
            elif isinstance(layer, TextLayerSpec):
                texts.append(_make_layer_text(spec, layer))
            else:
                raise DocumentLayoutError(
                    f"Unsupported document layer {type(layer).__name__}"
                )

        return (
            DocumentPage(
                index=start_page_index,
                section_index=section_index,
                section_page_index=1,
                background=section.background,
                images=tuple(images),
                texts=tuple(texts),
            ),
        )

    def _apply_page_count_policy(
        self,
        spec: PagedDocumentSpec,
        pages: tuple[DocumentPage, ...],
        sections: tuple[ResolvedDocumentSection, ...],
    ) -> tuple[DocumentPage, ...]:
        multiple_of = spec.page_count_policy.multiple_of
        if multiple_of is None:
            return pages

        remainder = len(pages) % multiple_of
        if remainder == 0:
            return pages

        pages_to_add = multiple_of - remainder
        stretch_section_index = _stretch_section_index(sections)
        if stretch_section_index is None:
            stretch_section_index = pages[-1].section_index

        output = list(pages)
        redistributed = _redistribute_section_pages(
            spec,
            output,
            sections,
            stretch_section_index,
            pages_to_add,
        )
        if redistributed is not None:
            return redistributed

        section_pages = [
            page for page in output if page.section_index == stretch_section_index
        ]
        next_section_page_index = len(section_pages) + 1
        insertion_index = (
            max(
                index
                for index, page in enumerate(output)
                if page.section_index == stretch_section_index
            )
            + 1
        )
        padding_pages = []
        for offset in range(pages_to_add):
            padding_pages.append(
                DocumentPage(
                    index=len(output) + offset + 1,
                    section_index=stretch_section_index,
                    section_page_index=next_section_page_index + offset,
                    background=sections[stretch_section_index - 1].section.background,
                )
            )

        output[insertion_index:insertion_index] = padding_pages
        return tuple(
            dataclasses.replace(page, index=index)
            for index, page in enumerate(output, start=1)
        )


def _make_layer_image(
    content: ResolvedSectionContent,
    layer: ImageLayerSpec,
    image_index: int,
) -> PlacedImage:
    try:
        image = content.images[image_index].image
    except IndexError:
        raise DocumentLayoutError(
            f"Layered page image layer is missing resolved image: {layer.path}"
        ) from None
    if layer.require_aspect_match:
        _ensure_aspect_match(image, layer.box)
    return PlacedImage(
        image=image,
        box=layer.box,
        scaling=layer.image_scaling,
        opacity=layer.opacity,
    )


def _make_layer_text(spec: PagedDocumentSpec, layer: TextLayerSpec) -> PlacedText:
    return PlacedText(
        text=layer.text,
        placement=PhysicalTextPlacement(
            box=_resolve_text_placement(
                spec,
                layer.placement,
                layer.style,
                layer.text,
            ),
            text_alignment=layer.placement.text_alignment,
        ),
        style=layer.style,
    )


def _make_page_number_text(
    page_numbering,
    page_value: int,
    spec: PagedDocumentSpec,
) -> PlacedText:
    placement = page_numbering.placement or _default_page_number_placement(spec)
    style = page_numbering.text_style or DocumentTextStyle(
        RgbaColor(0.0, 0.0, 0.0, 1.0),
        font_size_pt=decimal.Decimal("10"),
    )
    text = page_numbering.template.format(
        page=_format_page_number(page_value, page_numbering.style)
    )
    return PlacedText(
        text=text,
        placement=PhysicalTextPlacement(
            box=_resolve_text_placement(
                spec,
                placement,
                style,
                text,
            ),
            text_alignment=placement.text_alignment,
        ),
        style=style,
    )


def _should_show_page_number(
    page_numbering,
    section_page_index: int,
    section_page_count: int,
) -> bool:
    visibility = page_numbering.visibility
    if visibility.mode == PageNumberVisibilityMode.NONE:
        return False
    if visibility.mode == PageNumberVisibilityMode.ODD and section_page_index % 2 == 0:
        return False
    if visibility.mode == PageNumberVisibilityMode.EVEN and section_page_index % 2 != 0:
        return False
    if section_page_index < visibility.range.start:
        return False
    if visibility.range.end is not None and section_page_index > visibility.range.end:
        return False
    return section_page_index <= section_page_count


def _format_page_number(value: int, style: PageNumberStyle) -> str:
    if style == PageNumberStyle.ARABIC:
        return str(value)
    if style == PageNumberStyle.ROMAN_LOWER:
        return _to_roman(value).lower()
    if style == PageNumberStyle.ROMAN_UPPER:
        return _to_roman(value)
    if style == PageNumberStyle.ALPHA:
        return _to_alpha(value)
    raise DocumentLayoutError(f"Unsupported page number style {style}")


def _to_roman(value: int) -> str:
    numerals = (
        (1000, "M"),
        (900, "CM"),
        (500, "D"),
        (400, "CD"),
        (100, "C"),
        (90, "XC"),
        (50, "L"),
        (40, "XL"),
        (10, "X"),
        (9, "IX"),
        (5, "V"),
        (4, "IV"),
        (1, "I"),
    )
    result = []
    remainder = value
    for number, numeral in numerals:
        count, remainder = divmod(remainder, number)
        result.append(numeral * count)
    return "".join(result)


def _to_alpha(value: int) -> str:
    result = []
    remainder = value
    while remainder:
        remainder -= 1
        result.append(chr(ord("a") + remainder % 26))
        remainder //= 26
    return "".join(reversed(result))


def _content_box(spec: PagedDocumentSpec, page_index: int) -> PhysicalBox:
    page_setup = _page_setup(spec)
    page_size = page_setup.trim_size
    margins = page_setup.margins_for_page(page_index)
    width = _subtract_distance(
        _subtract_distance(page_size.width, margins.left),
        margins.right,
    )
    height = _subtract_distance(
        _subtract_distance(page_size.height, margins.top),
        margins.bottom,
    )
    return PhysicalBox(
        x=margins.left,
        y=margins.top,
        width=width,
        height=height,
    )


def _default_page_number_placement(spec: PagedDocumentSpec) -> DocumentTextPlacement:
    return DocumentTextPlacement(
        anchor=DocumentTextAnchor.BOTTOM_CENTER,
        offset=_default_bottom_center_offset(),
        box=DocumentTextBoxSize(
            width=millimeters("40"),
            height=millimeters("8"),
        ),
    )


def _default_bottom_center_offset() -> DocumentTextOffset:
    return DocumentTextOffset(
        x=millimeters("0"),
        y=millimeters("-8"),
    )


def _resolve_text_placement(
    spec: PagedDocumentSpec,
    placement: DocumentTextPlacement,
    style: DocumentTextStyle,
    text: str,
) -> PhysicalBox:
    page_size = _page_setup(spec).trim_size
    box_size = placement.box or _default_text_box_size(style, text)
    anchor_x, anchor_y = _anchor_point(page_size, placement.anchor)
    box_x = _origin_from_anchor(
        anchor_x,
        box_size.width,
        _horizontal_anchor_factor(placement.anchor),
    )
    box_y = _origin_from_anchor(
        anchor_y,
        box_size.height,
        _vertical_anchor_factor(placement.anchor),
    )
    return PhysicalBox(
        x=_add_signed_distance(box_x, placement.offset.x),
        y=_add_signed_distance(box_y, placement.offset.y),
        width=box_size.width,
        height=box_size.height,
    )


def _default_text_box_size(
    style: DocumentTextStyle,
    text: str,
) -> DocumentTextBoxSize:
    font_size = style.font_size_pt
    width_points = max(
        decimal.Decimal("12"),
        font_size * decimal.Decimal("0.62") * decimal.Decimal(max(1, len(text))),
    )
    height_points = max(decimal.Decimal("6"), font_size * decimal.Decimal("1.35"))
    return DocumentTextBoxSize(
        width=_points_to_distance(width_points),
        height=_points_to_distance(height_points),
    )


def _anchor_point(
    page_size,
    anchor: DocumentTextAnchor,
) -> tuple[Distance, Distance]:
    x_factor = _horizontal_anchor_factor(anchor)
    y_factor = _vertical_anchor_factor(anchor)
    return (
        _distance_from_mm(_distance_to_mm(page_size.width) * x_factor),
        _distance_from_mm(_distance_to_mm(page_size.height) * y_factor),
    )


def _horizontal_anchor_factor(anchor: DocumentTextAnchor) -> decimal.Decimal:
    if anchor in (
        DocumentTextAnchor.TOP_LEFT,
        DocumentTextAnchor.CENTER_LEFT,
        DocumentTextAnchor.BOTTOM_LEFT,
    ):
        return decimal.Decimal("0")
    if anchor in (
        DocumentTextAnchor.TOP_CENTER,
        DocumentTextAnchor.CENTER,
        DocumentTextAnchor.BOTTOM_CENTER,
    ):
        return decimal.Decimal("0.5")
    return decimal.Decimal("1")


def _vertical_anchor_factor(anchor: DocumentTextAnchor) -> decimal.Decimal:
    if anchor in (
        DocumentTextAnchor.TOP_LEFT,
        DocumentTextAnchor.TOP_CENTER,
        DocumentTextAnchor.TOP_RIGHT,
    ):
        return decimal.Decimal("0")
    if anchor in (
        DocumentTextAnchor.CENTER_LEFT,
        DocumentTextAnchor.CENTER,
        DocumentTextAnchor.CENTER_RIGHT,
    ):
        return decimal.Decimal("0.5")
    return decimal.Decimal("1")


def _origin_from_anchor(
    anchor_position: Distance,
    box_size: Distance,
    factor: decimal.Decimal,
) -> Distance:
    return _distance_from_mm(
        _distance_to_mm(anchor_position) - _distance_to_mm(box_size) * factor
    )


def _points_to_distance(value: decimal.Decimal) -> Distance:
    return _distance_from_mm(value * decimal.Decimal("25.4") / decimal.Decimal("72"))


def _stretch_section_index(
    sections: tuple[ResolvedDocumentSection, ...],
) -> int | None:
    stretchable = [
        (index, section.section.stretch_policy().weight)
        for index, section in enumerate(sections, start=1)
        if section.section.stretch_policy().enabled
    ]
    if not stretchable:
        return None
    return max(stretchable, key=lambda item: item[1])[0]


def _redistribute_section_pages(
    spec: PagedDocumentSpec,
    pages: list[DocumentPage],
    sections: tuple[ResolvedDocumentSection, ...],
    section_index: int,
    pages_to_add: int,
) -> tuple[DocumentPage, ...] | None:
    section_pages = [page for page in pages if page.section_index == section_index]
    if not section_pages:
        return None
    images = tuple(image for page in section_pages for image in page.images)
    new_page_count = len(section_pages) + pages_to_add
    if not images or len(images) < new_page_count:
        return None

    section = sections[section_index - 1].section
    layout = section.stretch_layout()
    if layout is None:
        return None
    chunks = _split_evenly(images, new_page_count)
    insertion_index = pages.index(section_pages[0])
    rebuilt = [
        DocumentPage(
            index=insertion_index + page_index,
            section_index=section_index,
            section_page_index=page_index,
            background=section.background,
            images=tuple(
                dataclasses.replace(image, box=boxes[offset])
                for offset, image in enumerate(chunk)
            ),
        )
        for page_index, chunk in enumerate(chunks, start=1)
        for boxes in (
            _grid_cell_boxes(
                spec,
                layout,
                images,
                page_index=insertion_index + page_index,
            ),
        )
    ]
    output = [page for page in pages if page.section_index != section_index]
    output[insertion_index:insertion_index] = rebuilt
    return tuple(
        dataclasses.replace(page, index=index)
        for index, page in enumerate(output, start=1)
    )


def _split_evenly(
    images: tuple[PlacedImage, ...],
    page_count: int,
) -> tuple[tuple[PlacedImage, ...], ...]:
    chunks = []
    image_index = 0
    for page_index in range(page_count):
        remaining_images = len(images) - image_index
        remaining_pages = page_count - page_index
        chunk_size = math.ceil(remaining_images / remaining_pages)
        chunks.append(images[image_index : image_index + chunk_size])
        image_index += chunk_size
    return tuple(chunks)


@dataclasses.dataclass(frozen=True)
class _AutoTileGrid:
    """
    Computed auto tile grid for one page.
    """

    boxes: tuple[PhysicalBox, ...]
    columns: int
    rows: int

    @property
    def capacity(self) -> int:
        """
        Return the number of tiles that fit on the page.
        """
        return self.columns * self.rows


def _auto_tile_grid(
    spec: PagedDocumentSpec,
    layout: AutoTileGridLayout,
    *,
    page_index: int,
) -> _AutoTileGrid:
    content_box = _inset_box(_content_box(spec, page_index), layout.section_padding)
    tile_size = layout.tile_size
    min_column_gap = layout.min_column_gap or millimeters("0")
    min_row_gap = layout.min_row_gap or millimeters("0")
    columns = _auto_tile_count(content_box.width, tile_size, min_column_gap)
    rows = _auto_tile_count(content_box.height, tile_size, min_row_gap)
    if columns <= 0 or rows <= 0:
        raise DocumentLayoutError("Inventory tile size exceeds page content box")

    column_gap, origin_x = _auto_tile_axis(
        content_box.x,
        content_box.width,
        tile_size,
        columns,
        layout.min_column_gap,
        layout.outer_gutters,
        layout.alignment.horizontal,
    )
    row_gap, origin_y = _auto_tile_axis(
        content_box.y,
        content_box.height,
        tile_size,
        rows,
        layout.min_row_gap,
        layout.outer_gutters,
        layout.alignment.vertical,
    )
    boxes = []
    for offset in range(columns * rows):
        row = offset // columns
        column = offset % columns
        boxes.append(
            PhysicalBox(
                x=_add_signed_distance(
                    origin_x,
                    _multiply_distance(
                        _add_distance(tile_size, column_gap),
                        column,
                    ),
                ),
                y=_add_signed_distance(
                    origin_y,
                    _multiply_distance(
                        _add_distance(tile_size, row_gap),
                        row,
                    ),
                ),
                width=tile_size,
                height=tile_size,
            )
        )
    return _AutoTileGrid(tuple(boxes), columns, rows)


def _auto_tile_count(
    available: Distance,
    tile_size: Distance,
    min_gap: Distance,
) -> int:
    available_mm = _distance_to_mm(available)
    tile_mm = _distance_to_mm(tile_size)
    gap_mm = _distance_to_mm(min_gap)
    if available_mm < tile_mm:
        return 0
    return int((available_mm + gap_mm) // (tile_mm + gap_mm))


def _auto_tile_axis(
    origin: Distance,
    available: Distance,
    tile_size: Distance,
    count: int,
    min_gap: Distance | None,
    outer_gutters: bool,
    alignment,
) -> tuple[Distance, Distance]:
    available_mm = _distance_to_mm(available)
    tile_mm = _distance_to_mm(tile_size)
    min_gap_mm = _distance_to_mm(min_gap or millimeters("0"))
    used_tiles_mm = tile_mm * decimal.Decimal(count)
    remaining_mm = available_mm - used_tiles_mm
    if remaining_mm < 0:
        raise DocumentLayoutError("Inventory tile size exceeds page content box")

    if outer_gutters:
        gap_mm = remaining_mm / decimal.Decimal(count + 1)
        return _distance_from_mm(gap_mm), _distance_from_mm(
            _distance_to_mm(origin) + gap_mm
        )

    if count > 1:
        gap_mm = max(remaining_mm / decimal.Decimal(count - 1), min_gap_mm)
        return _distance_from_mm(gap_mm), origin

    box = PhysicalBox(origin, origin, available, available)
    tile_distance = _distance_from_mm(tile_mm)
    if isinstance(alignment, GridHorizontalAlignment):
        return millimeters("0"), _aligned_x(box, tile_distance, alignment)
    return millimeters("0"), _aligned_y(box, tile_distance, alignment)


def _inventory_count_label_text(
    section: SetInventorySection,
    count: int,
) -> str | None:
    mode = section.count_label.mode
    if mode == CountLabelMode.NONE:
        return None
    if mode == CountLabelMode.ONLY_MULTIPLE and count <= 1:
        return None
    if mode not in (CountLabelMode.ALWAYS, CountLabelMode.ONLY_MULTIPLE):
        raise DocumentLayoutError(f"Unsupported inventory count label mode {mode}")
    return section.count_label.template.format(count=count)


def _inventory_count_label(
    section: SetInventorySection,
    tile_box: PhysicalBox,
    text: str,
) -> PlacedText:
    style = section.count_label.style or DocumentTextStyle(
        RgbaColor(0.0, 0.0, 0.0, 1.0),
        font_size_pt=decimal.Decimal("8"),
    )
    label_box = _tile_label_box(
        tile_box,
        section.count_label.placement.anchor,
        section.count_label.placement.offset_x,
        section.count_label.placement.offset_y,
        _default_text_box_size(style, text),
    )
    return PlacedText(
        text=text,
        placement=PhysicalTextPlacement(
            box=label_box,
            text_alignment=_tile_label_alignment(section.count_label.placement.anchor),
        ),
        style=style,
    )


def _tile_label_box(
    tile_box: PhysicalBox,
    placement: TileLabelPlacement,
    offset_x,
    offset_y,
    size: DocumentTextBoxSize,
) -> PhysicalBox:
    x_factor = _tile_label_horizontal_factor(placement)
    y_factor = _tile_label_vertical_factor(placement)
    return PhysicalBox(
        x=_distance_from_mm(
            _distance_to_mm(tile_box.x)
            + (_distance_to_mm(tile_box.width) - _distance_to_mm(size.width)) * x_factor
            + _distance_to_mm(offset_x)
        ),
        y=_distance_from_mm(
            _distance_to_mm(tile_box.y)
            + (_distance_to_mm(tile_box.height) - _distance_to_mm(size.height))
            * y_factor
            + _distance_to_mm(offset_y)
        ),
        width=size.width,
        height=size.height,
    )


def _tile_spacing_padding(spacing) -> PhysicalPadding:
    return PhysicalPadding(
        top=spacing.vertical,
        right=spacing.horizontal,
        bottom=spacing.vertical,
        left=spacing.horizontal,
    )


def _tile_label_alignment(placement: TileLabelPlacement) -> DocumentTextAlignment:
    return DocumentTextAlignment(
        horizontal={
            TileLabelPlacement.TOP_LEFT: DocumentTextHorizontalAlignment.LEFT,
            TileLabelPlacement.CENTER_LEFT: DocumentTextHorizontalAlignment.LEFT,
            TileLabelPlacement.BOTTOM_LEFT: DocumentTextHorizontalAlignment.LEFT,
            TileLabelPlacement.TOP_CENTER: DocumentTextHorizontalAlignment.CENTER,
            TileLabelPlacement.CENTER: DocumentTextHorizontalAlignment.CENTER,
            TileLabelPlacement.BOTTOM_CENTER: DocumentTextHorizontalAlignment.CENTER,
            TileLabelPlacement.TOP_RIGHT: DocumentTextHorizontalAlignment.RIGHT,
            TileLabelPlacement.CENTER_RIGHT: DocumentTextHorizontalAlignment.RIGHT,
            TileLabelPlacement.BOTTOM_RIGHT: DocumentTextHorizontalAlignment.RIGHT,
        }[placement],
        vertical={
            TileLabelPlacement.TOP_LEFT: DocumentTextVerticalAlignment.TOP,
            TileLabelPlacement.TOP_CENTER: DocumentTextVerticalAlignment.TOP,
            TileLabelPlacement.TOP_RIGHT: DocumentTextVerticalAlignment.TOP,
            TileLabelPlacement.CENTER_LEFT: DocumentTextVerticalAlignment.MIDDLE,
            TileLabelPlacement.CENTER: DocumentTextVerticalAlignment.MIDDLE,
            TileLabelPlacement.CENTER_RIGHT: DocumentTextVerticalAlignment.MIDDLE,
            TileLabelPlacement.BOTTOM_LEFT: DocumentTextVerticalAlignment.BOTTOM,
            TileLabelPlacement.BOTTOM_CENTER: DocumentTextVerticalAlignment.BOTTOM,
            TileLabelPlacement.BOTTOM_RIGHT: DocumentTextVerticalAlignment.BOTTOM,
        }[placement],
    )


def _tile_label_horizontal_factor(placement: TileLabelPlacement) -> decimal.Decimal:
    if placement in (
        TileLabelPlacement.TOP_LEFT,
        TileLabelPlacement.CENTER_LEFT,
        TileLabelPlacement.BOTTOM_LEFT,
    ):
        return decimal.Decimal("0")
    if placement in (
        TileLabelPlacement.TOP_CENTER,
        TileLabelPlacement.CENTER,
        TileLabelPlacement.BOTTOM_CENTER,
    ):
        return decimal.Decimal("0.5")
    return decimal.Decimal("1")


def _tile_label_vertical_factor(placement: TileLabelPlacement) -> decimal.Decimal:
    if placement in (
        TileLabelPlacement.TOP_LEFT,
        TileLabelPlacement.TOP_CENTER,
        TileLabelPlacement.TOP_RIGHT,
    ):
        return decimal.Decimal("0")
    if placement in (
        TileLabelPlacement.CENTER_LEFT,
        TileLabelPlacement.CENTER,
        TileLabelPlacement.CENTER_RIGHT,
    ):
        return decimal.Decimal("0.5")
    return decimal.Decimal("1")


def _grid_cell_boxes(
    spec: PagedDocumentSpec,
    layout: GridSectionLayout,
    images=(),
    *,
    page_index: int = 1,
) -> tuple[PhysicalBox, ...]:
    content_box = _content_box(spec, page_index)
    column_gap = layout.column_gap or millimeters("0")
    row_gap = layout.row_gap or millimeters("0")
    if layout.fill_mode == GridFillMode.SPACED:
        return _spaced_grid_cell_boxes(content_box, layout, column_gap, row_gap)
    if layout.fill_mode == GridFillMode.STICKY:
        return _sticky_grid_cell_boxes(content_box, layout, column_gap, row_gap, images)
    raise DocumentLayoutError(f"Unsupported grid fill mode {layout.fill_mode}")


def _spaced_grid_cell_boxes(
    content_box: PhysicalBox,
    layout: GridSectionLayout,
    column_gap: Distance,
    row_gap: Distance,
) -> tuple[PhysicalBox, ...]:
    cell_width = _divide_distance(
        _subtract_distance(
            content_box.width,
            _multiply_distance(column_gap, layout.columns - 1),
        ),
        layout.columns,
    )
    cell_height = _divide_distance(
        _subtract_distance(
            content_box.height,
            _multiply_distance(row_gap, layout.rows - 1),
        ),
        layout.rows,
    )
    boxes = []
    for offset in range(layout.images_per_page):
        row = offset // layout.columns
        column = offset % layout.columns
        boxes.append(
            _inset_box(
                PhysicalBox(
                    x=_add_distance(
                        content_box.x,
                        _multiply_distance(
                            _add_distance(cell_width, column_gap),
                            column,
                        ),
                    ),
                    y=_add_distance(
                        content_box.y,
                        _multiply_distance(
                            _add_distance(cell_height, row_gap),
                            row,
                        ),
                    ),
                    width=cell_width,
                    height=cell_height,
                ),
                layout.cell_padding,
            )
        )
    return tuple(boxes)


def _sticky_grid_cell_boxes(
    content_box: PhysicalBox,
    layout: GridSectionLayout,
    column_gap: Distance,
    row_gap: Distance,
    images,
) -> tuple[PhysicalBox, ...]:
    tile_width, tile_height = _sticky_tile_size(
        content_box,
        layout,
        column_gap,
        row_gap,
        images,
    )
    group_width = _add_distance(
        _multiply_distance(tile_width, layout.columns),
        _multiply_distance(column_gap, layout.columns - 1),
    )
    group_height = _add_distance(
        _multiply_distance(tile_height, layout.rows),
        _multiply_distance(row_gap, layout.rows - 1),
    )
    if _distance_to_mm(group_width) > _distance_to_mm(content_box.width):
        raise DocumentLayoutError("Sticky grid width exceeds page content box")
    if _distance_to_mm(group_height) > _distance_to_mm(content_box.height):
        raise DocumentLayoutError("Sticky grid height exceeds page content box")

    origin_x = _aligned_x(content_box, group_width, layout.alignment.horizontal)
    origin_y = _aligned_y(content_box, group_height, layout.alignment.vertical)
    boxes = []
    for offset in range(layout.images_per_page):
        row = offset // layout.columns
        column = offset % layout.columns
        boxes.append(
            _inset_box(
                PhysicalBox(
                    x=_add_distance(
                        origin_x,
                        _multiply_distance(
                            _add_distance(tile_width, column_gap),
                            column,
                        ),
                    ),
                    y=_add_distance(
                        origin_y,
                        _multiply_distance(
                            _add_distance(tile_height, row_gap),
                            row,
                        ),
                    ),
                    width=tile_width,
                    height=tile_height,
                ),
                layout.cell_padding,
            )
        )
    return tuple(boxes)


def _sticky_tile_size(
    content_box: PhysicalBox,
    layout: GridSectionLayout,
    column_gap: Distance,
    row_gap: Distance,
    images,
) -> tuple[Distance, Distance]:
    if layout.tile_size is not None:
        return layout.tile_size.width, layout.tile_size.height

    available_width = _subtract_distance(
        content_box.width,
        _multiply_distance(column_gap, layout.columns - 1),
    )
    available_height = _subtract_distance(
        content_box.height,
        _multiply_distance(row_gap, layout.rows - 1),
    )
    max_tile_width = _divide_distance(available_width, layout.columns)
    max_tile_height = _divide_distance(available_height, layout.rows)
    image_ratio = _first_image_ratio(images)
    if image_ratio is None:
        return max_tile_width, max_tile_height

    height_by_width = _divide_distance_decimal(max_tile_width, image_ratio)
    if _distance_to_mm(height_by_width) <= _distance_to_mm(max_tile_height):
        return max_tile_width, height_by_width
    return _multiply_distance_decimal(max_tile_height, image_ratio), max_tile_height


def _aligned_x(
    content_box: PhysicalBox,
    group_width: Distance,
    alignment: GridHorizontalAlignment,
) -> Distance:
    if alignment == GridHorizontalAlignment.LEFT:
        return content_box.x
    remaining = _distance_to_mm(content_box.width) - _distance_to_mm(group_width)
    if alignment == GridHorizontalAlignment.CENTER:
        return _distance_from_mm(
            _distance_to_mm(content_box.x) + remaining / decimal.Decimal("2")
        )
    if alignment == GridHorizontalAlignment.RIGHT:
        return _distance_from_mm(_distance_to_mm(content_box.x) + remaining)
    raise DocumentLayoutError(f"Unsupported horizontal grid alignment {alignment}")


def _aligned_y(
    content_box: PhysicalBox,
    group_height: Distance,
    alignment: GridVerticalAlignment,
) -> Distance:
    if alignment == GridVerticalAlignment.TOP:
        return content_box.y
    remaining = _distance_to_mm(content_box.height) - _distance_to_mm(group_height)
    if alignment == GridVerticalAlignment.CENTER:
        return _distance_from_mm(
            _distance_to_mm(content_box.y) + remaining / decimal.Decimal("2")
        )
    if alignment == GridVerticalAlignment.BOTTOM:
        return _distance_from_mm(_distance_to_mm(content_box.y) + remaining)
    raise DocumentLayoutError(f"Unsupported vertical grid alignment {alignment}")


def _first_image_ratio(images) -> decimal.Decimal | None:
    for image in images:
        raster_image = getattr(image, "image", image)
        return decimal.Decimal(raster_image.pixel_size.width_px) / decimal.Decimal(
            raster_image.pixel_size.height_px
        )
    return None


def _ensure_aspect_match(image, box: PhysicalBox) -> None:
    image_ratio = decimal.Decimal(image.pixel_size.width_px) / decimal.Decimal(
        image.pixel_size.height_px
    )
    box_ratio = _distance_to_mm(box.width) / _distance_to_mm(box.height)
    if abs(image_ratio - box_ratio) > decimal.Decimal("0.01"):
        raise DocumentLayoutError("Image aspect ratio does not match its target box")


def _distance_to_mm(value: Distance) -> decimal.Decimal:
    if value.unit == DistanceUnit.MILLIMETERS:
        return value.value
    if value.unit == DistanceUnit.METERS:
        return value.value * decimal.Decimal("1000")
    raise DocumentLayoutError(f"Unsupported document distance unit {value.unit.name}")


def _distance_from_mm(value: decimal.Decimal) -> Distance:
    return Distance(value, DistanceUnit.MILLIMETERS)


def _page_setup(spec: PagedDocumentSpec):
    if spec.page_setup is None:
        raise DocumentLayoutError("Paged document spec has unresolved page format")
    return spec.page_setup


def _add_distance(left: Distance, right: Distance) -> Distance:
    return _distance_from_mm(_distance_to_mm(left) + _distance_to_mm(right))


def _subtract_distance(left: Distance, right: Distance) -> Distance:
    result = _distance_to_mm(left) - _distance_to_mm(right)
    if result <= 0:
        raise DocumentLayoutError(
            "Document physical size calculation became nonpositive"
        )
    return _distance_from_mm(result)


def _add_signed_distance(left: Distance, right: Distance) -> Distance:
    return _distance_from_mm(_distance_to_mm(left) + _distance_to_mm(right))


def _multiply_distance(value: Distance, multiplier: int) -> Distance:
    return _distance_from_mm(_distance_to_mm(value) * decimal.Decimal(multiplier))


def _multiply_distance_decimal(
    value: Distance,
    multiplier: decimal.Decimal,
) -> Distance:
    return _distance_from_mm(_distance_to_mm(value) * multiplier)


def _divide_distance(value: Distance, divisor: int) -> Distance:
    return _distance_from_mm(_distance_to_mm(value) / decimal.Decimal(divisor))


def _divide_distance_decimal(value: Distance, divisor: decimal.Decimal) -> Distance:
    return _distance_from_mm(_distance_to_mm(value) / divisor)


def _inset_box(box: PhysicalBox, padding) -> PhysicalBox:
    width = _subtract_distance(
        _subtract_distance(box.width, padding.left),
        padding.right,
    )
    height = _subtract_distance(
        _subtract_distance(box.height, padding.top),
        padding.bottom,
    )
    return PhysicalBox(
        x=_add_distance(box.x, padding.left),
        y=_add_distance(box.y, padding.top),
        width=width,
        height=height,
    )
