from __future__ import annotations

import dataclasses
import decimal
import io
import zlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from bricklib.documents.errors import DocumentExportError
from bricklib.documents.layout import ImageScaling, ImageScalingMode
from bricklib.documents.model import (
    ColorPageBackground,
    ImagePageBackground,
    MissingPhysicalSizeMode,
    PagedDocument,
    PhysicalBox,
    RasterImagePolicy,
)
from bricklib.geometry.primitives.quantity import Distance, DistanceUnit
from bricklib.rendering.composition.model import RasterImage
from bricklib.rendering.composition.pillow import (
    import_pillow_image_composer_dependencies,
)
from bricklib.rendering.material import Color
from bricklib.rendering.output import ImageSize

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
        for placed_image in page.images:
            self._draw_image(canvas, placed_image, request)
        draw = self._dependencies.image_draw.Draw(canvas)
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

    def _draw_text(self, draw, placed_text, dpi: int) -> None:
        font = self._dependencies.image_font.load_default(
            size=placed_text.style.font_size_px
        )
        box_px = _box_to_pixels(placed_text.placement.box, dpi)
        text_bounds = draw.textbbox((0, 0), placed_text.text, font=font)
        text_width = text_bounds[2] - text_bounds[0]
        text_height = text_bounds[3] - text_bounds[1]
        x = box_px[0] + (box_px[2] - text_width) // 2
        y = box_px[1] + (box_px[3] - text_height) // 2
        draw.text(
            (x - text_bounds[0], y - text_bounds[1]),
            placed_text.text,
            fill=_color_to_rgba(placed_text.style.color),
            font=font,
        )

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


def _background_color(background) -> Color:
    if isinstance(background, ColorPageBackground):
        return background.color
    return Color(1.0, 1.0, 1.0)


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


def _distance_to_mm(value: Distance) -> decimal.Decimal:
    if value.unit == DistanceUnit.MILLIMETERS:
        return value.value
    if value.unit == DistanceUnit.METERS:
        return value.value * decimal.Decimal("1000")
    raise DocumentExportError(f"Unsupported document distance unit {value.unit.name}")


