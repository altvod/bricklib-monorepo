from __future__ import annotations

import dataclasses
import datetime
import decimal
import hashlib
import importlib
import io
import zlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from bricklib.colors.model import RgbaColor
from bricklib.documents.errors import DocumentExportError
from bricklib.documents.export_profiles import (
    PdfConformance,
    ResolvedPdfExportProfile,
    ResolvedPdfOutputIntent,
)
from bricklib.documents.layout import ImageScaling, ImageScalingMode
from bricklib.documents.model import (
    BorderLineStyle,
    ColorPageBackground,
    DocumentTextHorizontalAlignment,
    DocumentTextVerticalAlignment,
    ImagePageBackground,
    MissingPhysicalSizeMode,
    PagedDocument,
    PhysicalBox,
    RasterImagePolicy,
    TileCornerShape,
)
from bricklib.geometry.primitives.quantity import Distance, DistanceUnit
from bricklib.rendering.composition.model import (
    CornerShape,
    FontFile,
    RasterImage,
    SystemFont,
)
from bricklib.rendering.composition.pillow import (
    _matching_system_font_paths,
    apply_image_layer_corner_mask,
    import_pillow_image_composer_dependencies,
)
from bricklib.rendering.output import ImageSize, PhysicalSize

_PNG_MIME_TYPE = "image/png"
_PDF_MIME_TYPE = "application/pdf"
_DOCX_MIME_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)


@dataclasses.dataclass(frozen=True)
class PageImageExportRequest:
    """
    Request to rasterize a paged document into page images.
    """

    document: PagedDocument
    raster_image_policy: RasterImagePolicy = dataclasses.field(
        default_factory=RasterImagePolicy
    )


@dataclasses.dataclass(frozen=True)
class PageImageExportResult:
    """
    Rasterized page images produced from a paged document.
    """

    pages: tuple[RasterImage, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "pages", tuple(self.pages))


class PageImageExporter:
    """
    Rasterizes semantic document pages into PNG images.
    """

    def __init__(self) -> None:
        self._dependencies = import_pillow_image_composer_dependencies()

    def export(self, request: PageImageExportRequest) -> PageImageExportResult:
        """
        Rasterize every page in the document.
        """
        images = []
        for page in request.document.pages:
            images.append(self._render_page(request, page))
        return PageImageExportResult(tuple(images))

    def export_to_directory(
        self,
        request: PageImageExportRequest,
        output_dir: Path | str,
    ) -> PageImageExportResult:
        """
        Rasterize every page and write it to an output directory.
        """
        result = self.export(request)
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        for index, page in enumerate(result.pages, start=1):
            (output_path / f"{index:04d}.png").write_bytes(page.image)
        return result

    def _render_page(self, request: PageImageExportRequest, page) -> RasterImage:
        page_setup = request.document.page_setup
        page_size = page_setup.trim_size
        background = page.background or request.document.background
        pixel_size = ImageSize(
            width_px=_distance_to_pixels(page_size.width, page_setup.resolution.dpi),
            height_px=_distance_to_pixels(page_size.height, page_setup.resolution.dpi),
        )
        canvas = self._dependencies.image.new(
            "RGBA",
            (pixel_size.width_px, pixel_size.height_px),
            _color_to_rgba(_background_color(background)),
        )
        self._draw_background_image(canvas, background)
        draw = self._dependencies.image_draw.Draw(canvas)
        for placed_image in page.images:
            self._draw_image(canvas, placed_image, request)
        for tile_frame in page.tile_frames:
            self._draw_tile_frame(canvas, tile_frame, page_setup.resolution.dpi)
        for text in page.texts:
            self._draw_text(draw, text, page_setup.resolution.dpi)

        return RasterImage(
            image=_encode_png(canvas),
            mime_type=_PNG_MIME_TYPE,
            pixel_size=pixel_size,
            physical_size=page_size,
            resolution=page_setup.resolution,
        )

    def _draw_background_image(self, canvas, background) -> None:
        if not isinstance(background, ImagePageBackground):
            return
        image = self._load_image(background.image)
        image = image.resize(
            canvas.size,
            resample=self._dependencies.image.Resampling.LANCZOS,
        )
        if background.opacity < 1.0:
            image = _apply_opacity(image, background.opacity)
        canvas.paste(image, (0, 0), image)

    def _draw_image(
        self,
        canvas,
        placed_image,
        request: PageImageExportRequest,
    ) -> None:
        if placed_image.clip_frame is not None:
            self._draw_clipped_image(canvas, placed_image, request)
            return
        image = self._load_image(placed_image.image)
        box_px = _box_to_pixels(
            placed_image.box,
            request.document.page_setup.resolution.dpi,
        )
        target_size = _target_image_size(
            placed_image.image,
            placed_image.scaling,
            box_px,
            request,
        )
        image = image.resize(
            target_size,
            resample=self._dependencies.image.Resampling.LANCZOS,
        )
        if placed_image.opacity < 1.0:
            image = _apply_opacity(image, placed_image.opacity)
        x = box_px[0] + (box_px[2] - target_size[0]) // 2
        y = box_px[1] + (box_px[3] - target_size[1]) // 2
        canvas.paste(image, (x, y), image)
        if placed_image.border is not None:
            draw = self._dependencies.image_draw.Draw(canvas)
            _draw_image_border(
                draw,
                (x, y, target_size[0], target_size[1]),
                placed_image.border,
                request.document.page_setup.resolution.dpi,
            )

    def _draw_clipped_image(
        self,
        canvas,
        placed_image,
        request: PageImageExportRequest,
    ) -> None:
        dpi = request.document.page_setup.resolution.dpi
        box_px = _box_to_pixels(placed_image.box, dpi)
        tile = _clipped_placed_image_pillow(
            self._dependencies,
            placed_image,
            request.document,
            request.raster_image_policy,
        )
        if placed_image.opacity < 1.0:
            tile = _apply_opacity(tile, placed_image.opacity)
        canvas.alpha_composite(tile, (box_px[0], box_px[1]))

    def _draw_tile_frame(self, canvas, tile_frame, dpi: int) -> None:
        box = _box_to_pixels(tile_frame.box, dpi)
        x, y, width, height = box
        bounds = (x, y, x + width, y + height)
        style = tile_frame.style
        if style.border is None:
            return
        overlay = self._dependencies.image.new("RGBA", canvas.size, (0, 0, 0, 0))
        draw = self._dependencies.image_draw.Draw(overlay)
        outline = _color_to_rgba(style.border.color)
        stroke_width = max(1, _distance_to_pixels(style.border.width, dpi))
        radius = _distance_to_pixels(style.corners.radius, dpi)
        if style.corners.shape == TileCornerShape.ROUNDED:
            draw.rounded_rectangle(
                bounds,
                radius=radius,
                outline=outline,
                width=stroke_width,
            )
            canvas.alpha_composite(overlay)
            return
        if style.corners.shape == TileCornerShape.CUT and radius > 0:
            points = _cut_corner_points(x, y, width, height, radius)
            _draw_polygon_border(
                draw,
                points,
                style.border.style,
                outline,
                stroke_width,
            )
            canvas.alpha_composite(overlay)
            return
        _draw_image_border(draw, box, style.border, dpi)
        canvas.alpha_composite(overlay)

    def _draw_text(self, draw, placed_text, dpi: int) -> None:
        font = self._load_text_font(
            placed_text.style.font,
            _font_size_pixels(placed_text.style.font_size_pt, dpi),
        )
        box_px = _box_to_pixels(placed_text.placement.box, dpi)
        text_bounds = draw.textbbox((0, 0), placed_text.text, font=font)
        text_width = text_bounds[2] - text_bounds[0]
        text_height = text_bounds[3] - text_bounds[1]
        x = _aligned_pixel_coordinate(
            box_px[0],
            box_px[2],
            text_width,
            _horizontal_text_alignment_factor(
                placed_text.placement.text_alignment.horizontal
            ),
        )
        y = _aligned_pixel_coordinate(
            box_px[1],
            box_px[3],
            text_height,
            _vertical_text_alignment_factor(
                placed_text.placement.text_alignment.vertical
            ),
        )
        draw.text(
            (x - text_bounds[0], y - text_bounds[1]),
            placed_text.text,
            fill=_color_to_rgba(placed_text.style.color),
            font=font,
        )

    def _load_text_font(self, font, font_size_px: int):
        if isinstance(font, FontFile):
            return self._dependencies.image_font.truetype(font.path, font_size_px)
        if isinstance(font, SystemFont):
            for font_path in _matching_system_font_paths(
                font.family,
                font.weight,
                font.slant,
            ):
                return self._dependencies.image_font.truetype(
                    str(font_path),
                    font_size_px,
                )
        try:
            return self._dependencies.image_font.load_default(size=font_size_px)
        except TypeError:
            return self._dependencies.image_font.load_default()

    def _load_image(self, raster_image: RasterImage):
        image = self._dependencies.image.open(io.BytesIO(raster_image.image)).convert(
            "RGBA"
        )
        if image.size != (
            raster_image.pixel_size.width_px,
            raster_image.pixel_size.height_px,
        ):
            raise DocumentExportError(
                "Raster image bytes do not match declared pixel size"
            )
        return image


