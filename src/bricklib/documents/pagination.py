from __future__ import annotations

import dataclasses
import decimal
import math

from bricklib.documents.errors import DocumentLayoutError
from bricklib.documents.layout import (
    GridSectionLayout,
    ImageLayerSpec,
    LayeredPageLayout,
    TextLayerSpec,
)
from bricklib.documents.model import (
    DocumentPage,
    DocumentSection,
    PagedDocument,
    PagedDocumentSpec,
    PageNumberContinuity,
    PageNumberStyle,
    PageNumberVisibilityMode,
    PhysicalBox,
    PhysicalTextPlacement,
    PlacedImage,
    PlacedText,
    millimeters,
)
from bricklib.documents.sources import ResolvedSectionContent
from bricklib.geometry.primitives.quantity import Distance, DistanceUnit
from bricklib.rendering.composition.model import TextStyle
from bricklib.rendering.material import Color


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
            )
            pages.extend(section_pages)

        pages = self._apply_page_count_policy(spec, tuple(pages), sections)
        pages = self._apply_page_numbers(spec, pages, sections)
        return PagedDocument(
            page_setup=spec.page_setup,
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
    ) -> tuple[DocumentPage, ...]:
        section = resolved_section.section
        layout = section.layout
        if isinstance(layout, GridSectionLayout):
            return self._paginate_grid_section(
                spec,
                section_index,
                section,
                resolved_section.content,
                layout,
            )
        if isinstance(layout, LayeredPageLayout):
            return self._paginate_layered_section(
                section_index,
                section,
                resolved_section.content,
                layout,
            )

        raise DocumentLayoutError(f"Unsupported section layout {type(layout).__name__}")

    def _paginate_grid_section(
        self,
        spec: PagedDocumentSpec,
        section_index: int,
        section: DocumentSection,
        content: ResolvedSectionContent,
        layout: GridSectionLayout,
    ) -> tuple[DocumentPage, ...]:
        boxes = _grid_cell_boxes(spec, layout)
        pages = []
        images = content.images
        page_count = max(1, math.ceil(len(images) / layout.images_per_page))
        for page_index in range(page_count):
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
                    )
                )

            pages.append(
                DocumentPage(
                    index=page_index + 1,
                    section_index=section_index,
                    section_page_index=page_index + 1,
                    background=section.background,
                    images=tuple(page_images),
                )
            )

        return tuple(pages)

    def _paginate_layered_section(
        self,
        section_index: int,
        section: DocumentSection,
        content: ResolvedSectionContent,
        layout: LayeredPageLayout,
    ) -> tuple[DocumentPage, ...]:
        images = []
        for layer in layout.layers:
            images.append(_make_layer_image(content, layer))
        texts = tuple(_make_layer_text(layer) for layer in layout.text_layers)

        return (
            DocumentPage(
                index=1,
                section_index=section_index,
                section_page_index=1,
                background=section.background,
                images=tuple(images),
                texts=texts,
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
) -> PlacedImage:
    try:
        image = content.images[layer.image_index].image
    except IndexError:
        raise DocumentLayoutError(
            f"Layered page image index is out of range: {layer.image_index}"
        ) from None
    if layer.require_aspect_match:
        _ensure_aspect_match(image, layer.box)
    return PlacedImage(
        image=image,
        box=layer.box,
        scaling=layer.image_scaling,
        opacity=layer.opacity,
    )


def _make_layer_text(layer: TextLayerSpec) -> PlacedText:
    return PlacedText(
        text=layer.text,
        placement=layer.placement,
        style=layer.style,
    )


def _make_page_number_text(
    page_numbering,
    page_value: int,
    spec: PagedDocumentSpec,
) -> PlacedText:
    placement = page_numbering.placement or _default_page_number_placement(spec)
    style = page_numbering.text_style or TextStyle(
        Color(0.0, 0.0, 0.0),
        font_size_px=24,
    )
    return PlacedText(
        text=page_numbering.template.format(
            page=_format_page_number(page_value, page_numbering.style)
        ),
        placement=placement,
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


def _content_box(spec: PagedDocumentSpec) -> PhysicalBox:
    page_size = spec.page_setup.trim_size
    margins = spec.page_setup.margins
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


def _default_page_number_placement(spec: PagedDocumentSpec) -> PhysicalTextPlacement:
    page_size = spec.page_setup.trim_size
    return PhysicalTextPlacement(
        PhysicalBox(
            x=millimeters("0"),
            y=_subtract_distance(page_size.height, millimeters("12")),
            width=page_size.width,
            height=millimeters("8"),
        )
    )


def _stretch_section_index(
    sections: tuple[ResolvedDocumentSection, ...],
) -> int | None:
    stretchable = [
        (index, section.section.pagination.stretch.weight)
        for index, section in enumerate(sections, start=1)
        if section.section.pagination.stretch.enabled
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
    if not isinstance(section.layout, GridSectionLayout):
        return None
    boxes = _grid_cell_boxes(spec, section.layout)
    chunks = _split_evenly(images, new_page_count)
    rebuilt = [
        DocumentPage(
            index=page_index,
            section_index=section_index,
            section_page_index=page_index,
            background=section.background,
            images=tuple(
                dataclasses.replace(image, box=boxes[offset])
                for offset, image in enumerate(chunk)
            ),
        )
        for page_index, chunk in enumerate(chunks, start=1)
    ]
    insertion_index = pages.index(section_pages[0])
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


def _grid_cell_boxes(
    spec: PagedDocumentSpec,
    layout: GridSectionLayout,
) -> tuple[PhysicalBox, ...]:
    content_box = _content_box(spec)
    column_gap = layout.column_gap or millimeters("0")
    row_gap = layout.row_gap or millimeters("0")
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


def _add_distance(left: Distance, right: Distance) -> Distance:
    return _distance_from_mm(_distance_to_mm(left) + _distance_to_mm(right))


def _subtract_distance(left: Distance, right: Distance) -> Distance:
    result = _distance_to_mm(left) - _distance_to_mm(right)
    if result <= 0:
        raise DocumentLayoutError(
            "Document physical size calculation became nonpositive"
        )
    return _distance_from_mm(result)


def _multiply_distance(value: Distance, multiplier: int) -> Distance:
    return _distance_from_mm(_distance_to_mm(value) * decimal.Decimal(multiplier))


def _divide_distance(value: Distance, divisor: int) -> Distance:
    return _distance_from_mm(_distance_to_mm(value) / decimal.Decimal(divisor))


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
