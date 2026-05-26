from __future__ import annotations

import dataclasses
import importlib
import io
from typing import Any

from bricklib.rendering.composition.composer import ImageComposer
from bricklib.rendering.composition.model import (
    BottomLeftImageAnchor,
    BottomLeftTextAnchor,
    BottomRightImageAnchor,
    BottomRightTextAnchor,
    CanvasSpec,
    CenterImageAnchor,
    CenterTextAnchor,
    CollageLayout,
    GridCollageLayout,
    HorizontalCollageLayout,
    ImageAnnotation,
    ImageCollageRequest,
    ImageCompositionRequest,
    ImageCompositionResult,
    ImageLayer,
    ImagePlacement,
    ImageTile,
    RasterImage,
    TextAnnotation,
    TextPlacement,
    TextStyle,
    TopLeftImageAnchor,
    TopLeftTextAnchor,
    TopRightImageAnchor,
    TopRightTextAnchor,
    VerticalCollageLayout,
)
from bricklib.rendering.errors import MissingRenderDependencyError, RenderingError
from bricklib.rendering.material import Color
from bricklib.rendering.output import ImageSize

_PNG_MIME_TYPE = "image/png"


class ImageCompositionError(RenderingError):
    """
    Raised when an image composition request cannot be completed.
    """


@dataclasses.dataclass(frozen=True)
class PillowImageComposerDependencies:
    """
    Lazily imported Pillow modules used by the image composer.
    """

    image: Any
    image_draw: Any
    image_font: Any


class PillowImageComposer(ImageComposer):
    """
    Pillow-backed image composer.
    """

    def __init__(
        self,
        dependencies: PillowImageComposerDependencies | None = None,
    ) -> None:
        self._dependencies = dependencies or import_pillow_image_composer_dependencies()

    def compose(
        self,
        request: ImageCompositionRequest,
    ) -> ImageCompositionResult:
        """
        Compose image layers and annotations on a canvas.
        """
        canvas_image = self._dependencies.image.new(
            "RGBA",
            (request.canvas.size.width_px, request.canvas.size.height_px),
            _color_to_rgba(request.canvas.background),
        )
        for layer in request.layers:
            self._draw_layer(canvas_image, layer)

        draw = self._dependencies.image_draw.Draw(canvas_image)
        for annotation in request.annotations:
            self._draw_annotation(draw, canvas_image.size, annotation)

        return ImageCompositionResult(
            image=_encode_png(canvas_image),
            mime_type=_PNG_MIME_TYPE,
            pixel_size=request.canvas.size,
            physical_size=request.canvas.physical_size,
            resolution=request.canvas.resolution,
        )

    def compose_collage(
        self,
        request: ImageCollageRequest,
    ) -> ImageCompositionResult:
        """
        Compose image tiles into a collage.
        """
        tile_positions, canvas_size = _layout_tiles(request.tiles, request.layout)
        canvas = CanvasSpec(
            size=ImageSize(
                width_px=(
                    request.padding.left_px
                    + canvas_size.width_px
                    + request.padding.right_px
                ),
                height_px=(
                    request.padding.top_px
                    + canvas_size.height_px
                    + request.padding.bottom_px
                ),
            ),
            background=request.background,
            physical_size=request.physical_size,
            resolution=request.resolution,
        )
        layers = []
        annotations = []
        for tile, position in zip(request.tiles, tile_positions, strict=True):
            tile_x = request.padding.left_px + position.x_px
            tile_y = request.padding.top_px + position.y_px
            layers.append(
                ImageLayer(
                    image=tile.image,
                    placement=ImagePlacement(
                        anchor=TopLeftImageAnchor(),
                        offset_x_px=tile_x,
                        offset_y_px=tile_y,
                    ),
                )
            )
            if tile.label is not None:
                annotations.append(
                    self._make_tile_label_annotation(
                        tile,
                        request.tile_label_style,
                        tile_x,
                        tile_y,
                    )
                )

        return self.compose(
            ImageCompositionRequest(
                canvas=canvas,
                layers=tuple(layers),
                annotations=tuple(annotations),
            )
        )

    def _draw_layer(self, canvas_image, layer: ImageLayer) -> None:
        layer_image = self._load_layer_image(layer.image)
        if layer.opacity < 1.0:
            layer_image = _apply_opacity(layer_image, layer.opacity)

        x_px, y_px = _resolve_image_position(
            container_origin=(0, 0),
            container_size=canvas_image.size,
            image_size=layer_image.size,
            placement=layer.placement,
        )
        canvas_image.paste(layer_image, (x_px, y_px), layer_image)

    def _load_layer_image(self, raster_image: RasterImage):
        image = self._dependencies.image.open(io.BytesIO(raster_image.image)).convert(
            "RGBA"
        )
        if image.size != (
            raster_image.pixel_size.width_px,
            raster_image.pixel_size.height_px,
        ):
            raise ImageCompositionError(
                "Raster image bytes do not match declared pixel size"
            )

        return image

    def _draw_annotation(
        self,
        draw,
        canvas_size: tuple[int, int],
        annotation: ImageAnnotation,
    ) -> None:
        if isinstance(annotation, TextAnnotation):
            self._draw_text_annotation(draw, canvas_size, annotation)
            return

        raise ImageCompositionError(
            f"Unsupported image annotation {type(annotation).__name__}"
        )

    def _draw_text_annotation(
        self,
        draw,
        canvas_size: tuple[int, int],
        annotation: TextAnnotation,
    ) -> None:
        font = self._load_font(annotation.style)
        text_bounds = draw.textbbox((0, 0), annotation.text, font=font)
        text_size = (
            text_bounds[2] - text_bounds[0],
            text_bounds[3] - text_bounds[1],
        )
        x_px, y_px = _resolve_text_position(
            container_origin=(0, 0),
            container_size=canvas_size,
            text_size=text_size,
            placement=annotation.placement,
        )
        draw.text(
            (x_px - text_bounds[0], y_px - text_bounds[1]),
            annotation.text,
            fill=_color_to_rgba(annotation.style.color),
            font=font,
        )

    def _load_font(self, style: TextStyle):
        if style.font_filename is not None:
            return self._dependencies.image_font.truetype(
                style.font_filename,
                style.font_size_px,
            )

        try:
            return self._dependencies.image_font.load_default(size=style.font_size_px)
        except TypeError:
            return self._dependencies.image_font.load_default()

    def _make_tile_label_annotation(
        self,
        tile: ImageTile,
        style: TextStyle,
        tile_x: int,
        tile_y: int,
    ) -> TextAnnotation:
        font = self._load_font(style)
        probe = self._dependencies.image.new("RGBA", (1, 1))
        draw = self._dependencies.image_draw.Draw(probe)
        label = tile.label or ""
        text_bounds = draw.textbbox((0, 0), label, font=font)
        text_size = (
            text_bounds[2] - text_bounds[0],
            text_bounds[3] - text_bounds[1],
        )
        label_x, label_y = _resolve_text_position(
            container_origin=(tile_x, tile_y),
            container_size=(
                tile.image.pixel_size.width_px,
                tile.image.pixel_size.height_px,
            ),
            text_size=text_size,
            placement=tile.label_placement,
        )
        return TextAnnotation(
            text=label,
            placement=TextPlacement(
                anchor=TopLeftTextAnchor(),
                offset_x_px=label_x,
                offset_y_px=label_y,
            ),
            style=style,
        )