def _target_image_size(
    image: RasterImage,
    scaling: ImageScaling,
    box_px: tuple[int, int, int, int],
    request: PageImageExportRequest,
) -> tuple[int, int]:
    if scaling.mode == ImageScalingMode.FIT:
        return _fit_size(
            image_size=(image.pixel_size.width_px, image.pixel_size.height_px),
            box_size=(box_px[2], box_px[3]),
        )
    if scaling.mode == ImageScalingMode.ACTUAL_SIZE:
        return _actual_size(image, request)

    raise DocumentExportError(f"Unsupported image scaling mode {scaling.mode}")


def _actual_size(
    image: RasterImage,
    request: PageImageExportRequest,
) -> tuple[int, int]:
    if image.physical_size is not None:
        return (
            _distance_to_pixels(
                image.physical_size.width,
                request.document.page_setup.resolution.dpi,
            ),
            _distance_to_pixels(
                image.physical_size.height,
                request.document.page_setup.resolution.dpi,
            ),
        )
    if image.resolution is not None:
        scale = decimal.Decimal(
            request.document.page_setup.resolution.dpi
        ) / decimal.Decimal(image.resolution.dpi)
        width = decimal.Decimal(image.pixel_size.width_px) * scale
        height = decimal.Decimal(image.pixel_size.height_px) * scale
        return (
            max(1, int(width.to_integral_value())),
            max(1, int(height.to_integral_value())),
        )
    if (
        request.raster_image_policy.missing_physical_size
        == MissingPhysicalSizeMode.USE_DOCUMENT_RESOLUTION
    ):
        return (image.pixel_size.width_px, image.pixel_size.height_px)

    raise DocumentExportError("Actual-size image is missing physical metadata")


def _fit_size(
    image_size: tuple[int, int],
    box_size: tuple[int, int],
) -> tuple[int, int]:
    width_scale = decimal.Decimal(box_size[0]) / decimal.Decimal(image_size[0])
    height_scale = decimal.Decimal(box_size[1]) / decimal.Decimal(image_size[1])
    scale = min(width_scale, height_scale)
    return (
        max(1, int((decimal.Decimal(image_size[0]) * scale).to_integral_value())),
        max(1, int((decimal.Decimal(image_size[1]) * scale).to_integral_value())),
    )


def _draw_image_border(
    draw,
    frame: tuple[int, int, int, int],
    border,
    dpi: int,
) -> None:
    x, y, width, height = frame
    line_width = max(1, _distance_to_pixels(border.width, dpi))
    color = _color_to_rgba(border.color)
    rectangle = (x, y, x + width - 1, y + height - 1)
    pattern = _border_dash_pattern_pixels(border.style, line_width)
    if pattern is None:
        draw.rectangle(rectangle, outline=color, width=line_width)
        return

    left, top, right, bottom = rectangle
    _draw_dashed_line(draw, (left, top), (right, top), pattern, color, line_width)
    _draw_dashed_line(draw, (right, top), (right, bottom), pattern, color, line_width)
    _draw_dashed_line(draw, (right, bottom), (left, bottom), pattern, color, line_width)
    _draw_dashed_line(draw, (left, bottom), (left, top), pattern, color, line_width)


def _draw_dashed_line(
    draw,
    start: tuple[int, int],
    end: tuple[int, int],
    pattern: tuple[int, ...],
    color,
    line_width: int,
) -> None:
    x1, y1 = start
    x2, y2 = end
    horizontal = y1 == y2
    total_length = abs(x2 - x1) if horizontal else abs(y2 - y1)
    direction = 1
    if horizontal and x2 < x1:
        direction = -1
    if not horizontal and y2 < y1:
        direction = -1

    position = 0
    pattern_index = 0
    draw_segment = True
    while position < total_length:
        segment_length = min(pattern[pattern_index], total_length - position)
        if draw_segment and segment_length > 0:
            if horizontal:
                segment_start = (x1 + direction * position, y1)
                segment_end = (x1 + direction * (position + segment_length), y1)
            else:
                segment_start = (x1, y1 + direction * position)
                segment_end = (x1, y1 + direction * (position + segment_length))
            draw.line(
                (segment_start, segment_end),
                fill=color,
                width=line_width,
            )
        position += segment_length
        pattern_index = (pattern_index + 1) % len(pattern)
        draw_segment = not draw_segment


def _draw_polygon_border(
    draw,
    points: tuple[tuple[int, int], ...],
    style: BorderLineStyle,
    color,
    line_width: int,
) -> None:
    pattern = _border_dash_pattern_pixels(style, line_width)
    closed_points = points + (points[0],)
    if pattern is None:
        draw.line(closed_points, fill=color, width=line_width)
        return
    for start, end in zip(closed_points, closed_points[1:], strict=True):
        _draw_dashed_line(draw, start, end, pattern, color, line_width)


def _cut_corner_points(
    x: int,
    y: int,
    width: int,
    height: int,
    radius: int,
) -> tuple[tuple[int, int], ...]:
    return (
        (x + radius, y),
        (x + width - radius - 1, y),
        (x + width - 1, y + radius),
        (x + width - 1, y + height - radius - 1),
        (x + width - radius - 1, y + height - 1),
        (x + radius, y + height - 1),
        (x, y + height - radius - 1),
        (x, y + radius),
    )


def _composition_corner_shape(shape: TileCornerShape) -> CornerShape:
    if shape == TileCornerShape.ROUNDED:
        return CornerShape.ROUNDED
    if shape == TileCornerShape.CUT:
        return CornerShape.CUT
    return CornerShape.SQUARE


def _border_dash_pattern_pixels(
    style: BorderLineStyle,
    line_width: int,
) -> tuple[int, ...] | None:
    if style == BorderLineStyle.SOLID:
        return None
    if style == BorderLineStyle.DOTTED:
        return (line_width, line_width * 2)
    if style == BorderLineStyle.DASHED:
        return (line_width * 4, line_width * 2)
    if style == BorderLineStyle.LONG_DASHED:
        return (line_width * 8, line_width * 3)
    if style == BorderLineStyle.DASH_DOT:
        return (line_width * 4, line_width * 2, line_width, line_width * 2)
    if style == BorderLineStyle.DASH_DOT_DOT:
        return (
            line_width * 4,
            line_width * 2,
            line_width,
            line_width * 2,
            line_width,
            line_width * 2,
        )
    raise DocumentExportError(f"Unsupported border line style {style}")


def _background_color(background) -> RgbaColor:
    if isinstance(background, ColorPageBackground):
        return background.color
    return RgbaColor(1.0, 1.0, 1.0, 1.0)


def _box_to_pixels(box: PhysicalBox, dpi: int) -> tuple[int, int, int, int]:
    return (
        _distance_to_pixels(box.x, dpi),
        _distance_to_pixels(box.y, dpi),
        _distance_to_pixels(box.width, dpi),
        _distance_to_pixels(box.height, dpi),
    )


def _distance_to_pixels(value: Distance, dpi: int) -> int:
    millimeters = _distance_to_mm(value)
    inches = millimeters / decimal.Decimal("25.4")
    return max(1, int((inches * decimal.Decimal(dpi)).to_integral_value()))


def _font_size_pixels(value: decimal.Decimal, dpi: int) -> int:
    return max(
        1,
        int((value * decimal.Decimal(dpi) / decimal.Decimal("72")).to_integral_value()),
    )


