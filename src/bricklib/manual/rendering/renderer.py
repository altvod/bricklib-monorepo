from __future__ import annotations

import abc
from collections.abc import Mapping

from bricklib.geometry.primitives.transformation import NullTransformation
from bricklib.ids.assembly import BrickInstanceId
from bricklib.manual.buffer import BufferedBrickItem
from bricklib.manual.output import (
    AssemblyObjectSnapshot,
    AssemblyPartMultiplicationStepOutput,
    AssemblyPartStepOutput,
    BufferLayout,
    BufferStepOutput,
    CountedBrickTypeBufferView,
    GridBufferLayout,
    HorizontalBufferLayout,
    LooseBrickBufferView,
    NoStepOutput,
    VerticalBufferLayout,
)
from bricklib.manual.rendering.assets import StepRenderAssetResolver
from bricklib.manual.rendering.config import (
    AssemblyPartMultiplicationOutputRenderConfig,
    AssemblyPartOutputRenderConfig,
    BufferOutputRenderConfig,
    BufferTileScaleMode,
    CountLabelMode,
    StepOutputRendererConfig,
    merge_assembly_part_config,
    merge_assembly_part_multiplication_config,
    merge_buffer_config,
)
from bricklib.manual.rendering.request import StepOutputRenderRequest
from bricklib.models.asset_reference import (
    MaterializedBrickAssetReference,
    materialized_brick_reference_name,
)
from bricklib.rendering.composition.composer import ImageComposer
from bricklib.rendering.composition.model import (
    CanvasSpec,
    CollageLayout,
    GridCollageLayout,
    HorizontalCollageLayout,
    ImageCollageRequest,
    ImageCompositionResult,
    ImageTile,
    RasterImage,
    VerticalCollageLayout,
)
from bricklib.rendering.errors import RenderingError
from bricklib.rendering.framing import FitCameraFraming, FrameObjects
from bricklib.rendering.output import (
    ImageSize,
    PixelPadding,
    PixelRenderOutput,
    RenderOutput,
)
from bricklib.rendering.renderer import Renderer
from bricklib.rendering.result import RenderResult
from bricklib.rendering.scene import (
    Invisible,
    RenderObject,
    RenderRequest,
    RenderScene,
    RenderStyle,
)


class StepOutputRenderError(RenderingError):
    """
    Raised when a manual step output cannot be rendered.
    """


class StepOutputRenderer(abc.ABC):
    """
    Base class for rendering declarative manual step outputs.
    """

    @abc.abstractmethod
    def render(self, request: StepOutputRenderRequest) -> RasterImage | None:
        """
        Render one manual step output.
        """


