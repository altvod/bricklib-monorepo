from __future__ import annotations

import dataclasses
import decimal
import io
from pathlib import Path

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