@dataclasses.dataclass(frozen=True)
class _Point:
    x_px: int
    y_px: int


def import_pillow_image_composer_dependencies() -> PillowImageComposerDependencies:
    """
    Import optional Pillow dependencies for image composition.
    """
    try:
        pillow_image = importlib.import_module("PIL.Image")
        pillow_image_draw = importlib.import_module("PIL.ImageDraw")
        pillow_image_font = importlib.import_module("PIL.ImageFont")
    except ImportError as exc:
        raise MissingRenderDependencyError(
            "The Pillow image composer requires the 'rendering' extra: Pillow."
        ) from exc

    return PillowImageComposerDependencies(
        image=pillow_image,
        image_draw=pillow_image_draw,
        image_font=pillow_image_font,
    )


def _encode_png(image) -> bytes:
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def _apply_opacity(image, opacity: float):
    alpha = image.getchannel("A")
    alpha = alpha.point(lambda value: int(value * opacity))
    image = image.copy()
    image.putalpha(alpha)
    return image


def _resolve_image_position(
    container_origin: tuple[int, int],
    container_size: tuple[int, int],
    image_size: tuple[int, int],
    placement: ImagePlacement,
) -> tuple[int, int]:
    return _resolve_position(
        container_origin=container_origin,
        container_size=container_size,
        object_size=image_size,
        anchor=placement.anchor,
        offset_x_px=placement.offset_x_px,
        offset_y_px=placement.offset_y_px,
    )


def _resolve_text_position(
    container_origin: tuple[int, int],
    container_size: tuple[int, int],
    text_size: tuple[int, int],
    placement: TextPlacement,
) -> tuple[int, int]:
    return _resolve_position(
        container_origin=container_origin,
        container_size=container_size,
        object_size=text_size,
        anchor=placement.anchor,
        offset_x_px=placement.offset_x_px,
        offset_y_px=placement.offset_y_px,
    )