def _aligned_pixel_coordinate(
    box_start: int,
    box_size: int,
    content_size: int,
    factor: decimal.Decimal,
) -> int:
    return int(
        decimal.Decimal(box_start)
        + (decimal.Decimal(box_size) - decimal.Decimal(content_size)) * factor
    )


def _distance_to_mm(value: Distance) -> decimal.Decimal:
    if value.unit == DistanceUnit.MILLIMETERS:
        return value.value
    if value.unit == DistanceUnit.METERS:
        return value.value * decimal.Decimal("1000")
    raise DocumentExportError(f"Unsupported document distance unit {value.unit.name}")


def _color_to_rgba(color: RgbaColor) -> tuple[int, int, int, int]:
    return (
        _channel_to_byte(color.red),
        _channel_to_byte(color.green),
        _channel_to_byte(color.blue),
        _channel_to_byte(color.alpha),
    )


def _channel_to_byte(value: float) -> int:
    return max(0, min(255, int(round(value * 255))))


def _apply_opacity(image, opacity: float):
    alpha = image.getchannel("A")
    alpha = alpha.point(lambda value: int(value * opacity))
    image.putalpha(alpha)
    return image


def _encode_png(image) -> bytes:
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def _clipped_placed_image_raster(
    dependencies,
    placed_image,
    document: PagedDocument,
    raster_image_policy: RasterImagePolicy,
) -> RasterImage:
    tile = _clipped_placed_image_pillow(
        dependencies,
        placed_image,
        document,
        raster_image_policy,
    )
    return RasterImage(
        image=_encode_png(tile),
        mime_type=_PNG_MIME_TYPE,
        pixel_size=ImageSize(tile.width, tile.height),
        physical_size=PhysicalSize(placed_image.box.width, placed_image.box.height),
        resolution=document.page_setup.resolution,
    )


def _exportable_placed_image(
    dependencies,
    placed_image,
    document: PagedDocument,
    raster_image_policy: RasterImagePolicy,
):
    if placed_image.clip_frame is None:
        return placed_image
    return dataclasses.replace(
        placed_image,
        image=_clipped_placed_image_raster(
            dependencies,
            placed_image,
            document,
            raster_image_policy,
        ),
        scaling=ImageScaling(),
        clip_frame=None,
    )


def _clipped_placed_image_pillow(
    dependencies,
    placed_image,
    document: PagedDocument,
    raster_image_policy: RasterImagePolicy,
):
    box_px = _box_to_pixels(placed_image.box, document.page_setup.resolution.dpi)
    image = _load_pillow_raster_image(dependencies, placed_image.image)
    target_size = _target_image_size(
        placed_image.image,
        placed_image.scaling,
        box_px,
        PageImageExportRequest(document, raster_image_policy),
    )
    image = image.resize(
        target_size,
        resample=dependencies.image.Resampling.LANCZOS,
    )
    tile = dependencies.image.new(
        "RGBA",
        (box_px[2], box_px[3]),
        (0, 0, 0, 0),
    )
    x = (box_px[2] - target_size[0]) // 2
    y = (box_px[3] - target_size[1]) // 2
    tile.paste(image, (x, y), image)
    style = placed_image.clip_frame
    radius = _distance_to_pixels(
        style.corners.radius,
        document.page_setup.resolution.dpi,
    )
    return apply_image_layer_corner_mask(
        dependencies,
        tile,
        _composition_corner_shape(style.corners.shape),
        radius,
    )


def _load_pillow_raster_image(dependencies, raster_image: RasterImage):
    image = dependencies.image.open(io.BytesIO(raster_image.image)).convert("RGBA")
    if image.size != (
        raster_image.pixel_size.width_px,
        raster_image.pixel_size.height_px,
    ):
        raise DocumentExportError("Raster image bytes do not match declared pixel size")
    return image


@dataclasses.dataclass(frozen=True)
class PdfExportRequest:
    """
    Request to export a paged document to native PDF primitives.
    """

    document: PagedDocument
    raster_image_policy: RasterImagePolicy = dataclasses.field(
        default_factory=RasterImagePolicy
    )
    profile: ResolvedPdfExportProfile = dataclasses.field(
        default_factory=ResolvedPdfExportProfile
    )


@dataclasses.dataclass(frozen=True)
class PdfExportResult:
    """
    PDF export result.
    """

    document: bytes
    mime_type: str = _PDF_MIME_TYPE