class DefaultStepOutputRenderer(StepOutputRenderer):
    """
    Default renderer for declarative manual step outputs.
    """

    def __init__(
        self,
        renderer: Renderer,
        image_composer: ImageComposer,
        asset_resolver: StepRenderAssetResolver,
        config: StepOutputRendererConfig,
    ) -> None:
        self._renderer = renderer
        self._image_composer = image_composer
        self._asset_resolver = asset_resolver
        self._config = config

    def render(self, request: StepOutputRenderRequest) -> RasterImage | None:
        """
        Render one manual step output.
        """
        if isinstance(request.output, NoStepOutput):
            return None

        if isinstance(request.output, AssemblyPartStepOutput):
            return self._render_assembly_part_output(request)

        if isinstance(request.output, BufferStepOutput):
            return self._render_buffer_output(request)

        if isinstance(request.output, AssemblyPartMultiplicationStepOutput):
            return self._render_assembly_part_multiplication_output(request)

        raise StepOutputRenderError(
            f"Unsupported step output {type(request.output).__name__}"
        )

    def _render_assembly_part_output(
        self,
        request: StepOutputRenderRequest,
    ) -> RasterImage:
        output = request.output
        if not isinstance(output, AssemblyPartStepOutput):
            raise StepOutputRenderError("Expected assembly-part step output")

        config = merge_assembly_part_config(
            self._config.assembly_part,
            request.overrides.assembly_part if request.overrides else None,
        )
        return self._render_assembly_objects(
            objects=output.objects,
            styles=output.styles,
            config=config,
        )

    def _render_buffer_output(
        self,
        request: StepOutputRenderRequest,
    ) -> RasterImage:
        output = request.output
        if not isinstance(output, BufferStepOutput):
            raise StepOutputRenderError("Expected buffer step output")

        config = merge_buffer_config(
            self._config.buffer,
            request.overrides.buffer if request.overrides else None,
        )
        tile_output = _buffer_tile_output(output, config)
        tiles = self._make_buffer_tiles(output, config, tile_output)
        result = self._image_composer.compose_collage(
            ImageCollageRequest(
                tiles=tiles,
                layout=_map_buffer_layout(output.view.layout),
                background=config.collage_background,
                canvas=_collage_canvas(config),
                padding=_collage_padding(config),
                content_fit=config.collage_content_fit,
                tile_label_style=config.count_label.style,
            )
        )
        return _composition_result_to_raster(result)

    def _render_assembly_part_multiplication_output(
        self,
        request: StepOutputRenderRequest,
    ) -> RasterImage:
        output = request.output
        if not isinstance(output, AssemblyPartMultiplicationStepOutput):
            raise StepOutputRenderError(
                "Expected assembly-part multiplication step output"
            )

        config = merge_assembly_part_multiplication_config(
            self._config.assembly_part_multiplication,
            request.overrides.assembly_part_multiplication
            if request.overrides
            else None,
        )
        tile = ImageTile(
            image=self._render_assembly_objects(
                objects=output.objects,
                styles=output.styles,
                config=config,
            ),
            label=f"x {output.total_count}",
            label_placement=config.label_placement,
        )
        result = self._image_composer.compose_collage(
            ImageCollageRequest(
                tiles=(tile,),
                layout=HorizontalCollageLayout(spacing_px=0),
                background=config.collage_background,
                padding=config.collage_padding,
                tile_label_style=config.label_style,
            )
        )
        return _composition_result_to_raster(result)

    def _render_assembly_objects(
        self,
        objects: tuple[AssemblyObjectSnapshot, ...],
        styles: Mapping[BrickInstanceId, RenderStyle],
        config: AssemblyPartOutputRenderConfig
        | AssemblyPartMultiplicationOutputRenderConfig,
    ) -> RasterImage:
        render_result = self._renderer.render(
            RenderRequest(
                scene=RenderScene(
                    objects=tuple(
                        self._make_render_object(snapshot, styles)
                        for snapshot in objects
                    ),
                    background=config.background
                    if isinstance(config, AssemblyPartOutputRenderConfig)
                    else config.tile_background,
                ),
                scene_preset=config.scene_preset,
                output=(
                    config.output
                    if isinstance(config, AssemblyPartOutputRenderConfig)
                    else config.tile_output
                ),
                framing=(
                    config.framing
                    if isinstance(config, AssemblyPartOutputRenderConfig)
                    else config.tile_framing
                ),
                environment=config.environment,
            )
        )
        return _render_result_to_raster(render_result)

    def _make_render_object(
        self,
        snapshot: AssemblyObjectSnapshot,
        styles: Mapping[BrickInstanceId, RenderStyle],
    ) -> RenderObject:
        asset = self._asset_resolver.resolve_asset(snapshot.materialized_brick_id)
        return RenderObject(
            id=snapshot.brick_instance_id.value,
            model=snapshot.model,
            materialization=asset.materialization,
            transform=snapshot.transform,
            style=styles.get(snapshot.brick_instance_id, RenderStyle()),
        )

    def _make_buffer_tiles(
        self,
        output: BufferStepOutput,
        config: BufferOutputRenderConfig,
        tile_output: RenderOutput,
    ) -> tuple[ImageTile, ...]:
        scale_ids = _unique_buffer_materialized_brick_ids(output.items)
        if isinstance(output.view, LooseBrickBufferView):
            return tuple(
                ImageTile(
                    image=self._render_materialized_brick_tile(
                        item,
                        config,
                        scale_ids,
                        tile_output,
                    )
                )
                for item in output.items
                for _ in range(item.count)
            )

        if isinstance(output.view, CountedBrickTypeBufferView):
            return tuple(
                ImageTile(
                    image=self._render_materialized_brick_tile(
                        item,
                        config,
                        scale_ids,
                        tile_output,
                    ),
                    label=_count_label(config.count_label.mode, item.count),
                    label_placement=config.count_label.placement,
                )
                for item in output.items
            )

        raise StepOutputRenderError(
            f"Unsupported buffer view {type(output.view).__name__}"
        )

    def _render_materialized_brick_tile(
        self,
        item: BufferedBrickItem,
        config: BufferOutputRenderConfig,
        scale_ids,
        tile_output: RenderOutput,
    ) -> RasterImage:
        if config.tile_scale_mode == BufferTileScaleMode.SAME_SCALE_STEP:
            return self._render_same_scale_materialized_brick_tile(
                item,
                config,
                scale_ids,
                tile_output,
            )

        if config.tile_scale_mode != BufferTileScaleMode.FIT_EACH:
            raise StepOutputRenderError(
                f"Unsupported buffer tile scale mode {config.tile_scale_mode!r}"
            )

        asset = self._asset_resolver.resolve_asset(item.materialized_brick_id)
        render_result = self._renderer.render(
            RenderRequest(
                scene=RenderScene(
                    objects=(
                        RenderObject(
                            id=materialized_brick_reference_name(
                                item.materialized_brick_id
                            ),
                            model=asset.model,
                            materialization=asset.materialization,
                            transform=NullTransformation(),
                        ),
                    ),
                    background=config.tile_background,
                ),
                scene_preset=config.scene_preset,
                output=tile_output,
                framing=config.tile_framing,
                environment=config.environment,
            )
        )
        return _render_result_to_raster(render_result)

    def _render_same_scale_materialized_brick_tile(
        self,
        item: BufferedBrickItem,
        config: BufferOutputRenderConfig,
        scale_ids,
        tile_output: RenderOutput,
    ) -> RasterImage:
        render_result = self._renderer.render(
            RenderRequest(
                scene=RenderScene(
                    objects=tuple(
                        self._make_same_scale_buffer_object(
                            materialized_brick_id,
                            item.materialized_brick_id,
                        )
                        for materialized_brick_id in scale_ids
                    ),
                    background=config.tile_background,
                ),
                scene_preset=config.scene_preset,
                output=tile_output,
                framing=_same_scale_framing(config, scale_ids),
                environment=config.environment,
            )
        )
        return _render_result_to_raster(render_result)

    def _make_same_scale_buffer_object(
        self,
        materialized_brick_id,
        visible_materialized_brick_id,
    ) -> RenderObject:
        asset = self._asset_resolver.resolve_asset(materialized_brick_id)
        return RenderObject(
            id=_buffer_scale_object_id(materialized_brick_id),
            model=asset.model,
            materialization=asset.materialization,
            transform=NullTransformation(),
            style=RenderStyle()
            if materialized_brick_id == visible_materialized_brick_id
            else RenderStyle(emphasis=Invisible()),
        )


