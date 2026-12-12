from __future__ import annotations

import dataclasses
import functools
import importlib
import io
import math
import os
from pathlib import Path
from typing import Any

from bricklib_core.colors.model import RgbaColor
from bricklib_rendering.composition.composer import ImageComposer
from bricklib_rendering.composition.model import (
    BorderLineStyle,
    BottomCenterImageAnchor,
    BottomCenterTextAnchor,
    BottomLeftImageAnchor,
    BottomLeftTextAnchor,
    BottomRightImageAnchor,
    BottomRightTextAnchor,
    CanvasSpec,
    CenterImageAnchor,
    CenterLeftImageAnchor,
    CenterLeftTextAnchor,
    CenterRightImageAnchor,
    CenterRightTextAnchor,
    CenterTextAnchor,
    CollageContentFitMode,
    CollageHorizontalAlignment,
    CollageLayout,
    CollageVerticalAlignment,
    CornerShape,
    DefaultFont,
    FontFile,
    FontSlant,
    FontWeight,
    GridCollageLayout,
    HorizontalCollageLayout,
    ImageAnnotation,
    ImageCollageRequest,
    ImageCompositionRequest,
    ImageCompositionResult,
    ImageLayer,
    ImageLayerFrame,
    ImagePlacement,
    ImageTile,
    RasterImage,
    SystemFont,
    TextAnnotation,
    TextPlacement,
    TextStyle,
    TopCenterImageAnchor,
    TopCenterTextAnchor,
    TopLeftImageAnchor,
    TopLeftTextAnchor,
    TopRightImageAnchor,
    TopRightTextAnchor,
    VerticalCollageLayout,
)
from bricklib_rendering.errors import MissingRenderDependencyError, RenderingError
from bricklib_rendering.output import ImageSize