class PdfDocumentExporter:
    """
    Exports paged documents to PDF with separate image and text objects.
    """

    def __init__(self) -> None:
        self._dependencies = import_pillow_image_composer_dependencies()

    def export(self, request: PdfExportRequest) -> PdfExportResult:
        """
        Export the document to PDF bytes.
        """
        if request.profile.conformance == PdfConformance.PDF_X_1A_2003:
            return self._export_pdf_x_1a_2003(request)
        if request.profile.conformance != PdfConformance.STANDARD:
            raise DocumentExportError(
                f"Unsupported PDF conformance {request.profile.conformance.value!r}"
            )
        builder = _PdfBuilder()
        srgb_profile_id = builder.add_stream(
            _srgb_profile_bytes(),
            dictionary=(
                f"<< /N 3 /Alternate /DeviceRGB /Length {len(_srgb_profile_bytes())} >>"
            ).encode("ascii"),
        )
        font_ids = {
            "F1": builder.add_object(
                b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
            ),
            "F2": builder.add_object(
                b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>"
            ),
            "F3": builder.add_object(
                b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Oblique >>"
            ),
            "F4": builder.add_object(
                b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-BoldOblique >>"
            ),
        }
        pages_id = builder.reserve_object()
        page_ids = []
        for page in request.document.pages:
            page_ids.append(
                self._add_page(
                    builder,
                    request,
                    page,
                    font_ids,
                    pages_id,
                    srgb_profile_id,
                )
            )

        builder.replace_object(
            pages_id,
            b"<< /Type /Pages /Kids ["
            + b" ".join(f"{page_id} 0 R".encode("ascii") for page_id in page_ids)
            + f"] /Count {len(page_ids)} >>".encode("ascii"),
        )
        catalog_id = builder.add_object(
            f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode("ascii")
        )
        return PdfExportResult(builder.build(catalog_id))

    def _export_pdf_x_1a_2003(self, request: PdfExportRequest) -> PdfExportResult:
        output_intent = request.profile.output_intent
        if output_intent is None:
            raise DocumentExportError("PDF/X-1a:2003 requires an output intent")

        builder = _PdfBuilder()
        destination_profile_id = None
        if output_intent.icc_profile is not None:
            _validate_cmyk_icc_profile(output_intent.icc_profile)
            destination_profile_id = builder.add_stream(
                output_intent.icc_profile,
                dictionary=(
                    f"<< /N 4 /Alternate /DeviceCMYK "
                    f"/Length {len(output_intent.icc_profile)} >>"
                ).encode("ascii"),
            )
        output_intent_id = builder.add_object(
            _pdf_x_output_intent_dictionary(output_intent, destination_profile_id)
        )
        pages_id = builder.reserve_object()
        rasterized = PageImageExporter().export(
            PageImageExportRequest(
                document=request.document,
                raster_image_policy=request.raster_image_policy,
            )
        )
        page_ids = []
        for raster_page in rasterized.pages:
            image = self._dependencies.image.open(
                io.BytesIO(raster_page.image)
            ).convert("RGB")
            cmyk_image = _convert_image_to_output_cmyk(image, output_intent)
            image_id = self._add_pillow_image_object(
                builder,
                cmyk_image,
                color_space="/DeviceCMYK",
            )
            page_ids.append(
                self._add_flattened_pdf_x_page(
                    builder,
                    request,
                    pages_id,
                    image_id,
                )
            )

        builder.replace_object(
            pages_id,
            b"<< /Type /Pages /Kids ["
            + b" ".join(f"{page_id} 0 R".encode("ascii") for page_id in page_ids)
            + f"] /Count {len(page_ids)} >>".encode("ascii"),
        )
        catalog_id = builder.add_object(
            (
                f"<< /Type /Catalog /Pages {pages_id} 0 R "
                f"/OutputIntents [{output_intent_id} 0 R] >>"
            ).encode("ascii")
        )
        info_id = builder.add_object(_pdf_x_info_dictionary())
        result = PdfExportResult(builder.build(catalog_id, info_id=info_id))
        _validate_generated_pdf_x_1a(result.document)
        return result

    def export_to_file(
        self,
        request: PdfExportRequest,
        output_file: Path | str,
    ) -> PdfExportResult:
        """
        Export the document and write it to a PDF file.
        """
        result = self.export(request)
        path = Path(output_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(result.document)
        return result

    def _add_page(
        self,
        builder,
        request: PdfExportRequest,
        page,
        font_ids: dict[str, int],
        pages_id: int,
        srgb_profile_id: int,
    ) -> int:
        page_setup = request.document.page_setup
        trim_width = _distance_to_points(page_setup.trim_size.width)
        trim_height = _distance_to_points(page_setup.trim_size.height)
        bleed = page_setup.bleed
        bleed_left = _distance_to_points(bleed.left)
        bleed_right = _distance_to_points(bleed.right)
        bleed_top = _distance_to_points(bleed.top)
        bleed_bottom = _distance_to_points(bleed.bottom)
        media_width = trim_width + bleed_left + bleed_right
        media_height = trim_height + bleed_top + bleed_bottom
        content = []
        xobjects = {}
        graphics_states: dict[float, str] = {}
        background = page.background or request.document.background
        self._append_background(
            content,
            background,
            trim_width,
            trim_height,
            bleed_left,
            bleed_bottom,
        )
        if isinstance(background, ImagePageBackground):
            name = "Bg"
            xobjects[name] = self._add_image_object(
                builder,
                background.image,
                srgb_profile_id,
            )
            content.append(
                f"q {_pdf_number(trim_width)} 0 0 {_pdf_number(trim_height)} "
                f"{_pdf_number(bleed_left)} {_pdf_number(bleed_bottom)} cm "
                f"/{name} Do Q"
            )
        for image_index, placed_image in enumerate(page.images, start=1):
            name = f"Im{image_index}"
            export_image = _exportable_placed_image(
                self._dependencies,
                placed_image,
                request.document,
                request.raster_image_policy,
            )
            xobjects[name] = self._add_image_object(
                builder,
                export_image.image,
                srgb_profile_id,
            )
            self._append_image(
                content,
                name,
                export_image,
                request,
                bleed_left,
                bleed_bottom,
                graphics_states,
            )
        for tile_frame in page.tile_frames:
            self._append_tile_frame(
                content,
                tile_frame,
                bleed_left,
                bleed_bottom,
                trim_height,
                graphics_states,
            )
        for text in page.texts:
            self._append_text(content, text, bleed_left, bleed_bottom, trim_height)

        content_stream = "\n".join(content).encode("latin-1")
        content_id = builder.add_stream(content_stream)
        extgstates = {
            name: builder.add_object(
                (
                    f"<< /Type /ExtGState /CA "
                    f"{_pdf_number(decimal.Decimal(str(alpha)))} >>"
                ).encode("ascii")
            )
            for alpha, name in graphics_states.items()
        }
        resources = _page_resources(font_ids, xobjects, srgb_profile_id, extgstates)
        page_id = builder.reserve_object()
        builder.replace_object(
            page_id,
            (
                f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 "
                f"{_pdf_number(media_width)} {_pdf_number(media_height)}] "
                f"/TrimBox [{_pdf_number(bleed_left)} {_pdf_number(bleed_bottom)} "
                f"{_pdf_number(bleed_left + trim_width)} "
                f"{_pdf_number(bleed_bottom + trim_height)}] "
                f"/BleedBox [0 0 {_pdf_number(media_width)} "
                f"{_pdf_number(media_height)}] "
                f"/Resources {resources} /Contents {content_id} 0 R >>"
            ).encode("ascii"),
        )
        return page_id

    def _append_background(
        self,
        content: list[str],
        background,
        width: decimal.Decimal,
        height: decimal.Decimal,
        offset_x: decimal.Decimal,
        offset_y: decimal.Decimal,
    ) -> None:
        color = _background_color(background)
        content.append(
            f"q /CS0 cs {_pdf_color(color)} scn "
            f"{_pdf_number(offset_x)} {_pdf_number(offset_y)} "
            f"{_pdf_number(width)} {_pdf_number(height)} re f Q"
        )

    def _append_image(
        self,
        content: list[str],
        name: str,
        placed_image,
        request: PdfExportRequest,
        offset_x: decimal.Decimal,
        offset_y: decimal.Decimal,
        graphics_states: dict[float, str],
    ) -> None:
        box = _box_to_points(placed_image.box)
        target_width, target_height = _target_image_size_points(
            placed_image.image,
            placed_image.scaling,
            box,
            request,
        )
        x = offset_x + box[0] + (box[2] - target_width) / decimal.Decimal("2")
        y = (
            offset_y
            + _distance_to_points(request.document.page_setup.trim_size.height)
            - box[1]
            - (box[3] + target_height) / decimal.Decimal("2")
        )
        content.append(
            f"q {_pdf_number(target_width)} 0 0 {_pdf_number(target_height)} "
            f"{_pdf_number(x)} {_pdf_number(y)} cm /{name} Do Q"
        )
        if placed_image.border is not None:
            self._append_image_border(
                content,
                placed_image.border,
                x,
                y,
                target_width,
                target_height,
                graphics_states,
            )

    def _append_image_border(
        self,
        content: list[str],
        border,
        x: decimal.Decimal,
        y: decimal.Decimal,
        width: decimal.Decimal,
        height: decimal.Decimal,
        graphics_states: dict[float, str],
    ) -> None:
        line_width = _distance_to_points(border.width)
        alpha = ""
        if border.color.alpha < 1.0:
            alpha = (
                f"/{_pdf_graphics_state_name(graphics_states, border.color.alpha)} gs "
            )
        content.append(
            f"q {_pdf_number(line_width)} w "
            f"{alpha}"
            f"/CS0 CS {_pdf_color(border.color)} SCN "
            f"{_pdf_dash_pattern(border.style, line_width)} "
            f"{_pdf_number(x)} {_pdf_number(y)} "
            f"{_pdf_number(width)} {_pdf_number(height)} re S Q"
        )

    def _append_tile_frame(
        self,
        content: list[str],
        tile_frame,
        offset_x: decimal.Decimal,
        offset_y: decimal.Decimal,
        trim_height: decimal.Decimal,
        graphics_states: dict[float, str],
    ) -> None:
        box = _box_to_points(tile_frame.box)
        x = offset_x + box[0]
        y = offset_y + trim_height - box[1] - box[3]
        width = box[2]
        height = box[3]
        style = tile_frame.style
        if style.border is not None:
            self._append_image_border(
                content,
                style.border,
                x,
                y,
                width,
                height,
                graphics_states,
            )

    def _append_text(
        self,
        content: list[str],
        placed_text,
        offset_x: decimal.Decimal,
        offset_y: decimal.Decimal,
        trim_height: decimal.Decimal,
    ) -> None:
        box = _box_to_points(placed_text.placement.box)
        font_name = _pdf_font_name(placed_text.style.font)
        font_size = placed_text.style.font_size_pt
        text_width = _estimated_text_width_points(placed_text.text, font_size)
        text_height = font_size
        x = offset_x + _aligned_point_coordinate(
            box[0],
            box[2],
            text_width,
            _horizontal_text_alignment_factor(
                placed_text.placement.text_alignment.horizontal
            ),
        )
        y_top = (
            offset_y + trim_height - _distance_to_points(placed_text.placement.box.y)
        )
        y = y_top - _aligned_point_coordinate(
            decimal.Decimal("0"),
            box[3],
            text_height,
            _vertical_text_alignment_factor(
                placed_text.placement.text_alignment.vertical
            ),
        )
        content.append(
            f"BT /{font_name} {_pdf_number(font_size)} Tf "
            f"/CS0 cs {_pdf_color(placed_text.style.color)} scn "
            f"{_pdf_number(x)} {_pdf_number(y)} Td "
            f"({_escape_pdf_text(placed_text.text)}) Tj ET"
        )

    def _add_image_object(
        self,
        builder,
        raster_image: RasterImage,
        srgb_profile_id: int,
    ) -> int:
        image = self._dependencies.image.open(io.BytesIO(raster_image.image)).convert(
            "RGBA"
        )
        if image.size != (
            raster_image.pixel_size.width_px,
            raster_image.pixel_size.height_px,
        ):
            raise DocumentExportError(
                "Raster image bytes do not match declared pixel size"
            )
        smask_id = None
        if image.getextrema()[3] != (255, 255):
            smask_id = self._add_pillow_image_object(
                builder,
                image.getchannel("A"),
                color_space="/DeviceGray",
            )
        return self._add_pillow_image_object(
            builder,
            image.convert("RGB"),
            color_space=f"[/ICCBased {srgb_profile_id} 0 R]",
            smask_id=smask_id,
        )

    def _add_pillow_image_object(
        self,
        builder,
        image,
        color_space: str,
        smask_id: int | None = None,
    ) -> int:
        compressed = zlib.compress(image.tobytes())
        smask_entry = f"/SMask {smask_id} 0 R " if smask_id is not None else ""
        dictionary = (
            f"<< /Type /XObject /Subtype /Image /Width {image.width} "
            f"/Height {image.height} /ColorSpace {color_space} "
            f"/BitsPerComponent 8 /Filter /FlateDecode "
            f"{smask_entry}"
            f"/Length {len(compressed)} >>"
        ).encode("ascii")
        return builder.add_stream(compressed, dictionary=dictionary)

    def _add_flattened_pdf_x_page(
        self,
        builder,
        request: PdfExportRequest,
        pages_id: int,
        image_id: int,
    ) -> int:
        page_setup = request.document.page_setup
        trim_width = _distance_to_points(page_setup.trim_size.width)
        trim_height = _distance_to_points(page_setup.trim_size.height)
        bleed = page_setup.bleed
        bleed_left = _distance_to_points(bleed.left)
        bleed_right = _distance_to_points(bleed.right)
        bleed_top = _distance_to_points(bleed.top)
        bleed_bottom = _distance_to_points(bleed.bottom)
        media_width = trim_width + bleed_left + bleed_right
        media_height = trim_height + bleed_top + bleed_bottom
        content_id = builder.add_stream(
            (
                f"q {_pdf_number(trim_width)} 0 0 {_pdf_number(trim_height)} "
                f"{_pdf_number(bleed_left)} {_pdf_number(bleed_bottom)} "
                "cm /PageImage Do Q"
            ).encode("ascii")
        )
        page_id = builder.reserve_object()
        builder.replace_object(
            page_id,
            (
                f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 "
                f"{_pdf_number(media_width)} {_pdf_number(media_height)}] "
                f"/TrimBox [{_pdf_number(bleed_left)} {_pdf_number(bleed_bottom)} "
                f"{_pdf_number(bleed_left + trim_width)} "
                f"{_pdf_number(bleed_bottom + trim_height)}] "
                f"/BleedBox [0 0 {_pdf_number(media_width)} "
                f"{_pdf_number(media_height)}] "
                f"/Resources << /XObject << /PageImage {image_id} 0 R >> >> "
                f"/Contents {content_id} 0 R >>"
            ).encode("ascii"),
        )
        return page_id


class _PdfBuilder:
    def __init__(self) -> None:
        self._objects: list[bytes | None] = []

    def reserve_object(self) -> int:
        self._objects.append(None)
        return len(self._objects)

    def add_object(self, data: bytes) -> int:
        self._objects.append(data)
        return len(self._objects)

    def replace_object(self, object_id: int, data: bytes) -> None:
        self._objects[object_id - 1] = data

    def add_stream(self, data: bytes, dictionary: bytes | None = None) -> int:
        if dictionary is None:
            dictionary = f"<< /Length {len(data)} >>".encode("ascii")
        return self.add_object(dictionary + b"\nstream\n" + data + b"\nendstream")

    def build(self, catalog_id: int, info_id: int | None = None) -> bytes:
        output = bytearray(b"%PDF-1.4\n")
        offsets = [0]
        for index, obj in enumerate(self._objects, start=1):
            if obj is None:
                raise DocumentExportError("PDF object was reserved but not written")
            offsets.append(len(output))
            output.extend(f"{index} 0 obj\n".encode("ascii"))
            output.extend(obj)
            output.extend(b"\nendobj\n")
        xref_offset = len(output)
        output.extend(f"xref\n0 {len(self._objects) + 1}\n".encode("ascii"))
        output.extend(b"0000000000 65535 f \n")
        for offset in offsets[1:]:
            output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
        trailer_entries = f"/Size {len(self._objects) + 1} /Root {catalog_id} 0 R"
        if info_id is not None:
            trailer_entries += f" /Info {info_id} 0 R"
        identifier = hashlib.md5(bytes(output), usedforsecurity=False).hexdigest()
        trailer_entries += f" /ID [<{identifier}><{identifier}>]"
        output.extend(
            (
                f"trailer\n<< {trailer_entries} >>\nstartxref\n{xref_offset}\n%%EOF\n"
            ).encode("ascii")
        )
        return bytes(output)


def _page_resources(
    font_ids: dict[str, int],
    xobjects: dict[str, int],
    srgb_profile_id: int,
    extgstates: dict[str, int] | None = None,
) -> str:
    extgstates = extgstates or {}
    font_entries = " ".join(
        f"/{name} {object_id} 0 R" for name, object_id in font_ids.items()
    )
    xobject_entries = " ".join(
        f"/{name} {object_id} 0 R" for name, object_id in xobjects.items()
    )
    extgstate_entries = " ".join(
        f"/{name} {object_id} 0 R" for name, object_id in extgstates.items()
    )
    extgstate_resources = (
        f"/ExtGState << {extgstate_entries} >> " if extgstate_entries else ""
    )
    return (
        f"<< /Font << {font_entries} >> /XObject << {xobject_entries} >> "
        f"{extgstate_resources}"
        f"/ColorSpace << /CS0 [/ICCBased {srgb_profile_id} 0 R] >> >>"
    )


def _target_image_size_points(
    image: RasterImage,
    scaling: ImageScaling,
    box: tuple[decimal.Decimal, decimal.Decimal, decimal.Decimal, decimal.Decimal],
    request: PdfExportRequest,
) -> tuple[decimal.Decimal, decimal.Decimal]:
    return _target_image_size_points_for_document(
        image=image,
        scaling=scaling,
        box=box,
        document=request.document,
        raster_image_policy=request.raster_image_policy,
    )


def _box_to_points(
    box: PhysicalBox,
) -> tuple[decimal.Decimal, decimal.Decimal, decimal.Decimal, decimal.Decimal]:
    return (
        _distance_to_points(box.x),
        _distance_to_points(box.y),
        _distance_to_points(box.width),
        _distance_to_points(box.height),
    )


def _distance_to_points(value: Distance) -> decimal.Decimal:
    return _distance_to_mm(value) * decimal.Decimal("72") / decimal.Decimal("25.4")


def _aligned_point_coordinate(
    box_start: decimal.Decimal,
    box_size: decimal.Decimal,
    content_size: decimal.Decimal,
    factor: decimal.Decimal,
) -> decimal.Decimal:
    return box_start + (box_size - content_size) * factor


def _estimated_text_width_points(
    text: str,
    font_size: decimal.Decimal,
) -> decimal.Decimal:
    return font_size * decimal.Decimal("0.62") * decimal.Decimal(max(1, len(text)))


def _horizontal_text_alignment_factor(
    alignment: DocumentTextHorizontalAlignment,
) -> decimal.Decimal:
    if alignment == DocumentTextHorizontalAlignment.LEFT:
        return decimal.Decimal("0")
    if alignment == DocumentTextHorizontalAlignment.CENTER:
        return decimal.Decimal("0.5")
    if alignment == DocumentTextHorizontalAlignment.RIGHT:
        return decimal.Decimal("1")
    raise DocumentExportError(f"Unsupported text horizontal alignment {alignment}")


def _vertical_text_alignment_factor(
    alignment: DocumentTextVerticalAlignment,
) -> decimal.Decimal:
    if alignment == DocumentTextVerticalAlignment.TOP:
        return decimal.Decimal("0")
    if alignment == DocumentTextVerticalAlignment.MIDDLE:
        return decimal.Decimal("0.5")
    if alignment == DocumentTextVerticalAlignment.BOTTOM:
        return decimal.Decimal("1")
    raise DocumentExportError(f"Unsupported text vertical alignment {alignment}")


def _pdf_color(color: RgbaColor) -> str:
    return (
        f"{_pdf_number(decimal.Decimal(str(color.red)))} "
        f"{_pdf_number(decimal.Decimal(str(color.green)))} "
        f"{_pdf_number(decimal.Decimal(str(color.blue)))}"
    )


def _pdf_graphics_state_name(graphics_states: dict[float, str], alpha: float) -> str:
    if alpha not in graphics_states:
        graphics_states[alpha] = f"GS{len(graphics_states) + 1}"
    return graphics_states[alpha]


def _pdf_number(value: decimal.Decimal) -> str:
    return f"{value.quantize(decimal.Decimal('0.001'))}".rstrip("0").rstrip(".")


def _pdf_font_name(font) -> str:
    if isinstance(font, SystemFont):
        bold = font.weight.value == "bold"
        italic = font.slant.value in ("italic", "oblique")
        if bold and italic:
            return "F4"
        if bold:
            return "F2"
        if italic:
            return "F3"
    return "F1"


def _pdf_dash_pattern(style: BorderLineStyle, line_width: decimal.Decimal) -> str:
    if style == BorderLineStyle.SOLID:
        return "0 J [] 0 d"
    if style == BorderLineStyle.DOTTED:
        return f"1 J [{_pdf_number(line_width)} {_pdf_number(line_width * 2)}] 0 d"
    if style == BorderLineStyle.DASHED:
        return f"0 J [{_pdf_number(line_width * 4)} {_pdf_number(line_width * 2)}] 0 d"
    if style == BorderLineStyle.LONG_DASHED:
        return f"0 J [{_pdf_number(line_width * 8)} {_pdf_number(line_width * 3)}] 0 d"
    if style == BorderLineStyle.DASH_DOT:
        return (
            "0 J "
            f"[{_pdf_number(line_width * 4)} {_pdf_number(line_width * 2)} "
            f"{_pdf_number(line_width)} {_pdf_number(line_width * 2)}] 0 d"
        )
    if style == BorderLineStyle.DASH_DOT_DOT:
        return (
            "0 J "
            f"[{_pdf_number(line_width * 4)} {_pdf_number(line_width * 2)} "
            f"{_pdf_number(line_width)} {_pdf_number(line_width * 2)} "
            f"{_pdf_number(line_width)} {_pdf_number(line_width * 2)}] 0 d"
        )
    raise DocumentExportError(f"Unsupported border line style {style}")


def _escape_pdf_text(value: str) -> str:
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _srgb_profile_bytes() -> bytes:
    image_cms = importlib.import_module("PIL.ImageCms")
    return image_cms.ImageCmsProfile(image_cms.createProfile("sRGB")).tobytes()


def _validate_cmyk_icc_profile(profile_bytes: bytes) -> None:
    image_cms = importlib.import_module("PIL.ImageCms")
    try:
        profile = image_cms.getOpenProfile(io.BytesIO(profile_bytes))
    except Exception as exc:
        raise DocumentExportError(
            f"Could not open output-intent ICC profile: {exc}"
        ) from exc
    if profile.profile.xcolor_space.strip() != "CMYK":
        raise DocumentExportError("PDF/X-1a output-intent ICC profile must be CMYK")


def _convert_image_to_output_cmyk(image, output_intent: ResolvedPdfOutputIntent):
    if output_intent.icc_profile is None:
        return image.convert("CMYK")
    image_cms = importlib.import_module("PIL.ImageCms")
    try:
        source = image_cms.ImageCmsProfile(image_cms.createProfile("sRGB"))
        destination = image_cms.getOpenProfile(io.BytesIO(output_intent.icc_profile))
        return image_cms.profileToProfile(
            image,
            source,
            destination,
            outputMode="CMYK",
            renderingIntent=image_cms.Intent.RELATIVE_COLORIMETRIC,
            flags=image_cms.Flags.BLACKPOINTCOMPENSATION,
        )
    except Exception as exc:
        raise DocumentExportError(
            f"Could not convert document page to output-intent CMYK: {exc}"
        ) from exc


def _pdf_x_output_intent_dictionary(
    output_intent: ResolvedPdfOutputIntent,
    destination_profile_id: int | None,
) -> bytes:
    if output_intent.registered is not None:
        identifier = output_intent.registered
        extra = "/RegistryName (http://www.color.org)"
    else:
        identifier = _icc_profile_description(output_intent.icc_profile)
        extra = f"/DestOutputProfile {destination_profile_id} 0 R"
    return (
        f"<< /Type /OutputIntent /S /GTS_PDFX "
        f"/OutputConditionIdentifier ({_escape_pdf_text(identifier)}) "
        f"/Info ({_escape_pdf_text(identifier)}) {extra} >>"
    ).encode("latin-1")


def _icc_profile_description(profile_bytes: bytes) -> str:
    image_cms = importlib.import_module("PIL.ImageCms")
    profile = image_cms.getOpenProfile(io.BytesIO(profile_bytes))
    return image_cms.getProfileDescription(profile).strip() or "Custom CMYK profile"


def _pdf_x_info_dictionary() -> bytes:
    now = datetime.datetime.now(datetime.timezone.utc).strftime("D:%Y%m%d%H%M%SZ")
    return (
        "<< /Title (bricklib document) /Creator (bricklib) /Producer (bricklib) "
        f"/CreationDate ({now}) /ModDate ({now}) "
        "/GTS_PDFXVersion (PDF/X-1a:2003) "
        "/GTS_PDFXConformance (PDF/X-1a:2003) /Trapped /False >>"
    ).encode("ascii")


def _validate_generated_pdf_x_1a(document: bytes) -> None:
    required = (
        b"/GTS_PDFXVersion (PDF/X-1a:2003)",
        b"/GTS_PDFXConformance (PDF/X-1a:2003)",
        b"/OutputIntents [",
        b"/S /GTS_PDFX",
        b"/DeviceCMYK",
        b"/Trapped /False",
        b"/TrimBox",
        b"/BleedBox",
    )
    missing = [value.decode("ascii") for value in required if value not in document]
    forbidden = (b"/DeviceRGB", b"/SMask", b"/CA ", b"/ca ")
    present = [value.decode("ascii") for value in forbidden if value in document]
    if missing or present:
        details = []
        if missing:
            details.append("missing " + ", ".join(missing))
        if present:
            details.append("contains " + ", ".join(present))
        raise DocumentExportError(
            "Generated PDF/X-1a:2003 failed structural validation: "
            + "; ".join(details)
        )


@dataclasses.dataclass(frozen=True)
class DocxExportRequest:
    """
    Request to export a paged document to DOCX.
    """

    document: PagedDocument
    raster_image_policy: RasterImagePolicy = dataclasses.field(
        default_factory=RasterImagePolicy
    )


@dataclasses.dataclass(frozen=True)
class DocxExportResult:
    """
    DOCX export result.
    """

    document: bytes
    mime_type: str = _DOCX_MIME_TYPE


class DocxDocumentExporter:
    """
    Exports paged documents to editable DOCX image and text elements.
    """

    def __init__(self) -> None:
        self._dependencies = import_pillow_image_composer_dependencies()

    def export(self, request: DocxExportRequest) -> DocxExportResult:
        """
        Export the document to DOCX bytes.
        """
        package = _DocxPackageBuilder()
        body_parts = []
        relationship_index = 1
        media_index = 1
        for page_index, page in enumerate(request.document.pages, start=1):
            page_runs = []
            background = page.background or request.document.background
            if isinstance(background, ColorPageBackground):
                page_runs.append(_docx_background_shape_run(background.color, request))
            for placed_image in _sort_page_images(page.images):
                export_image = _exportable_placed_image(
                    self._dependencies,
                    placed_image,
                    request.document,
                    request.raster_image_policy,
                )
                relationship_id = f"rId{relationship_index}"
                relationship_index += 1
                image_doc_pr_id = media_index
                image_part = self._add_image_part(
                    package,
                    media_index,
                    export_image.image,
                )
                media_index += 1
                package.relationships.append(
                    _DocxRelationship(
                        id=relationship_id,
                        type=(
                            "http://schemas.openxmlformats.org/officeDocument/"
                            "2006/relationships/image"
                        ),
                        target=f"media/{image_part.filename}",
                    )
                )
                left_emu, top_emu, width_emu, height_emu = _image_frame_emu(
                    export_image,
                    request,
                )
                page_runs.append(
                    _docx_floating_image_run(
                        relationship_id,
                        image_doc_pr_id,
                        image_part.name,
                        left_emu,
                        top_emu,
                        width_emu,
                        height_emu,
                        export_image.border,
                    )
                )
            for tile_frame in page.tile_frames:
                page_runs.append(_docx_tile_frame_run(tile_frame))
            for text in page.texts:
                page_runs.append(_docx_text_box_run(text))
            body_parts.append(
                _docx_page_anchor_paragraph(
                    "".join(page_runs),
                    include_page_break=page_index < len(request.document.pages),
                )
            )

        body_parts.append(_docx_section_properties(request.document))
        package.document_xml = _docx_document_xml("".join(body_parts))
        return DocxExportResult(package.build())

    def export_to_file(
        self,
        request: DocxExportRequest,
        output_file: Path | str,
    ) -> DocxExportResult:
        """
        Export the document and write it to a DOCX file.
        """
        result = self.export(request)
        path = Path(output_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(result.document)
        return result

    def _add_image_part(
        self,
        package,
        media_index: int,
        raster_image: RasterImage,
    ):
        image = self._dependencies.image.open(io.BytesIO(raster_image.image))
        if image.size != (
            raster_image.pixel_size.width_px,
            raster_image.pixel_size.height_px,
        ):
            raise DocumentExportError(
                "Raster image bytes do not match declared pixel size"
            )
        if raster_image.mime_type == "image/jpeg":
            extension = "jpg"
            content_type = "image/jpeg"
            data = raster_image.image
        else:
            extension = "png"
            content_type = "image/png"
            output = io.BytesIO()
            image.convert("RGBA").save(output, format="PNG")
            data = output.getvalue()
        filename = f"image{media_index}.{extension}"
        part = _DocxImagePart(
            filename=filename,
            name=f"Picture {media_index}",
            content_type=content_type,
            data=data,
        )
        package.images.append(part)
        return part


@dataclasses.dataclass
class _DocxRelationship:
    id: str
    type: str
    target: str


@dataclasses.dataclass
class _DocxImagePart:
    filename: str
    name: str
    content_type: str
    data: bytes


@dataclasses.dataclass
class _DocxPackageBuilder:
    document_xml: str = ""
    relationships: list[_DocxRelationship] = dataclasses.field(default_factory=list)
    images: list[_DocxImagePart] = dataclasses.field(default_factory=list)

    def build(self) -> bytes:
        output = io.BytesIO()
        with ZipFile(output, "w", ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", self._content_types_xml())
            archive.writestr("_rels/.rels", _docx_root_relationships_xml())
            archive.writestr("word/document.xml", self.document_xml)
            archive.writestr("word/_rels/document.xml.rels", self._relationships_xml())
            for image in self.images:
                archive.writestr(f"word/media/{image.filename}", image.data)
        return output.getvalue()

    def _content_types_xml(self) -> str:
        overrides = [
            (
                '<Override PartName="/word/document.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.'
                'wordprocessingml.document.main+xml"/>'
            )
        ]
        seen_content_types = set()
        for image in self.images:
            if image.content_type in seen_content_types:
                continue
            seen_content_types.add(image.content_type)
            extension = image.filename.rsplit(".", 1)[1]
            overrides.append(
                f'<Default Extension="{extension}" ContentType="{image.content_type}"/>'
            )
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.'
            'openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            + "".join(overrides)
            + "</Types>"
        )

    def _relationships_xml(self) -> str:
        relationships = "".join(
            f'<Relationship Id="{relationship.id}" '
            f'Type="{relationship.type}" Target="{relationship.target}"/>'
            for relationship in self.relationships
        )
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + relationships
            + "</Relationships>"
        )


def _docx_root_relationships_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/'
        'relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )


def _docx_document_xml(body: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/'
        'wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/'
        'wordprocessingDrawing" '
        'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture" '
        'xmlns:v="urn:schemas-microsoft-com:vml">'
        f"<w:body>{body}</w:body></w:document>"
    )


def _docx_page_anchor_paragraph(runs: str, *, include_page_break: bool) -> str:
    break_run = '<w:r><w:br w:type="page"/></w:r>' if include_page_break else ""
    if not runs:
        runs = "<w:r/>"
    return (
        "<w:p>"
        "<w:pPr>"
        '<w:spacing w:before="0" w:after="0" w:line="1" w:lineRule="exact"/>'
        "</w:pPr>"
        f"{runs}{break_run}"
        "</w:p>"
    )


def _docx_text_box_run(placed_text) -> str:
    box = _box_to_points(placed_text.placement.box)
    left = _decimal_css(box[0])
    top = _decimal_css(box[1])
    width = _decimal_css(box[2])
    height = _decimal_css(box[3])
    font_size = placed_text.style.font_size_pt
    font_family = _docx_font_family(placed_text.style.font)
    font_css = _escape_xml(font_family)
    paragraph_alignment = _docx_text_alignment(
        placed_text.placement.text_alignment.horizontal
    )
    vertical_alignment = _docx_vertical_text_alignment(
        placed_text.placement.text_alignment.vertical
    )
    run_properties = (
        f'<w:rPr><w:rFonts w:ascii="{font_css}" w:hAnsi="{font_css}"/>'
        f'<w:color w:val="{_docx_color(placed_text.style.color)}"/>'
        f'<w:sz w:val="{int((font_size * decimal.Decimal("2")).to_integral_value())}"/>'
        f"{_docx_bold(placed_text.style.font)}"
        f"{_docx_italic(placed_text.style.font)}"
        "</w:rPr>"
    )
    return (
        "<w:r><w:pict>"
        '<v:shape type="#_x0000_t202" filled="f" stroked="f" '
        f'style="position:absolute;margin-left:{left}pt;margin-top:{top}pt;'
        f"width:{width}pt;height:{height}pt;z-index:251659264;"
        "mso-position-horizontal-relative:page;"
        'mso-position-vertical-relative:page">'
        f'<v:textbox inset="0,0,0,0" style="v-text-anchor:{vertical_alignment}">'
        "<w:txbxContent>"
        f'<w:p><w:pPr><w:jc w:val="{paragraph_alignment}"/></w:pPr>'
        f"<w:r>{run_properties}<w:t>{_escape_xml(placed_text.text)}</w:t>"
        "</w:r></w:p>"
        "</w:txbxContent></v:textbox></v:shape>"
        "</w:pict></w:r>"
    )


def _docx_background_shape_run(
    color: RgbaColor,
    request: DocxExportRequest,
) -> str:
    page_size = request.document.page_setup.trim_size
    width = _decimal_css(_distance_to_points(page_size.width))
    height = _decimal_css(_distance_to_points(page_size.height))
    return (
        "<w:r><w:pict>"
        '<v:rect filled="t" stroked="f" '
        f'fillcolor="#{_docx_color(color)}" '
        'style="position:absolute;margin-left:0pt;margin-top:0pt;'
        f"width:{width}pt;height:{height}pt;z-index:-251659264;"
        "mso-position-horizontal-relative:page;"
        'mso-position-vertical-relative:page"/>'
        "</w:pict></w:r>"
    )


def _docx_tile_frame_run(tile_frame) -> str:
    box = _box_to_points(tile_frame.box)
    left = _decimal_css(box[0])
    top = _decimal_css(box[1])
    width = _decimal_css(box[2])
    height = _decimal_css(box[3])
    style = tile_frame.style
    fill = 'filled="f"'
    if style.border is None:
        stroke = 'stroked="f"'
        stroke_child = ""
    else:
        stroke_weight = _decimal_css(_distance_to_points(style.border.width))
        stroke = (
            f'stroked="t" strokecolor="#{_docx_color(style.border.color)}" '
            f'strokeweight="{stroke_weight}pt"'
        )
        stroke_child = _docx_vml_stroke_opacity(style.border.color)
    return (
        "<w:r><w:pict>"
        f"<v:rect {fill} {stroke} "
        f'style="position:absolute;margin-left:{left}pt;margin-top:{top}pt;'
        f"width:{width}pt;height:{height}pt;z-index:251658240;"
        "mso-position-horizontal-relative:page;"
        f'mso-position-vertical-relative:page">{stroke_child}</v:rect>'
        "</w:pict></w:r>"
    )


def _docx_floating_image_run(
    relationship_id: str,
    doc_pr_id: int,
    name: str,
    left_emu: int,
    top_emu: int,
    width_emu: int,
    height_emu: int,
    border,
) -> str:
    border_xml = _docx_picture_border(border)
    return (
        "<w:r><w:drawing>"
        '<wp:anchor distT="0" distB="0" distL="0" distR="0" '
        'simplePos="0" relativeHeight="251658240" behindDoc="0" '
        'locked="0" layoutInCell="1" allowOverlap="1">'
        '<wp:simplePos x="0" y="0"/>'
        '<wp:positionH relativeFrom="page">'
        f"<wp:posOffset>{left_emu}</wp:posOffset>"
        "</wp:positionH>"
        '<wp:positionV relativeFrom="page">'
        f"<wp:posOffset>{top_emu}</wp:posOffset>"
        "</wp:positionV>"
        f'<wp:extent cx="{width_emu}" cy="{height_emu}"/>'
        '<wp:effectExtent l="0" t="0" r="0" b="0"/>'
        "<wp:wrapNone/>"
        f'<wp:docPr id="{doc_pr_id}" name="'
        f'{_escape_xml(name)}"/>'
        '<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/>'
        "</wp:cNvGraphicFramePr>"
        '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        '<pic:pic><pic:nvPicPr><pic:cNvPr id="0" name="'
        f'{_escape_xml(name)}"/>'
        "<pic:cNvPicPr/></pic:nvPicPr><pic:blipFill>"
        f'<a:blip r:embed="{relationship_id}"/>'
        "<a:stretch><a:fillRect/></a:stretch></pic:blipFill>"
        '<pic:spPr><a:xfrm><a:off x="0" y="0"/>'
        f'<a:ext cx="{width_emu}" cy="{height_emu}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
        f"{border_xml}"
        "</pic:spPr>"
        "</pic:pic></a:graphicData></a:graphic></wp:anchor>"
        "</w:drawing></w:r>"
    )


def _docx_section_properties(document: PagedDocument) -> str:
    setup = document.page_setup
    margins = setup.margins_for_page(1)
    return (
        "<w:sectPr>"
        f'<w:pgSz w:w="{_distance_to_twips(setup.trim_size.width)}" '
        f'w:h="{_distance_to_twips(setup.trim_size.height)}"/>'
        f'<w:pgMar w:top="{_distance_to_twips(margins.top)}" '
        f'w:right="{_distance_to_twips(margins.right)}" '
        f'w:bottom="{_distance_to_twips(margins.bottom)}" '
        f'w:left="{_distance_to_twips(margins.left)}" '
        'w:header="0" w:footer="0" w:gutter="0"/>'
        "</w:sectPr>"
    )


def _image_frame_emu(
    placed_image,
    request: DocxExportRequest,
) -> tuple[int, int, int, int]:
    box_points = _box_to_points(placed_image.box)
    width_points, height_points = _target_image_size_points_for_document(
        image=placed_image.image,
        scaling=placed_image.scaling,
        box=box_points,
        document=request.document,
        raster_image_policy=request.raster_image_policy,
    )
    left_points = box_points[0] + (box_points[2] - width_points) / decimal.Decimal("2")
    top_points = box_points[1] + (box_points[3] - height_points) / decimal.Decimal("2")
    return (
        _points_to_emu(left_points),
        _points_to_emu(top_points),
        _points_to_emu(width_points),
        _points_to_emu(height_points),
    )


def _target_image_size_points_for_document(
    image: RasterImage,
    scaling: ImageScaling,
    box: tuple[decimal.Decimal, decimal.Decimal, decimal.Decimal, decimal.Decimal],
    document: PagedDocument,
    raster_image_policy: RasterImagePolicy,
) -> tuple[decimal.Decimal, decimal.Decimal]:
    if scaling.mode == ImageScalingMode.FIT:
        image_ratio = decimal.Decimal(image.pixel_size.width_px) / decimal.Decimal(
            image.pixel_size.height_px
        )
        box_ratio = box[2] / box[3]
        if image_ratio > box_ratio:
            return box[2], box[2] / image_ratio
        return box[3] * image_ratio, box[3]
    if scaling.mode == ImageScalingMode.ACTUAL_SIZE:
        pixel_size = _actual_size(
            image,
            PageImageExportRequest(
                document=document,
                raster_image_policy=raster_image_policy,
            ),
        )
        return (
            decimal.Decimal(pixel_size[0])
            * decimal.Decimal("72")
            / decimal.Decimal(document.page_setup.resolution.dpi),
            decimal.Decimal(pixel_size[1])
            * decimal.Decimal("72")
            / decimal.Decimal(document.page_setup.resolution.dpi),
        )
    raise DocumentExportError(f"Unsupported image scaling mode {scaling.mode}")


def _sort_page_images(images) -> tuple:
    return tuple(
        sorted(
            images,
            key=lambda image: (
                _distance_to_mm(image.box.y),
                _distance_to_mm(image.box.x),
            ),
        )
    )


def _distance_to_twips(value: Distance) -> int:
    return int((_distance_to_points(value) * decimal.Decimal("20")).to_integral_value())


def _points_to_emu(value: decimal.Decimal) -> int:
    return int((value * decimal.Decimal("12700")).to_integral_value())


def _docx_color(color: RgbaColor) -> str:
    return (
        f"{_channel_to_byte(color.red):02X}"
        f"{_channel_to_byte(color.green):02X}"
        f"{_channel_to_byte(color.blue):02X}"
    )


def _docx_alpha(color: RgbaColor) -> str:
    return str(
        int(
            (
                decimal.Decimal(str(color.alpha)) * decimal.Decimal("100000")
            ).to_integral_value()
        )
    )


def _docx_vml_stroke_opacity(color: RgbaColor) -> str:
    if color.alpha >= 1.0:
        return ""
    opacity = decimal.Decimal(str(color.alpha)) * decimal.Decimal("100")
    return f'<v:stroke opacity="{_pdf_number(opacity)}%"/>'


def _docx_picture_border(border) -> str:
    if border is None:
        return ""
    width = _points_to_emu(_distance_to_points(border.width))
    alpha = (
        f'<a:alpha val="{_docx_alpha(border.color)}"/>'
        if border.color.alpha < 1.0
        else ""
    )
    return (
        f'<a:ln w="{width}">'
        "<a:solidFill>"
        f'<a:srgbClr val="{_docx_color(border.color)}">{alpha}</a:srgbClr>'
        "</a:solidFill>"
        f'<a:prstDash val="{_docx_dash_style(border.style)}"/>'
        "</a:ln>"
    )


def _docx_dash_style(style: BorderLineStyle) -> str:
    if style == BorderLineStyle.SOLID:
        return "solid"
    if style == BorderLineStyle.DOTTED:
        return "dot"
    if style == BorderLineStyle.DASHED:
        return "dash"
    if style == BorderLineStyle.LONG_DASHED:
        return "lgDash"
    if style == BorderLineStyle.DASH_DOT:
        return "dashDot"
    if style == BorderLineStyle.DASH_DOT_DOT:
        return "lgDashDotDot"
    raise DocumentExportError(f"Unsupported border line style {style}")


def _decimal_css(value: decimal.Decimal) -> str:
    return format(value.quantize(decimal.Decimal("0.001")), "f")


def _docx_font_family(font) -> str:
    if isinstance(font, SystemFont):
        return font.family
    if isinstance(font, FontFile):
        return Path(font.path).stem
    return "Calibri"


def _docx_bold(font) -> str:
    if isinstance(font, SystemFont) and font.weight.value == "bold":
        return "<w:b/>"
    return ""


def _docx_italic(font) -> str:
    if isinstance(font, SystemFont) and font.slant.value in ("italic", "oblique"):
        return "<w:i/>"
    return ""


def _docx_text_alignment(alignment: DocumentTextHorizontalAlignment) -> str:
    if alignment == DocumentTextHorizontalAlignment.LEFT:
        return "left"
    if alignment == DocumentTextHorizontalAlignment.CENTER:
        return "center"
    if alignment == DocumentTextHorizontalAlignment.RIGHT:
        return "right"
    raise DocumentExportError(f"Unsupported text horizontal alignment {alignment}")


def _docx_vertical_text_alignment(alignment: DocumentTextVerticalAlignment) -> str:
    if alignment == DocumentTextVerticalAlignment.TOP:
        return "top"
    if alignment == DocumentTextVerticalAlignment.MIDDLE:
        return "middle"
    if alignment == DocumentTextVerticalAlignment.BOTTOM:
        return "bottom"
    raise DocumentExportError(f"Unsupported text vertical alignment {alignment}")


def _escape_xml(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