def _map_buffer_layout(layout: BufferLayout) -> CollageLayout:
    if isinstance(layout, HorizontalBufferLayout):
        return HorizontalCollageLayout(spacing_px=layout.spacing_px)

    if isinstance(layout, VerticalBufferLayout):
        return VerticalCollageLayout(spacing_px=layout.spacing_px)

    if isinstance(layout, GridBufferLayout):
        return GridCollageLayout(
            columns=layout.columns,
            spacing_px=layout.spacing_px,
        )

    raise StepOutputRenderError(f"Unsupported buffer layout {type(layout).__name__}")


def _buffer_tile_output(
    output: BufferStepOutput,
    config: BufferOutputRenderConfig,
) -> RenderOutput:
    if config.tile_output is not None:
        return config.tile_output

    canvas = _collage_canvas(config)
    if canvas is None:
        raise StepOutputRenderError(
            "Buffer tile output must be configured when no fixed collage output exists"
        )

    padding = _collage_padding(config)
    content_width = canvas.size.width_px - padding.left_px - padding.right_px
    content_height = canvas.size.height_px - padding.top_px - padding.bottom_px
    if content_width <= 0 or content_height <= 0:
        raise StepOutputRenderError("Buffer collage padding leaves no tile area")

    tile_count = _buffer_tile_count(output)
    width_px, height_px = _layout_cell_size(
        output.view.layout,
        tile_count,
        content_width,
        content_height,
    )
    return PixelRenderOutput(ImageSize(width_px=width_px, height_px=height_px))


def _buffer_tile_count(output: BufferStepOutput) -> int:
    if isinstance(output.view, LooseBrickBufferView):
        count = sum(item.count for item in output.items)
    elif isinstance(output.view, CountedBrickTypeBufferView):
        count = len(output.items)
    else:
        raise StepOutputRenderError(
            f"Unsupported buffer view {type(output.view).__name__}"
        )

    if count <= 0:
        raise StepOutputRenderError("Buffer rendering needs at least one tile")

    return count