_PNG_MIME_TYPE = "image/png"
_FONT_EXTENSIONS = frozenset((".otf", ".ttc", ".ttf"))
_SYSTEM_FONT_ALIASES = {
    "systemsans": ("Helvetica Neue", "Arial", "DejaVu Sans", "Liberation Sans"),
    "sans": ("Helvetica Neue", "Arial", "DejaVu Sans", "Liberation Sans"),
    "sansserif": ("Helvetica Neue", "Arial", "DejaVu Sans", "Liberation Sans"),
    "systemserif": ("Times New Roman", "Times", "DejaVu Serif", "Liberation Serif"),
    "serif": ("Times New Roman", "Times", "DejaVu Serif", "Liberation Serif"),
    "systemmono": ("Menlo", "Consolas", "DejaVu Sans Mono", "Liberation Mono"),
    "monospace": ("Menlo", "Consolas", "DejaVu Sans Mono", "Liberation Mono"),
    "mono": ("Menlo", "Consolas", "DejaVu Sans Mono", "Liberation Mono"),
}
_BOLD_MARKERS = frozenset(("bold", "black", "heavy", "semibold", "demibold"))
_ITALIC_MARKERS = frozenset(("italic", "ital", "it"))
_OBLIQUE_MARKERS = frozenset(("oblique", "obl"))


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
        tile_positions, content_size = _layout_tiles(request.tiles, request.layout)
        canvas = _collage_canvas(request, content_size)
        content_area = _content_area(request, canvas)
        scale = _collage_scale(request, content_size, content_area)
        scaled_content_size = _scale_image_size(content_size, scale)
        horizontal_alignment, vertical_alignment = _collage_alignments(request)
        content_x = _collage_content_x(
            horizontal_alignment,
            request.layout,
            len(request.tiles),
            content_area,
            scaled_content_size,
        )
        content_y = _collage_content_y(
            vertical_alignment,
            request.layout,
            len(request.tiles),
            content_area,
            scaled_content_size,
        )
        layers = []
        annotations = []
        for index, (tile, position) in enumerate(
            zip(request.tiles, tile_positions, strict=True)
        ):
            tile_size = _scale_image_size(tile.image.pixel_size, scale)
            tile_x = (
                content_x
                + _scale_coordinate(position.x_px, scale)
                + _collage_stretch_x_offset(
                    horizontal_alignment,
                    request.layout,
                    len(request.tiles),
                    index,
                    content_area,
                    scaled_content_size,
                )
            )
            tile_y = (
                content_y
                + _scale_coordinate(position.y_px, scale)
                + _collage_stretch_y_offset(
                    vertical_alignment,
                    request.layout,
                    len(request.tiles),
                    index,
                    content_area,
                    scaled_content_size,
                )
            )
            layers.append(
                ImageLayer(
                    image=tile.image,
                    placement=ImagePlacement(
                        anchor=TopLeftImageAnchor(),
                        offset_x_px=tile_x,
                        offset_y_px=tile_y,
                    ),
                    target_size=tile_size if scale != 1.0 else None,
                    frame=tile.frame,
                )
            )
            if tile.label is not None:
                annotations.append(
                    self._make_tile_label_annotation(
                        tile,
                        request.tile_label_style,
                        tile_x,
                        tile_y,
                        tile_size,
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
        if layer.target_size is not None:
            layer_image = layer_image.resize(
                (layer.target_size.width_px, layer.target_size.height_px),
                resample=self._dependencies.image.Resampling.LANCZOS,
            )
        if layer.opacity < 1.0:
            layer_image = _apply_opacity(layer_image, layer.opacity)
        if layer.frame is not None:
            layer_image = self._apply_layer_frame(layer_image, layer.frame)

        x_px, y_px = _resolve_image_position(
            container_origin=(0, 0),
            container_size=canvas_image.size,
            image_size=layer_image.size,
            placement=layer.placement,
        )
        canvas_image.paste(layer_image, (x_px, y_px), layer_image)

    def _apply_layer_frame(self, layer_image, frame: ImageLayerFrame):
        if frame.corners.shape != CornerShape.SQUARE and frame.corners.size_px > 0:
            layer_image = _apply_corner_mask(
                self._dependencies,
                layer_image,
                frame.corners.shape,
                frame.corners.size_px,
            )
        if frame.border is not None and frame.border.thickness_px > 0:
            layer_image = _draw_layer_border(
                self._dependencies,
                layer_image,
                frame,
            )
        return layer_image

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
        if isinstance(style.font, DefaultFont):
            return self._load_default_font(style.font_size_px)

        if isinstance(style.font, FontFile):
            return self._load_truetype_font(style.font.path, style.font_size_px)

        if isinstance(style.font, SystemFont):
            return self._load_system_font(style.font, style.font_size_px)

        raise ImageCompositionError(f"Unsupported font selector {type(style.font)!r}")

    def _load_default_font(self, font_size_px: int):
        try:
            return self._dependencies.image_font.load_default(size=font_size_px)
        except TypeError:
            return self._dependencies.image_font.load_default()

    def _load_truetype_font(self, filename: str, font_size_px: int):
        try:
            return self._dependencies.image_font.truetype(filename, font_size_px)
        except OSError as exc:
            raise ImageCompositionError(
                f"Could not load font file {filename!r}"
            ) from exc

    def _load_system_font(self, font: SystemFont, font_size_px: int):
        for family in _system_font_family_names(font):
            for font_path in _matching_system_font_paths(
                family,
                font.weight,
                font.slant,
            ):
                try:
                    return self._dependencies.image_font.truetype(
                        str(font_path),
                        font_size_px,
                    )
                except OSError:
                    continue

        raise ImageCompositionError(
            "Could not resolve system font "
            f"{font.family!r} with weight {font.weight.value!r} "
            f"and slant {font.slant.value!r}"
        )

    def _make_tile_label_annotation(
        self,
        tile: ImageTile,
        style: TextStyle,
        tile_x: int,
        tile_y: int,
        tile_size: ImageSize,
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
                tile_size.width_px,
                tile_size.height_px,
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


@dataclasses.dataclass(frozen=True)
class _ContentArea:
    x_px: int
    y_px: int
    width_px: int
    height_px: int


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


def _system_font_family_names(font: SystemFont) -> tuple[str, ...]:
    normalized_family = _normalize_font_name(font.family)
    family_names = _SYSTEM_FONT_ALIASES.get(normalized_family, (font.family,))
    return family_names + font.fallbacks


def _matching_system_font_paths(
    family: str,
    weight: FontWeight,
    slant: FontSlant,
) -> tuple[Path, ...]:
    normalized_family = _normalize_font_name(family)
    scored_paths = []
    for font_path in _system_font_files():
        normalized_stem = _normalize_font_name(font_path.stem)
        if normalized_family not in normalized_stem:
            continue

        scored_paths.append(
            (
                _system_font_score(
                    normalized_stem,
                    normalized_family,
                    weight,
                    slant,
                ),
                str(font_path),
                font_path,
            )
        )

    scored_paths.sort()
    return tuple(font_path for _, _, font_path in scored_paths)


def _system_font_score(
    normalized_stem: str,
    normalized_family: str,
    weight: FontWeight,
    slant: FontSlant,
) -> int:
    score = 0 if normalized_stem.startswith(normalized_family) else 20

    if weight == FontWeight.BOLD:
        score += 0 if _contains_any(normalized_stem, _BOLD_MARKERS) else 10
    else:
        score += 10 if _contains_any(normalized_stem, _BOLD_MARKERS) else 0

    if slant == FontSlant.ITALIC:
        score += 0 if _contains_any(normalized_stem, _ITALIC_MARKERS) else 10
    elif slant == FontSlant.OBLIQUE:
        score += 0 if _contains_any(normalized_stem, _OBLIQUE_MARKERS) else 10
    else:
        score += (
            10
            if _contains_any(normalized_stem, _ITALIC_MARKERS | _OBLIQUE_MARKERS)
            else 0
        )

    return score


def _contains_any(value: str, markers: frozenset[str]) -> bool:
    return any(marker in value for marker in markers)


@functools.cache
def _system_font_files() -> tuple[Path, ...]:
    paths: list[Path] = []
    for root in _system_font_roots():
        if not root.exists() or not root.is_dir():
            continue

        try:
            for path in root.rglob("*"):
                if path.is_file() and path.suffix.lower() in _FONT_EXTENSIONS:
                    paths.append(path)
        except OSError:
            continue

    return tuple(paths)


def _system_font_roots() -> tuple[Path, ...]:
    home = Path.home()
    roots = [
        Path("/System/Library/Fonts"),
        Path("/Library/Fonts"),
        home / "Library" / "Fonts",
        Path("/usr/share/fonts"),
        Path("/usr/local/share/fonts"),
        home / ".fonts",
        home / ".local" / "share" / "fonts",
    ]
    if os.name == "nt":
        roots.append(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts")

    return tuple(roots)


def _normalize_font_name(value: str) -> str:
    return "".join(character.lower() for character in value if character.isalnum())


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


def _apply_corner_mask(dependencies, image, shape: CornerShape, size_px: int):
    width_px, height_px = image.size
    size_px = min(size_px, width_px // 2, height_px // 2)
    if size_px <= 0:
        return image

    mask = dependencies.image.new("L", image.size, 0)
    draw = dependencies.image_draw.Draw(mask)
    if shape == CornerShape.ROUNDED:
        draw.rounded_rectangle(
            (0, 0, width_px - 1, height_px - 1),
            radius=size_px,
            fill=255,
        )
    elif shape == CornerShape.CUT:
        draw.polygon(_cut_corner_polygon(width_px, height_px, size_px), fill=255)
    else:
        return image

    masked = image.copy()
    masked.putalpha(_combine_alpha(dependencies, image.getchannel("A"), mask))
    return masked


def apply_image_layer_corner_mask(
    dependencies,
    image,
    shape: CornerShape,
    size_px: int,
):
    """
    Apply the same non-square corner alpha mask used by framed image layers.
    """
    return _apply_corner_mask(dependencies, image, shape, size_px)


def _draw_layer_border(dependencies, image, frame: ImageLayerFrame):
    border = frame.border
    if border is None or border.thickness_px <= 0:
        return image

    bordered = image.copy()
    overlay = dependencies.image.new("RGBA", bordered.size, (0, 0, 0, 0))
    draw = dependencies.image_draw.Draw(overlay)
    width_px, height_px = bordered.size
    corner_size_px = min(frame.corners.size_px, width_px // 2, height_px // 2)
    color = _color_to_rgba(border.color)
    if border.style == BorderLineStyle.SOLID:
        _draw_solid_border(
            draw,
            width_px,
            height_px,
            frame.corners.shape,
            corner_size_px,
            color,
            border.thickness_px,
        )
    else:
        pattern = _border_dash_pattern_pixels(border.style, border.thickness_px)
        _draw_patterned_border(
            draw,
            width_px,
            height_px,
            frame.corners.shape,
            corner_size_px,
            color,
            border.thickness_px,
            pattern,
        )

    bordered.alpha_composite(overlay)
    return bordered


def _draw_solid_border(
    draw,
    width_px: int,
    height_px: int,
    corner_shape: CornerShape,
    corner_size_px: int,
    color: tuple[int, int, int, int],
    thickness_px: int,
) -> None:
    if corner_shape == CornerShape.ROUNDED and corner_size_px > 0:
        draw.rounded_rectangle(
            (0, 0, width_px - 1, height_px - 1),
            radius=corner_size_px,
            outline=color,
            width=thickness_px,
        )
        return

    points = _border_points(width_px, height_px, corner_shape, corner_size_px)
    draw.line(points + (points[0],), fill=color, width=thickness_px)


def _draw_patterned_border(
    draw,
    width_px: int,
    height_px: int,
    corner_shape: CornerShape,
    corner_size_px: int,
    color: tuple[int, int, int, int],
    thickness_px: int,
    pattern_px: tuple[int, ...],
) -> None:
    points = _border_points(width_px, height_px, corner_shape, corner_size_px)
    _draw_patterned_line(draw, points, color, thickness_px, pattern_px)


def _border_dash_pattern_pixels(
    style: BorderLineStyle,
    line_width: int,
) -> tuple[int, ...]:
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
    raise ImageCompositionError(f"Unsupported border style {style!r}")


def _combine_alpha(dependencies, base_alpha, mask):
    return dependencies.image.eval(
        dependencies.image.composite(
            base_alpha,
            dependencies.image.new("L", mask.size),
            mask,
        ),
        lambda value: value,
    )


def _cut_corner_polygon(
    width_px: int,
    height_px: int,
    size_px: int,
) -> tuple[tuple[int, int], ...]:
    return (
        (size_px, 0),
        (width_px - size_px - 1, 0),
        (width_px - 1, size_px),
        (width_px - 1, height_px - size_px - 1),
        (width_px - size_px - 1, height_px - 1),
        (size_px, height_px - 1),
        (0, height_px - size_px - 1),
        (0, size_px),
    )


def _border_points(
    width_px: int,
    height_px: int,
    corner_shape: CornerShape,
    corner_size_px: int,
) -> tuple[tuple[int, int], ...]:
    inset = 0
    if corner_shape == CornerShape.CUT and corner_size_px > 0:
        return _cut_corner_polygon(width_px, height_px, corner_size_px)
    if corner_shape == CornerShape.ROUNDED and corner_size_px > 0:
        return _rounded_rectangle_points(width_px, height_px, corner_size_px)

    return (
        (inset, inset),
        (width_px - 1 - inset, inset),
        (width_px - 1 - inset, height_px - 1 - inset),
        (inset, height_px - 1 - inset),
    )


def _rounded_rectangle_points(
    width_px: int,
    height_px: int,
    radius_px: int,
) -> tuple[tuple[int, int], ...]:
    radius_px = min(radius_px, width_px // 2, height_px // 2)
    if radius_px <= 0:
        return _border_points(width_px, height_px, CornerShape.SQUARE, 0)

    left = 0
    top = 0
    right = width_px - 1
    bottom = height_px - 1
    return (
        _arc_points(right - radius_px, top + radius_px, radius_px, -90, 0)
        + _arc_points(right - radius_px, bottom - radius_px, radius_px, 0, 90)
        + _arc_points(left + radius_px, bottom - radius_px, radius_px, 90, 180)
        + _arc_points(left + radius_px, top + radius_px, radius_px, 180, 270)
    )


def _arc_points(
    center_x: int,
    center_y: int,
    radius_px: int,
    start_degrees: int,
    end_degrees: int,
) -> tuple[tuple[int, int], ...]:
    steps = max(4, radius_px // 2)
    points = []
    for index in range(steps + 1):
        angle = math.radians(
            start_degrees + (end_degrees - start_degrees) * index / steps
        )
        points.append(
            (
                round(center_x + math.cos(angle) * radius_px),
                round(center_y + math.sin(angle) * radius_px),
            )
        )
    return tuple(dict.fromkeys(points))


def _draw_patterned_line(
    draw,
    points: tuple[tuple[int, int], ...],
    color: tuple[int, int, int, int],
    width_px: int,
    pattern_px: tuple[int, ...],
) -> None:
    closed_points = points + (points[0],)
    pattern_index = 0
    pattern_remaining_px = pattern_px[pattern_index]
    for start, end in zip(closed_points, closed_points[1:], strict=False):
        pattern_index, pattern_remaining_px = _draw_patterned_segment(
            draw,
            start,
            end,
            color,
            width_px,
            pattern_px,
            pattern_index,
            pattern_remaining_px,
        )


def _draw_patterned_segment(
    draw,
    start: tuple[int, int],
    end: tuple[int, int],
    color: tuple[int, int, int, int],
    width_px: int,
    pattern_px: tuple[int, ...],
    pattern_index: int,
    pattern_remaining_px: int,
) -> tuple[int, int]:
    x1, y1 = start
    x2, y2 = end
    dx = x2 - x1
    dy = y2 - y1
    length = max(1, round((dx * dx + dy * dy) ** 0.5))
    position = 0
    while position < length:
        segment_length = min(pattern_remaining_px, length - position)
        if pattern_index % 2 == 0 and segment_length > 0:
            segment_start = (
                round(x1 + dx * position / length),
                round(y1 + dy * position / length),
            )
            segment_end = (
                round(x1 + dx * (position + segment_length) / length),
                round(y1 + dy * (position + segment_length) / length),
            )
            draw.line((segment_start, segment_end), fill=color, width=width_px)

        position += segment_length
        pattern_remaining_px -= segment_length
        if pattern_remaining_px <= 0:
            pattern_index = (pattern_index + 1) % len(pattern_px)
            pattern_remaining_px = pattern_px[pattern_index]

    return pattern_index, pattern_remaining_px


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


def _collage_canvas(
    request: ImageCollageRequest,
    content_size: ImageSize,
) -> CanvasSpec:
    if request.canvas is not None:
        return request.canvas

    return CanvasSpec(
        size=ImageSize(
            width_px=(
                request.padding.left_px
                + content_size.width_px
                + request.padding.right_px
            ),
            height_px=(
                request.padding.top_px
                + content_size.height_px
                + request.padding.bottom_px
            ),
        ),
        background=request.background,
        physical_size=request.physical_size,
        resolution=request.resolution,
    )


def _content_area(
    request: ImageCollageRequest,
    canvas: CanvasSpec,
) -> _ContentArea:
    width_px = canvas.size.width_px - request.padding.left_px - request.padding.right_px
    height_px = (
        canvas.size.height_px - request.padding.top_px - request.padding.bottom_px
    )
    if width_px <= 0 or height_px <= 0:
        raise ImageCompositionError("Collage padding leaves no content area")

    return _ContentArea(
        x_px=request.padding.left_px,
        y_px=request.padding.top_px,
        width_px=width_px,
        height_px=height_px,
    )


def _collage_scale(
    request: ImageCollageRequest,
    content_size: ImageSize,
    content_area: _ContentArea,
) -> float:
    width_scale = content_area.width_px / content_size.width_px
    height_scale = content_area.height_px / content_size.height_px
    fit_scale = min(width_scale, height_scale)

    if request.canvas is None:
        return 1.0

    if request.content_fit == CollageContentFitMode.NONE:
        if fit_scale < 1.0:
            raise ImageCompositionError("Collage content does not fit fixed canvas")
        return 1.0

    if request.content_fit == CollageContentFitMode.SHRINK_TO_FIT:
        return min(1.0, fit_scale)

    if request.content_fit == CollageContentFitMode.FIT_TO_CANVAS:
        return fit_scale

    raise ImageCompositionError(
        f"Unsupported collage content fit {request.content_fit!r}"
    )


def _collage_alignments(
    request: ImageCollageRequest,
) -> tuple[CollageHorizontalAlignment, CollageVerticalAlignment]:
    return (
        request.content_horizontal_alignment
        or _horizontal_alignment_from_anchor(request.content_anchor),
        request.content_vertical_alignment
        or _vertical_alignment_from_anchor(request.content_anchor),
    )


def _horizontal_alignment_from_anchor(anchor) -> CollageHorizontalAlignment:
    if isinstance(
        anchor,
        TopLeftImageAnchor | CenterLeftImageAnchor | BottomLeftImageAnchor,
    ):
        return CollageHorizontalAlignment.LEFT
    if isinstance(
        anchor,
        TopRightImageAnchor | CenterRightImageAnchor | BottomRightImageAnchor,
    ):
        return CollageHorizontalAlignment.RIGHT
    return CollageHorizontalAlignment.CENTER


def _vertical_alignment_from_anchor(anchor) -> CollageVerticalAlignment:
    if isinstance(
        anchor,
        TopLeftImageAnchor | TopCenterImageAnchor | TopRightImageAnchor,
    ):
        return CollageVerticalAlignment.TOP
    if isinstance(
        anchor,
        BottomLeftImageAnchor | BottomCenterImageAnchor | BottomRightImageAnchor,
    ):
        return CollageVerticalAlignment.BOTTOM
    return CollageVerticalAlignment.CENTER


def _collage_content_x(
    alignment: CollageHorizontalAlignment,
    layout: CollageLayout,
    tile_count: int,
    content_area: _ContentArea,
    content_size: ImageSize,
) -> int:
    if (
        alignment == CollageHorizontalAlignment.STRETCH
        and _collage_axis_item_count(layout, tile_count, "horizontal") > 1
    ):
        return content_area.x_px
    if alignment == CollageHorizontalAlignment.LEFT:
        return content_area.x_px
    if alignment == CollageHorizontalAlignment.RIGHT:
        return content_area.x_px + content_area.width_px - content_size.width_px
    return content_area.x_px + (content_area.width_px - content_size.width_px) // 2


def _collage_content_y(
    alignment: CollageVerticalAlignment,
    layout: CollageLayout,
    tile_count: int,
    content_area: _ContentArea,
    content_size: ImageSize,
) -> int:
    if (
        alignment == CollageVerticalAlignment.STRETCH
        and _collage_axis_item_count(layout, tile_count, "vertical") > 1
    ):
        return content_area.y_px
    if alignment == CollageVerticalAlignment.TOP:
        return content_area.y_px
    if alignment == CollageVerticalAlignment.BOTTOM:
        return content_area.y_px + content_area.height_px - content_size.height_px
    return content_area.y_px + (content_area.height_px - content_size.height_px) // 2


def _collage_stretch_x_offset(
    alignment: CollageHorizontalAlignment,
    layout: CollageLayout,
    tile_count: int,
    tile_index: int,
    content_area: _ContentArea,
    content_size: ImageSize,
) -> int:
    if alignment != CollageHorizontalAlignment.STRETCH:
        return 0
    intervals = _collage_axis_item_count(layout, tile_count, "horizontal") - 1
    if intervals <= 0:
        return 0
    extra_px = max(0, content_area.width_px - content_size.width_px)
    item_index = _collage_axis_item_index(layout, tile_count, tile_index, "horizontal")
    return _distributed_extra_offset(extra_px, item_index, intervals)


def _collage_stretch_y_offset(
    alignment: CollageVerticalAlignment,
    layout: CollageLayout,
    tile_count: int,
    tile_index: int,
    content_area: _ContentArea,
    content_size: ImageSize,
) -> int:
    if alignment != CollageVerticalAlignment.STRETCH:
        return 0
    intervals = _collage_axis_item_count(layout, tile_count, "vertical") - 1
    if intervals <= 0:
        return 0
    extra_px = max(0, content_area.height_px - content_size.height_px)
    item_index = _collage_axis_item_index(layout, tile_count, tile_index, "vertical")
    return _distributed_extra_offset(extra_px, item_index, intervals)


def _collage_axis_item_count(
    layout: CollageLayout,
    tile_count: int,
    axis: str,
) -> int:
    if isinstance(layout, HorizontalCollageLayout):
        return tile_count if axis == "horizontal" else 1
    if isinstance(layout, VerticalCollageLayout):
        return 1 if axis == "horizontal" else tile_count
    if isinstance(layout, GridCollageLayout):
        columns = min(layout.columns, tile_count)
        rows = (tile_count + columns - 1) // columns
        return columns if axis == "horizontal" else rows
    raise ImageCompositionError(f"Unsupported collage layout {type(layout).__name__}")


def _collage_axis_item_index(
    layout: CollageLayout,
    tile_count: int,
    tile_index: int,
    axis: str,
) -> int:
    if isinstance(layout, HorizontalCollageLayout):
        return tile_index if axis == "horizontal" else 0
    if isinstance(layout, VerticalCollageLayout):
        return 0 if axis == "horizontal" else tile_index
    if isinstance(layout, GridCollageLayout):
        columns = min(layout.columns, tile_count)
        return tile_index % columns if axis == "horizontal" else tile_index // columns
    raise ImageCompositionError(f"Unsupported collage layout {type(layout).__name__}")


def _distributed_extra_offset(extra_px: int, item_index: int, intervals: int) -> int:
    if intervals <= 0:
        return 0
    return extra_px * item_index // intervals


def _scale_image_size(size: ImageSize, scale: float) -> ImageSize:
    return ImageSize(
        width_px=max(1, round(size.width_px * scale)),
        height_px=max(1, round(size.height_px * scale)),
    )


def _scale_coordinate(value: int, scale: float) -> int:
    return round(value * scale)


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
    elif isinstance(anchor, TopCenterImageAnchor | TopCenterTextAnchor):
        x_px = origin_x + (container_width - object_width) // 2
        y_px = origin_y
    elif isinstance(anchor, TopRightImageAnchor | TopRightTextAnchor):
        x_px = origin_x + container_width - object_width
        y_px = origin_y
    elif isinstance(anchor, CenterLeftImageAnchor | CenterLeftTextAnchor):
        x_px = origin_x
        y_px = origin_y + (container_height - object_height) // 2
    elif isinstance(anchor, CenterRightImageAnchor | CenterRightTextAnchor):
        x_px = origin_x + container_width - object_width
        y_px = origin_y + (container_height - object_height) // 2
    elif isinstance(anchor, BottomLeftImageAnchor | BottomLeftTextAnchor):
        x_px = origin_x
        y_px = origin_y + container_height - object_height
    elif isinstance(anchor, BottomCenterImageAnchor | BottomCenterTextAnchor):
        x_px = origin_x + (container_width - object_width) // 2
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


def _color_to_rgba(color: RgbaColor) -> tuple[int, int, int, int]:
    return (
        _channel_to_int(color.red),
        _channel_to_int(color.green),
        _channel_to_int(color.blue),
        _channel_to_int(color.alpha),
    )


def _channel_to_int(value: float) -> int:
    return max(0, min(255, round(value * 255)))
