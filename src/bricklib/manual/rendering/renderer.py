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
    StepOutputRendererConfig,
    merge_assembly_part_config,
    merge_assembly_part_multiplication_config,
    merge_buffer_config,
)
from bricklib.manual.rendering.request import StepOutputRenderRequest
from bricklib.rendering.composition.composer import ImageComposer
from bricklib.rendering.composition.model import (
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
from bricklib.rendering.renderer import Renderer
from bricklib.rendering.result import RenderResult
from bricklib.rendering.scene import (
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
        tiles = self._make_buffer_tiles(output, config)
        result = self._image_composer.compose_collage(
            ImageCollageRequest(
                tiles=tiles,
                layout=_map_buffer_layout(output.view.layout),
                background=config.collage_background,
                padding=config.collage_padding,
                tile_label_style=config.label_style,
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
    ) -> tuple[ImageTile, ...]:
        if isinstance(output.view, LooseBrickBufferView):
            return tuple(
                ImageTile(image=self._render_materialized_brick_tile(item, config))
                for item in output.items
                for _ in range(item.count)
            )

        if isinstance(output.view, CountedBrickTypeBufferView):
            return tuple(
                ImageTile(
                    image=self._render_materialized_brick_tile(item, config),
                    label=f"x {item.count}" if output.view.show_count_labels else None,
                    label_placement=config.label_placement,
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
    ) -> RasterImage:
        asset = self._asset_resolver.resolve_asset(item.materialized_brick_id)
        render_result = self._renderer.render(
            RenderRequest(
                scene=RenderScene(
                    objects=(
                        RenderObject(
                            id=item.materialized_brick_id.value,
                            model=asset.model,
                            materialization=asset.materialization,
                            transform=NullTransformation(),
                        ),
                    ),
                    background=config.tile_background,
                ),
                scene_preset=config.scene_preset,
                output=config.tile_output,
                framing=config.tile_framing,
            )
        )
        return _render_result_to_raster(render_result)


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