def _color_to_rgba(color: Color) -> tuple[int, int, int, int]:
    return (
        _channel_to_byte(color.red),
        _channel_to_byte(color.green),
        _channel_to_byte(color.blue),
        255,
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


@dataclasses.dataclass(frozen=True)
class PdfExportRequest:
    """
    Request to export a paged document to native PDF primitives.
    """

    document: PagedDocument
    raster_image_policy: RasterImagePolicy = dataclasses.field(
        default_factory=RasterImagePolicy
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
        builder = _PdfBuilder()
        font_id = builder.add_object(
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
        )
        pages_id = builder.reserve_object()
        page_ids = []
        for page in request.document.pages:
            page_ids.append(self._add_page(builder, request, page, font_id, pages_id))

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
        font_id: int,
        pages_id: int,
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
            xobjects[name] = self._add_image_object(builder, background.image)
            content.append(
                f"q {_pdf_number(trim_width)} 0 0 {_pdf_number(trim_height)} "
                f"{_pdf_number(bleed_left)} {_pdf_number(bleed_bottom)} cm "
                f"/{name} Do Q"
            )
        for image_index, placed_image in enumerate(page.images, start=1):
            name = f"Im{image_index}"
            xobjects[name] = self._add_image_object(builder, placed_image.image)
            self._append_image(
                content,
                name,
                placed_image,
                request,
                bleed_left,
                bleed_bottom,
            )
        for text in page.texts:
            self._append_text(content, text, bleed_left, bleed_bottom, trim_height)

        content_stream = "\n".join(content).encode("latin-1")
        content_id = builder.add_stream(content_stream)
        resources = _page_resources(font_id, xobjects)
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
            f"q {_pdf_color(color)} rg "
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

    def _append_text(
        self,
        content: list[str],
        placed_text,
        offset_x: decimal.Decimal,
        offset_y: decimal.Decimal,
        trim_height: decimal.Decimal,
    ) -> None:
        box = _box_to_points(placed_text.placement.box)
        font_size = decimal.Decimal(placed_text.style.font_size_px)
        x = offset_x + box[0] + box[2] / decimal.Decimal("2")
        y = (
            offset_y
            + trim_height
            - _distance_to_points(placed_text.placement.box.y)
            - box[3] / decimal.Decimal("2")
        )
        content.append(
            f"BT /F1 {_pdf_number(font_size)} Tf "
            f"{_pdf_color(placed_text.style.color)} rg "
            f"{_pdf_number(x)} {_pdf_number(y)} Td "
            f"({_escape_pdf_text(placed_text.text)}) Tj ET"
        )

    def _add_image_object(self, builder, raster_image: RasterImage) -> int:
        image = self._dependencies.image.open(io.BytesIO(raster_image.image)).convert(
            "RGB"
        )
        if image.size != (
            raster_image.pixel_size.width_px,
            raster_image.pixel_size.height_px,
        ):
            raise DocumentExportError(
                "Raster image bytes do not match declared pixel size"
            )
        compressed = zlib.compress(image.tobytes())
        dictionary = (
            f"<< /Type /XObject /Subtype /Image /Width {image.width} "
            f"/Height {image.height} /ColorSpace /DeviceRGB "
            f"/BitsPerComponent 8 /Filter /FlateDecode "
            f"/Length {len(compressed)} >>"
        ).encode("ascii")
        return builder.add_stream(compressed, dictionary=dictionary)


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

    def build(self, catalog_id: int) -> bytes:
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
        output.extend(
            (
                f"trailer\n<< /Size {len(self._objects) + 1} "
                f"/Root {catalog_id} 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n"
            ).encode("ascii")
        )
        return bytes(output)


def _page_resources(font_id: int, xobjects: dict[str, int]) -> str:
    xobject_entries = " ".join(
        f"/{name} {object_id} 0 R" for name, object_id in xobjects.items()
    )
    return f"<< /Font << /F1 {font_id} 0 R >> /XObject << {xobject_entries} >> >>"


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


def _pdf_color(color: Color) -> str:
    return (
        f"{_pdf_number(decimal.Decimal(str(color.red)))} "
        f"{_pdf_number(decimal.Decimal(str(color.green)))} "
        f"{_pdf_number(decimal.Decimal(str(color.blue)))}"
    )


def _pdf_number(value: decimal.Decimal) -> str:
    return f"{value.quantize(decimal.Decimal('0.001'))}".rstrip("0").rstrip(".")


def _escape_pdf_text(value: str) -> str:
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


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
        for page_index, page in enumerate(request.document.pages):
            if page_index > 0:
                body_parts.append(_docx_page_break())
            background = page.background or request.document.background
            if isinstance(background, ColorPageBackground):
                body_parts.append(_docx_shading_paragraph(background.color))
            for placed_image in _sort_page_images(page.images):
                relationship_id = f"rId{relationship_index}"
                relationship_index += 1
                image_part = self._add_image_part(
                    package,
                    media_index,
                    placed_image.image,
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
                width_emu, height_emu = _target_image_size_emu(
                    placed_image.image,
                    placed_image.scaling,
                    placed_image.box,
                    request,
                )
                body_parts.append(
                    _docx_image_paragraph(
                        relationship_id,
                        image_part.name,
                        width_emu,
                        height_emu,
                    )
                )
            for text in page.texts:
                body_parts.append(_docx_text_paragraph(text.text, text.style))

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
        'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        f"<w:body>{body}</w:body></w:document>"
    )


def _docx_page_break() -> str:
    return '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'


def _docx_text_paragraph(text: str, style) -> str:
    return (
        '<w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r>'
        f'<w:rPr><w:color w:val="{_docx_color(style.color)}"/>'
        f'<w:sz w:val="{int(style.font_size_px * 2)}"/></w:rPr>'
        f"<w:t>{_escape_xml(text)}</w:t></w:r></w:p>"
    )


def _docx_shading_paragraph(color: Color) -> str:
    return f'<w:p><w:pPr><w:shd w:fill="{_docx_color(color)}"/></w:pPr></w:p>'


def _docx_image_paragraph(
    relationship_id: str,
    name: str,
    width_emu: int,
    height_emu: int,
) -> str:
    return (
        '<w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:drawing>'
        f'<wp:inline><wp:extent cx="{width_emu}" cy="{height_emu}"/>'
        '<wp:docPr id="1" name="'
        f'{_escape_xml(name)}"/>'
        '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        '<pic:pic><pic:nvPicPr><pic:cNvPr id="0" name="'
        f'{_escape_xml(name)}"/>'
        "<pic:cNvPicPr/></pic:nvPicPr><pic:blipFill>"
        f'<a:blip r:embed="{relationship_id}"/>'
        "<a:stretch><a:fillRect/></a:stretch></pic:blipFill>"
        '<pic:spPr><a:xfrm><a:off x="0" y="0"/>'
        f'<a:ext cx="{width_emu}" cy="{height_emu}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
        "</pic:pic></a:graphicData></a:graphic></wp:inline>"
        "</w:drawing></w:r></w:p>"
    )


def _docx_section_properties(document: PagedDocument) -> str:
    setup = document.page_setup
    margins = setup.margins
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


def _target_image_size_emu(
    image: RasterImage,
    scaling: ImageScaling,
    box: PhysicalBox,
    request: DocxExportRequest,
) -> tuple[int, int]:
    box_points = _box_to_points(box)
    width_points, height_points = _target_image_size_points_for_document(
        image=image,
        scaling=scaling,
        box=box_points,
        document=request.document,
        raster_image_policy=request.raster_image_policy,
    )
    return _points_to_emu(width_points), _points_to_emu(height_points)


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


def _docx_color(color: Color) -> str:
    return (
        f"{_channel_to_byte(color.red):02X}"
        f"{_channel_to_byte(color.green):02X}"
        f"{_channel_to_byte(color.blue):02X}"
    )


def _escape_xml(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