def _resolve_position(
    container_origin: tuple[int, int],
    container_size: tuple[int, int],
    object_size: tuple[int, int],
    anchor,
    offset_x_px: int,
    offset_y_px: int,
) -> tuple[int, int]:
    origin_x, origin_y = container_origin
    container_width, container_height = container_size
    object_width, object_height = object_size

    if isinstance(anchor, TopLeftImageAnchor | TopLeftTextAnchor):
        x_px = origin_x
        y_px = origin_y
    elif isinstance(anchor, TopRightImageAnchor | TopRightTextAnchor):
        x_px = origin_x + container_width - object_width
        y_px = origin_y
    elif isinstance(anchor, BottomLeftImageAnchor | BottomLeftTextAnchor):
        x_px = origin_x
        y_px = origin_y + container_height - object_height
    elif isinstance(anchor, BottomRightImageAnchor | BottomRightTextAnchor):
        x_px = origin_x + container_width - object_width
        y_px = origin_y + container_height - object_height
    elif isinstance(anchor, CenterImageAnchor | CenterTextAnchor):
        x_px = origin_x + (container_width - object_width) // 2
        y_px = origin_y + (container_height - object_height) // 2
    else:
        raise ImageCompositionError(f"Unsupported anchor {type(anchor).__name__}")

    return x_px + offset_x_px, y_px + offset_y_px


def _layout_tiles(
    tiles: tuple[ImageTile, ...],
    layout: CollageLayout,
) -> tuple[tuple[_Point, ...], ImageSize]:
    if isinstance(layout, HorizontalCollageLayout):
        return _layout_horizontal_tiles(tiles, layout)

    if isinstance(layout, VerticalCollageLayout):
        return _layout_vertical_tiles(tiles, layout)

    if isinstance(layout, GridCollageLayout):
        return _layout_grid_tiles(tiles, layout)

    raise ImageCompositionError(f"Unsupported collage layout {type(layout).__name__}")


def _layout_horizontal_tiles(
    tiles: tuple[ImageTile, ...],
    layout: HorizontalCollageLayout,
) -> tuple[tuple[_Point, ...], ImageSize]:
    max_height = max(tile.image.pixel_size.height_px for tile in tiles)
    x_px = 0
    positions = []
    for tile in tiles:
        positions.append(
            _Point(
                x_px=x_px,
                y_px=(max_height - tile.image.pixel_size.height_px) // 2,
            )
        )
        x_px += tile.image.pixel_size.width_px + layout.spacing_px

    return tuple(positions), ImageSize(
        width_px=x_px - layout.spacing_px,
        height_px=max_height,
    )


def _layout_vertical_tiles(
    tiles: tuple[ImageTile, ...],
    layout: VerticalCollageLayout,
) -> tuple[tuple[_Point, ...], ImageSize]:
    max_width = max(tile.image.pixel_size.width_px for tile in tiles)
    y_px = 0
    positions = []
    for tile in tiles:
        positions.append(
            _Point(
                x_px=(max_width - tile.image.pixel_size.width_px) // 2,
                y_px=y_px,
            )
        )
        y_px += tile.image.pixel_size.height_px + layout.spacing_px

    return tuple(positions), ImageSize(
        width_px=max_width,
        height_px=y_px - layout.spacing_px,
    )


def _layout_grid_tiles(
    tiles: tuple[ImageTile, ...],
    layout: GridCollageLayout,
) -> tuple[tuple[_Point, ...], ImageSize]:
    cell_width = max(tile.image.pixel_size.width_px for tile in tiles)
    cell_height = max(tile.image.pixel_size.height_px for tile in tiles)
    columns = min(layout.columns, len(tiles))
    rows = (len(tiles) + columns - 1) // columns
    positions = []
    for index, tile in enumerate(tiles):
        row_index = index // columns
        column_index = index % columns
        cell_x = column_index * (cell_width + layout.spacing_px)
        cell_y = row_index * (cell_height + layout.spacing_px)
        positions.append(
            _Point(
                x_px=cell_x + (cell_width - tile.image.pixel_size.width_px) // 2,
                y_px=cell_y + (cell_height - tile.image.pixel_size.height_px) // 2,
            )
        )

    return tuple(positions), ImageSize(
        width_px=columns * cell_width + (columns - 1) * layout.spacing_px,
        height_px=rows * cell_height + (rows - 1) * layout.spacing_px,
    )


def _color_to_rgba(color: Color) -> tuple[int, int, int, int]:
    return (
        _channel_to_int(color.red),
        _channel_to_int(color.green),
        _channel_to_int(color.blue),
        _channel_to_int(color.alpha),
    )


def _channel_to_int(value: float) -> int:
    return max(0, min(255, round(value * 255)))