def _layout_cell_size(
    layout: BufferLayout,
    tile_count: int,
    content_width: int,
    content_height: int,
) -> tuple[int, int]:
    if isinstance(layout, HorizontalBufferLayout):
        return _spaced_cell_size(
            total_width=content_width,
            total_height=content_height,
            columns=tile_count,
            rows=1,
            spacing_px=layout.spacing_px,
        )

    if isinstance(layout, VerticalBufferLayout):
        return _spaced_cell_size(
            total_width=content_width,
            total_height=content_height,
            columns=1,
            rows=tile_count,
            spacing_px=layout.spacing_px,
        )

    if isinstance(layout, GridBufferLayout):
        columns = min(layout.columns, tile_count)
        rows = (tile_count + columns - 1) // columns
        return _spaced_cell_size(
            total_width=content_width,
            total_height=content_height,
            columns=columns,
            rows=rows,
            spacing_px=layout.spacing_px,
        )

    raise StepOutputRenderError(f"Unsupported buffer layout {type(layout).__name__}")


def _spaced_cell_size(
    *,
    total_width: int,
    total_height: int,
    columns: int,
    rows: int,
    spacing_px: int,
) -> tuple[int, int]:
    width_px = (total_width - (columns - 1) * spacing_px) // columns
    height_px = (total_height - (rows - 1) * spacing_px) // rows
    if width_px <= 0 or height_px <= 0:
        raise StepOutputRenderError("Buffer layout leaves no tile area")

    return width_px, height_px


def _collage_canvas(config: BufferOutputRenderConfig) -> CanvasSpec | None:
    if config.collage_output is None:
        return None

    resolved_output = config.collage_output.resolve()
    return CanvasSpec(
        size=resolved_output.pixel_size,
        background=config.collage_background,
        physical_size=resolved_output.physical_size,
        resolution=resolved_output.resolution,
    )


def _collage_padding(config: BufferOutputRenderConfig) -> PixelPadding:
    if config.collage_output is None:
        return config.collage_padding

    resolved_output = config.collage_output.resolve()
    output_padding = resolved_output.pixel_padding
    return PixelPadding(
        top_px=config.collage_padding.top_px + output_padding.top_px,
        right_px=config.collage_padding.right_px + output_padding.right_px,
        bottom_px=config.collage_padding.bottom_px + output_padding.bottom_px,
        left_px=config.collage_padding.left_px + output_padding.left_px,
    )


def _unique_buffer_materialized_brick_ids(
    items: tuple[BufferedBrickItem, ...],
) -> tuple[MaterializedBrickAssetReference, ...]:
    return tuple(dict.fromkeys(item.materialized_brick_id for item in items))


def _same_scale_framing(
    config: BufferOutputRenderConfig,
    scale_ids: tuple[MaterializedBrickAssetReference, ...],
) -> FitCameraFraming:
    if isinstance(config.tile_framing, FitCameraFraming):
        margin_ratio = config.tile_framing.margin_ratio
    elif config.tile_framing is None:
        margin_ratio = 0.1
    else:
        raise StepOutputRenderError(
            "Same-scale buffer rendering requires fit camera framing"
        )

    return FitCameraFraming(
        target=FrameObjects(
            tuple(_buffer_scale_object_id(item_id) for item_id in scale_ids)
        ),
        margin_ratio=margin_ratio,
    )


def _buffer_scale_object_id(
    materialized_brick_id: MaterializedBrickAssetReference,
) -> str:
    return f"buffer-scale-{materialized_brick_reference_name(materialized_brick_id)}"


def _count_label(mode: CountLabelMode, count: int) -> str | None:
    if mode == CountLabelMode.NONE:
        return None

    if mode == CountLabelMode.ALL:
        return f"x {count}"

    if mode == CountLabelMode.ONLY_MULTIPLE:
        return f"x {count}" if count > 1 else None

    raise StepOutputRenderError(f"Unsupported count label mode {mode!r}")


def _render_result_to_raster(result: RenderResult) -> RasterImage:
    return RasterImage(
        image=result.image,
        mime_type=result.mime_type,
        pixel_size=result.pixel_size,
        physical_size=result.physical_size,
        resolution=result.resolution,
    )


def _composition_result_to_raster(result: ImageCompositionResult) -> RasterImage:
    return RasterImage(
        image=result.image,
        mime_type=result.mime_type,
        pixel_size=result.pixel_size,
        physical_size=result.physical_size,
        resolution=result.resolution,
    )
