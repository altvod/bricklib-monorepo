from __future__ import annotations

import abc
import dataclasses
from collections.abc import Mapping

from bricklib_core.colors.model import RgbaColor
from bricklib_core.geometry.preprocessing.transformation import (
    TransformationPreprocessor,
)
from bricklib_core.geometry.primitives.transformation import Transformation
from bricklib_core.ids.assembly import BrickInstanceId
from bricklib_core.models.asset_reference import (
    MaterializedBrickAssetReference,
    materialized_brick_reference_name,
)
from bricklib_manuals.buffer import BufferedBrickItem
from bricklib_manuals.output import (
    AssemblyObjectSnapshot,
    BufferLayout,
    BufferStepOutput,
    ComplexStepOutput,
    CountedBrickTypeBufferView,
    GridBufferLayout,
    HorizontalBufferLayout,
    LooseBrickBufferView,
    NoStepOutput,
    SubassemblyRepetitionStepOutput,
    SubassemblyStepOutput,
    VerticalBufferLayout,
)
from bricklib_manuals.rendering.assets import StepRenderAssetResolver
from bricklib_manuals.rendering.config import (
    BufferOutputRenderConfig,
    BufferPresentationConfig,
    BufferTileHorizontalAlignment,
    BufferTileScaleMode,
    BufferTileVerticalAlignment,
    CollageBufferPresentationConfig,
    ComplexStepOverlayConfig,
    CountLabelMode,
    FramedTilesBufferPresentationConfig,
    GridFramedTileLayoutConfig,
    HorizontalFramedTileLayoutConfig,
    StepOutputRendererConfig,
    SubassemblyOutputRenderConfig,
    SubassemblyRepetitionOutputRenderConfig,
    SubassemblyRepetitionPresentation,
    VerticalFramedTileLayoutConfig,
    merge_buffer_config,
    merge_complex_config,
    merge_subassembly_config,
    merge_subassembly_repetition_config,
)
from bricklib_manuals.rendering.request import (
    StepOutputRenderContext,
    StepOutputRenderRequest,
)
from bricklib_rendering.composition.composer import ImageComposer
from bricklib_rendering.composition.model import (
    BottomCenterImageAnchor,
    BottomLeftImageAnchor,
    BottomRightImageAnchor,
    CanvasSpec,
    CenterImageAnchor,
    CenterLeftImageAnchor,
    CenterRightImageAnchor,
    CenterTextAnchor,
    CollageHorizontalAlignment,
    CollageLayout,
    CollageVerticalAlignment,
    GridCollageLayout,
    HorizontalCollageLayout,
    ImageCollageRequest,
    ImageCompositionRequest,
    ImageCompositionResult,
    ImageLayer,
    ImagePlacement,
    ImageTile,
    RasterImage,
    TextAnnotation,
    TextPlacement,
    TopCenterImageAnchor,
    TopLeftImageAnchor,
    TopRightImageAnchor,
    VerticalCollageLayout,
)
from bricklib_rendering.errors import RenderingError
from bricklib_rendering.framing import (
    CameraFraming,
    FitCameraFraming,
    FrameObjects,
    FrameVisibleObjects,
    ResolvedOrthographicCameraFrame,
)
from bricklib_rendering.incremental import diff_render_requests
from bricklib_rendering.output import (
    ImageSize,
    PixelPadding,
    PixelRenderOutput,
    RenderOutput,
)
from bricklib_rendering.renderer import Renderer, RendererSession
from bricklib_rendering.result import RenderResult
from bricklib_rendering.scene import (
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


_TRANSFORMATION_PREPROCESSOR = TransformationPreprocessor()


class StepOutputRenderer(abc.ABC):
    """
    Base class for rendering declarative manual step outputs.
    """

    @abc.abstractmethod
    def render(self, request: StepOutputRenderRequest) -> RasterImage | None:
        """
        Render one manual step output.
        """

    def resolve_camera_frame(
        self,
        request: StepOutputRenderRequest,
    ) -> ResolvedOrthographicCameraFrame | None:
        """
        Resolve a camera frame for a renderable main assembly output.
        """
        raise StepOutputRenderError(
            f"{type(self).__name__} does not support camera frame resolution"
        )

    def supports_render_session(self, request: StepOutputRenderRequest) -> bool:
        """
        Return whether this renderer can advance the output in a stateful session.
        """
        del request
        return False

    def begin_session(
        self,
        request: StepOutputRenderRequest,
    ) -> StepOutputRenderSession:
        """
        Begin a stateful manual step-output render session.
        """
        return StatelessStepOutputRenderSession(self, request)


class StepOutputRenderSession(abc.ABC):
    """
    Stateful renderer for a sequence of related manual step outputs.
    """

    @abc.abstractmethod
    def render(self, request: StepOutputRenderRequest) -> RasterImage | None:
        """
        Render the next manual step output in the session.
        """

    def close(self) -> None:
        """
        Release session resources.
        """
        return None


class StatelessStepOutputRenderSession(StepOutputRenderSession):
    """
    Compatibility session that delegates to a stateless step renderer.
    """

    def __init__(
        self,
        renderer: StepOutputRenderer,
        request: StepOutputRenderRequest,
    ) -> None:
        self._renderer = renderer
        self._request = request

    def render(self, request: StepOutputRenderRequest) -> RasterImage | None:
        """
        Render one full step output independently.
        """
        self._request = request
        return self._renderer.render(request)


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

        if isinstance(request.output, SubassemblyStepOutput):
            return self._render_subassembly_output(request)

        if isinstance(request.output, BufferStepOutput):
            return self._render_buffer_output(request)

        if isinstance(request.output, SubassemblyRepetitionStepOutput):
            return self._render_subassembly_repetition_output(request)

        if isinstance(request.output, ComplexStepOutput):
            return self._render_complex_output(request)

        raise StepOutputRenderError(
            f"Unsupported step output {type(request.output).__name__}"
        )

    def begin_session(
        self,
        request: StepOutputRenderRequest,
    ) -> StepOutputRenderSession:
        """
        Begin a stateful main-assembly rendering session when possible.
        """
        render_request = self._main_assembly_render_request(request)
        if render_request is None:
            return super().begin_session(request)
        return DefaultStepOutputRenderSession(
            renderer_session=self._renderer.begin_session(render_request),
            initial_request=render_request,
            owner=self,
        )

    def supports_render_session(self, request: StepOutputRenderRequest) -> bool:
        """
        Return whether this output has a main assembly image for session rendering.
        """
        return self._main_assembly_render_request(request) is not None

    def resolve_camera_frame(
        self,
        request: StepOutputRenderRequest,
    ) -> ResolvedOrthographicCameraFrame | None:
        """
        Resolve the camera frame used to render a main assembly output.
        """
        if isinstance(request.output, NoStepOutput | BufferStepOutput):
            return None

        if isinstance(request.output, SubassemblyStepOutput):
            output = request.output
            config = merge_subassembly_config(
                self._config.subassembly,
                request.overrides.subassembly if request.overrides else None,
            )
            return self._renderer.resolve_camera_frame(
                self._assembly_render_request(
                    objects=output.objects,
                    styles=output.styles,
                    config=config,
                    framing_objects=request.framing_objects,
                    framing=request.framing,
                )
            )

        if isinstance(request.output, ComplexStepOutput):
            output = request.output
            if output.connection is None:
                return None
            overrides = request.overrides
            config = merge_complex_config(
                self._config.complex,
                overrides.complex if overrides else None,
            )
            subassembly_config = merge_subassembly_config(
                self._config.subassembly,
                overrides.subassembly if overrides else None,
            )
            base_config = dataclasses.replace(
                subassembly_config,
                framing=_complex_base_framing(
                    subassembly_config.framing,
                    config.base_margin_ratio,
                ),
            )
            return self._renderer.resolve_camera_frame(
                self._assembly_render_request(
                    objects=output.connection.objects,
                    styles=output.connection.styles,
                    config=base_config,
                    framing_objects=request.framing_objects,
                    framing=request.framing,
                )
            )

        if isinstance(request.output, SubassemblyRepetitionStepOutput):
            return None

        raise StepOutputRenderError(
            f"Unsupported step output {type(request.output).__name__}"
        )

    def _render_subassembly_output(
        self,
        request: StepOutputRenderRequest,
    ) -> RasterImage:
        render_result = self._renderer.render(self._subassembly_render_request(request))
        return _render_result_to_raster(render_result)

    def _subassembly_render_request(
        self,
        request: StepOutputRenderRequest,
    ) -> RenderRequest:
        output = request.output
        if not isinstance(output, SubassemblyStepOutput):
            raise StepOutputRenderError("Expected subassembly step output")

        config = merge_subassembly_config(
            self._config.subassembly,
            request.overrides.subassembly if request.overrides else None,
        )
        return self._assembly_render_request(
            objects=output.objects,
            styles=output.styles,
            config=config,
            framing_objects=request.framing_objects,
            framing=request.framing,
        )

    def _render_buffer_output(
        self,
        request: StepOutputRenderRequest,
    ) -> RasterImage:
        output = request.output
        if not isinstance(output, BufferStepOutput):
            raise StepOutputRenderError("Expected buffer step output")

        config = merge_buffer_config(
            self._buffer_render_config(request),
            request.overrides.buffer if request.overrides else None,
        )
        presentation = config.presentation
        tile_output = _buffer_tile_output(output, config, presentation)
        tiles = self._make_buffer_tiles(output, config, presentation, tile_output)
        result = self._image_composer.compose_collage(
            ImageCollageRequest(
                tiles=tiles,
                layout=_buffer_collage_layout(output, presentation),
                background=presentation.collage_background,
                canvas=_collage_canvas(presentation),
                padding=_collage_padding(presentation),
                content_anchor=_buffer_content_anchor(presentation),
                content_horizontal_alignment=(
                    _buffer_content_horizontal_alignment(presentation)
                ),
                content_vertical_alignment=(
                    _buffer_content_vertical_alignment(presentation)
                ),
                content_fit=presentation.collage_content_fit,
                tile_label_style=presentation.count_label.style,
            )
        )
        return self._apply_image_frame(
            _composition_result_to_raster(result),
            _buffer_presentation_frame(presentation),
        )

    def _buffer_render_config(
        self,
        request: StepOutputRenderRequest,
    ) -> BufferOutputRenderConfig:
        if request.context == StepOutputRenderContext.COMPLEX:
            return self._config.complex_buffer or self._config.buffer
        return self._config.buffer

    def _subassembly_repetition_render_config(
        self,
        request: StepOutputRenderRequest,
    ) -> SubassemblyRepetitionOutputRenderConfig:
        if request.context == StepOutputRenderContext.COMPLEX:
            return (
                self._config.complex_subassembly_repetition
                or self._config.subassembly_repetition
            )
        return self._config.subassembly_repetition

    def _render_subassembly_repetition_output(
        self,
        request: StepOutputRenderRequest,
    ) -> RasterImage:
        output = request.output
        if not isinstance(output, SubassemblyRepetitionStepOutput):
            raise StepOutputRenderError("Expected subassembly repetition step output")

        config = merge_subassembly_repetition_config(
            self._subassembly_repetition_render_config(request),
            request.overrides.subassembly_repetition if request.overrides else None,
        )
        source = None
        if _repetition_uses_source_tile(config):
            source = self._render_assembly_objects(
                objects=output.source_objects,
                styles={},
                config=config,
                default_style=self._config.default_style,
            )
        copy = self._render_assembly_objects(
            objects=output.copy_objects,
            styles={},
            config=config,
            default_style=self._config.default_style,
        )
        result = self._image_composer.compose_collage(
            ImageCollageRequest(
                tiles=self._make_repetition_tiles(output, config, source, copy),
                layout=HorizontalCollageLayout(spacing_px=12),
                background=config.collage_background,
                canvas=_repetition_collage_canvas(config),
                padding=config.collage_padding,
                content_fit=config.collage_content_fit,
                tile_label_style=config.count_label.style,
            )
        )
        return self._apply_image_frame(
            _composition_result_to_raster(result),
            config.frame,
        )

    def _render_complex_output(
        self,
        request: StepOutputRenderRequest,
        base: RasterImage | None = None,
    ) -> RasterImage:
        output = request.output
        if not isinstance(output, ComplexStepOutput):
            raise StepOutputRenderError("Expected complex step output")

        overrides = request.overrides
        config = merge_complex_config(
            self._config.complex,
            overrides.complex if overrides else None,
        )
        if base is None and output.connection is not None:
            base_request = self._complex_base_render_request(request)
            if base_request is not None:
                base = _render_result_to_raster(self._renderer.render(base_request))
        if base is None:
            resolved_output = self._config.subassembly.output.resolve()
            base = _composition_result_to_raster(
                self._image_composer.compose(
                    ImageCompositionRequest(
                        canvas=CanvasSpec(
                            size=resolved_output.pixel_size,
                            background=self._config.subassembly.background,
                            physical_size=resolved_output.physical_size,
                            resolution=resolved_output.resolution,
                        )
                    )
                )
            )

        canvas_size = base.pixel_size
        layers = [
            ImageLayer(
                image=base,
                placement=ImagePlacement(),
            )
        ]
        if output.buffer is not None:
            layers.append(
                self._make_complex_overlay_layer(
                    self._render_buffer_output(
                        StepOutputRenderRequest(
                            output.buffer,
                            overrides,
                            context=StepOutputRenderContext.COMPLEX,
                        )
                    ),
                    config.buffer_overlay,
                    canvas_size,
                )
            )
        if output.repetition is not None:
            layers.append(
                self._make_complex_overlay_layer(
                    self._render_subassembly_repetition_output(
                        StepOutputRenderRequest(
                            output.repetition,
                            overrides,
                            context=StepOutputRenderContext.COMPLEX,
                        )
                    ),
                    config.repetition_overlay,
                    canvas_size,
                )
            )

        result = self._image_composer.compose(
            ImageCompositionRequest(
                canvas=CanvasSpec(
                    size=canvas_size,
                    background=self._config.subassembly.background,
                    physical_size=base.physical_size,
                    resolution=base.resolution,
                ),
                layers=tuple(layers),
            )
        )
        return _composition_result_to_raster(result)

    def _main_assembly_render_request(
        self,
        request: StepOutputRenderRequest,
    ) -> RenderRequest | None:
        output = request.output
        if isinstance(output, SubassemblyStepOutput):
            return self._subassembly_render_request(request)
        if isinstance(output, ComplexStepOutput):
            return self._complex_base_render_request(request)
        return None

    def _complex_base_render_request(
        self,
        request: StepOutputRenderRequest,
    ) -> RenderRequest | None:
        output = request.output
        if not isinstance(output, ComplexStepOutput):
            raise StepOutputRenderError("Expected complex step output")
        if output.connection is None:
            return None

        overrides = request.overrides
        complex_config = merge_complex_config(
            self._config.complex,
            overrides.complex if overrides else None,
        )
        subassembly_config = merge_subassembly_config(
            self._config.subassembly,
            overrides.subassembly if overrides else None,
        )
        base_config = dataclasses.replace(
            subassembly_config,
            framing=_complex_base_framing(
                subassembly_config.framing,
                complex_config.base_margin_ratio,
            ),
        )
        return self._assembly_render_request(
            objects=output.connection.objects,
            styles=output.connection.styles,
            config=base_config,
            framing_objects=request.framing_objects,
            framing=request.framing,
        )

    def _apply_image_frame(
        self,
        image: RasterImage,
        frame,
    ) -> RasterImage:
        if frame is None:
            return image

        result = self._image_composer.compose(
            ImageCompositionRequest(
                canvas=CanvasSpec(
                    size=image.pixel_size,
                    background=RgbaColor(0.0, 0.0, 0.0, 0.0),
                    physical_size=image.physical_size,
                    resolution=image.resolution,
                ),
                layers=(
                    ImageLayer(
                        image=image,
                        frame=frame,
                    ),
                ),
            )
        )
        return _composition_result_to_raster(result)

    def _make_complex_overlay_layer(
        self,
        image: RasterImage,
        config: ComplexStepOverlayConfig,
        canvas_size: ImageSize,
    ) -> ImageLayer:
        target_size = _complex_overlay_target_size(
            image.pixel_size,
            canvas_size,
            config,
        )
        return ImageLayer(
            image=image,
            placement=config.placement,
            target_size=target_size,
        )

    def _make_repetition_tiles(
        self,
        output: SubassemblyRepetitionStepOutput,
        config: SubassemblyRepetitionOutputRenderConfig,
        source: RasterImage | None,
        copy: RasterImage,
    ) -> tuple[ImageTile, ...]:
        if config.presentation == SubassemblyRepetitionPresentation.MULTIPLICATION:
            if source is None:
                raise StepOutputRenderError("Multiplication repetition requires source")
            return (
                ImageTile(
                    image=source,
                    label=_count_label(config.count_label.mode, output.total_count),
                    label_placement=config.count_label.placement,
                ),
            )

        plus = ImageTile(image=self._make_addition_symbol_tile(config))
        if config.presentation == SubassemblyRepetitionPresentation.COUNTED_ADDITION:
            tiles = [
                plus,
                ImageTile(
                    image=copy,
                    label=_count_label(config.count_label.mode, output.copy_count),
                    label_placement=config.count_label.placement,
                ),
            ]
            if source is not None:
                tiles.insert(0, ImageTile(image=source))
            return tuple(tiles)

        if config.presentation == SubassemblyRepetitionPresentation.LOOSE_ADDITION:
            tiles: list[ImageTile] = []
            if source is not None:
                tiles.append(ImageTile(image=source))
            for _ in range(output.copy_count):
                tiles.extend((plus, ImageTile(image=copy)))
            return tuple(tiles)

        raise StepOutputRenderError(
            f"Unsupported repetition presentation {config.presentation!r}"
        )

    def _make_addition_symbol_tile(
        self,
        config: SubassemblyRepetitionOutputRenderConfig,
    ) -> RasterImage:
        tile_size = config.tile_output.resolve().pixel_size
        result = self._image_composer.compose(
            ImageCompositionRequest(
                canvas=CanvasSpec(
                    size=ImageSize(
                        width_px=max(48, config.addition_symbol.style.font_size_px * 2),
                        height_px=max(
                            tile_size.height_px,
                            config.addition_symbol.style.font_size_px,
                        ),
                    ),
                    background=config.collage_background,
                ),
                annotations=(
                    TextAnnotation(
                        text=config.addition_symbol.text,
                        style=config.addition_symbol.style,
                        placement=TextPlacement(anchor=CenterTextAnchor()),
                    ),
                ),
            )
        )
        return _composition_result_to_raster(result)

    def _render_assembly_objects(
        self,
        objects: tuple[AssemblyObjectSnapshot, ...],
        styles: Mapping[BrickInstanceId, RenderStyle],
        config: SubassemblyOutputRenderConfig | SubassemblyRepetitionOutputRenderConfig,
        default_style: RenderStyle | None = None,
        framing_objects: tuple[AssemblyObjectSnapshot, ...] = (),
        framing: CameraFraming | None = None,
    ) -> RasterImage:
        render_result = self._renderer.render(
            self._assembly_render_request(
                objects=objects,
                styles=styles,
                config=config,
                default_style=default_style,
                framing_objects=framing_objects,
                framing=framing,
            )
        )
        return _render_result_to_raster(render_result)

    def _assembly_render_request(
        self,
        *,
        objects: tuple[AssemblyObjectSnapshot, ...],
        styles: Mapping[BrickInstanceId, RenderStyle],
        config: SubassemblyOutputRenderConfig | SubassemblyRepetitionOutputRenderConfig,
        default_style: RenderStyle | None = None,
        framing_objects: tuple[AssemblyObjectSnapshot, ...] = (),
        framing: CameraFraming | None = None,
    ) -> RenderRequest:
        effective_framing = framing or (
            config.framing
            if isinstance(config, SubassemblyOutputRenderConfig)
            else config.tile_framing
        )
        return RenderRequest(
            scene=RenderScene(
                objects=tuple(
                    self._make_render_object(snapshot, styles, default_style)
                    for snapshot in objects
                ),
                background=config.background
                if isinstance(config, SubassemblyOutputRenderConfig)
                else config.tile_background,
            ),
            scene_preset=config.scene_preset,
            output=(
                config.output
                if isinstance(config, SubassemblyOutputRenderConfig)
                else config.tile_output
            ),
            framing=effective_framing,
            environment=config.environment,
            framing_objects=tuple(
                self._make_render_object(snapshot, styles, default_style)
                for snapshot in framing_objects
            ),
        )

    def _make_render_object(
        self,
        snapshot: AssemblyObjectSnapshot,
        styles: Mapping[BrickInstanceId, RenderStyle],
        default_style: RenderStyle | None,
    ) -> RenderObject:
        asset = self._asset_resolver.resolve_asset(snapshot.materialized_brick_id)
        return RenderObject(
            id=snapshot.brick_instance_id.value,
            model=snapshot.model,
            materialization=asset.materialization,
            transform=_compose_transformations(asset.model_offset, snapshot.transform),
            style=styles.get(
                snapshot.brick_instance_id,
                default_style or RenderStyle(),
            ),
        )

    def _make_buffer_tiles(
        self,
        output: BufferStepOutput,
        config: BufferOutputRenderConfig,
        presentation: BufferPresentationConfig,
        tile_output: RenderOutput,
    ) -> tuple[ImageTile, ...]:
        scale_ids = _unique_buffer_materialized_brick_ids(output.items)
        tile_frame = _buffer_tile_frame(presentation)
        if isinstance(output.view, LooseBrickBufferView):
            return tuple(
                ImageTile(
                    image=self._render_materialized_brick_tile(
                        item,
                        config,
                        scale_ids,
                        tile_output,
                    ),
                    frame=tile_frame,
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
                    frame=tile_frame,
                    label=_count_label(presentation.count_label.mode, item.count),
                    label_placement=presentation.count_label.placement,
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
                            transform=asset.model_offset,
                            style=self._config.default_style,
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
            transform=asset.model_offset,
            style=self._config.default_style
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


def _buffer_collage_layout(
    output: BufferStepOutput,
    presentation: BufferPresentationConfig,
) -> CollageLayout:
    if isinstance(presentation, CollageBufferPresentationConfig):
        return _map_buffer_layout(presentation.layout)

    if not isinstance(presentation, FramedTilesBufferPresentationConfig):
        raise StepOutputRenderError(
            f"Unsupported buffer presentation {type(presentation).__name__}"
        )

    layout = presentation.layout
    if isinstance(layout, HorizontalFramedTileLayoutConfig):
        return HorizontalCollageLayout(spacing_px=layout.spacing_px)
    if isinstance(layout, VerticalFramedTileLayoutConfig):
        return VerticalCollageLayout(spacing_px=layout.spacing_px)
    if isinstance(layout, GridFramedTileLayoutConfig):
        return GridCollageLayout(
            columns=_framed_tile_grid_columns(output, presentation),
            spacing_px=layout.spacing_px,
        )

    raise StepOutputRenderError(
        f"Unsupported framed tile layout {type(layout).__name__}"
    )


def _compose_transformations(
    first: Transformation,
    *others: Transformation,
) -> Transformation:
    return _TRANSFORMATION_PREPROCESSOR.compose(first, *others)


def _buffer_tile_output(
    output: BufferStepOutput,
    config: BufferOutputRenderConfig,
    presentation: BufferPresentationConfig,
) -> RenderOutput:
    if config.tile_output is not None:
        return config.tile_output

    canvas = _collage_canvas(presentation)
    if canvas is None:
        raise StepOutputRenderError(
            "Buffer tile output must be configured when no fixed collage output exists"
        )

    padding = _collage_padding(presentation)
    content_width = canvas.size.width_px - padding.left_px - padding.right_px
    content_height = canvas.size.height_px - padding.top_px - padding.bottom_px
    if content_width <= 0 or content_height <= 0:
        raise StepOutputRenderError("Buffer collage padding leaves no tile area")

    tile_count = _buffer_tile_count(output)
    if isinstance(presentation, FramedTilesBufferPresentationConfig):
        width_px, height_px = _framed_tile_size(
            tile_count,
            presentation,
            content_width,
            content_height,
        )
        return PixelRenderOutput(ImageSize(width_px=width_px, height_px=height_px))

    width_px, height_px = _layout_cell_size(
        presentation.layout,
        tile_count,
        content_width,
        content_height,
    )
    return PixelRenderOutput(ImageSize(width_px=width_px, height_px=height_px))


def _framed_tile_size(
    tile_count: int,
    presentation: FramedTilesBufferPresentationConfig,
    content_width: int,
    content_height: int,
) -> tuple[int, int]:
    layout = presentation.layout
    if isinstance(layout, HorizontalFramedTileLayoutConfig):
        cell_size = _spaced_cell_size(
            total_width=content_width,
            total_height=content_height,
            columns=tile_count,
            rows=1,
            spacing_px=layout.spacing_px,
        )
        return _square_cell_size(cell_size)

    if isinstance(layout, VerticalFramedTileLayoutConfig):
        cell_size = _spaced_cell_size(
            total_width=content_width,
            total_height=content_height,
            columns=1,
            rows=tile_count,
            spacing_px=layout.spacing_px,
        )
        return _square_cell_size(cell_size)

    if isinstance(layout, GridFramedTileLayoutConfig):
        columns = _best_grid_columns(
            tile_count=tile_count,
            content_width=content_width,
            content_height=content_height,
            spacing_px=layout.spacing_px,
        )
        rows = (tile_count + columns - 1) // columns
        return _square_cell_size(
            _spaced_cell_size(
                total_width=content_width,
                total_height=content_height,
                columns=columns,
                rows=rows,
                spacing_px=layout.spacing_px,
            ),
        )

    raise StepOutputRenderError(
        f"Unsupported framed tile layout {type(layout).__name__}"
    )


def _framed_tile_grid_columns(
    output: BufferStepOutput,
    presentation: FramedTilesBufferPresentationConfig,
) -> int:
    tile_count = _buffer_tile_count(output)
    canvas = _collage_canvas(presentation)
    if canvas is None:
        return max(1, round(tile_count**0.5))

    padding = _collage_padding(presentation)
    content_width = canvas.size.width_px - padding.left_px - padding.right_px
    content_height = canvas.size.height_px - padding.top_px - padding.bottom_px
    if content_width <= 0 or content_height <= 0:
        raise StepOutputRenderError("Buffer collage padding leaves no tile area")

    layout = presentation.layout
    if not isinstance(layout, GridFramedTileLayoutConfig):
        raise StepOutputRenderError("Expected framed tile grid layout")
    return _best_grid_columns(
        tile_count=tile_count,
        content_width=content_width,
        content_height=content_height,
        spacing_px=layout.spacing_px,
    )


def _best_grid_columns(
    *,
    tile_count: int,
    content_width: int,
    content_height: int,
    spacing_px: int,
) -> int:
    content_aspect = content_width / content_height
    best: tuple[int, float, int] | None = None
    best_columns = 1
    for columns in range(1, tile_count + 1):
        rows = (tile_count + columns - 1) // columns
        try:
            cell_size = _spaced_cell_size(
                total_width=content_width,
                total_height=content_height,
                columns=columns,
                rows=rows,
                spacing_px=spacing_px,
            )
        except StepOutputRenderError:
            continue
        width_px, height_px = _square_cell_size(cell_size)
        used_width = columns * width_px + (columns - 1) * spacing_px
        used_height = rows * height_px + (rows - 1) * spacing_px
        used_aspect = used_width / used_height
        score = (
            width_px * height_px,
            -abs(used_aspect - content_aspect),
            columns,
        )
        if best is None or score > best:
            best = score
            best_columns = columns

    if best is None:
        raise StepOutputRenderError("Buffer layout leaves no tile area")
    return best_columns


def _square_cell_size(cell_size: tuple[int, int]) -> tuple[int, int]:
    max_width, max_height = cell_size
    size_px = min(max_width, max_height)
    if size_px <= 0:
        raise StepOutputRenderError("Buffer layout leaves no tile area")
    return size_px, size_px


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


def _collage_canvas(config: BufferPresentationConfig) -> CanvasSpec | None:
    if config.collage_output is None:
        return None

    resolved_output = config.collage_output.resolve()
    return CanvasSpec(
        size=resolved_output.pixel_size,
        background=config.collage_background,
        physical_size=resolved_output.physical_size,
        resolution=resolved_output.resolution,
    )


def _collage_padding(config: BufferPresentationConfig) -> PixelPadding:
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


def _buffer_tile_frame(config: BufferPresentationConfig):
    if isinstance(config, CollageBufferPresentationConfig):
        return None
    if isinstance(config, FramedTilesBufferPresentationConfig):
        return config.tile.frame
    raise StepOutputRenderError(
        f"Unsupported buffer presentation {type(config).__name__}"
    )


def _buffer_presentation_frame(config: BufferPresentationConfig):
    if isinstance(
        config,
        CollageBufferPresentationConfig | FramedTilesBufferPresentationConfig,
    ):
        return config.frame
    raise StepOutputRenderError(
        f"Unsupported buffer presentation {type(config).__name__}"
    )


def _buffer_content_anchor(config: BufferPresentationConfig):
    if isinstance(config, CollageBufferPresentationConfig):
        return CenterImageAnchor()
    if not isinstance(config, FramedTilesBufferPresentationConfig):
        raise StepOutputRenderError(
            f"Unsupported buffer presentation {type(config).__name__}"
        )

    layout = config.layout
    if isinstance(layout, HorizontalFramedTileLayoutConfig):
        if layout.vertical_alignment == BufferTileVerticalAlignment.TOP:
            return TopCenterImageAnchor()
        if layout.vertical_alignment == BufferTileVerticalAlignment.CENTER:
            return CenterImageAnchor()
        if layout.vertical_alignment == BufferTileVerticalAlignment.BOTTOM:
            return BottomCenterImageAnchor()
        if layout.vertical_alignment == BufferTileVerticalAlignment.STRETCH:
            return CenterImageAnchor()

    if isinstance(layout, VerticalFramedTileLayoutConfig):
        if layout.horizontal_alignment == BufferTileHorizontalAlignment.LEFT:
            return CenterLeftImageAnchor()
        if layout.horizontal_alignment == BufferTileHorizontalAlignment.CENTER:
            return CenterImageAnchor()
        if layout.horizontal_alignment == BufferTileHorizontalAlignment.RIGHT:
            return CenterRightImageAnchor()
        if layout.horizontal_alignment == BufferTileHorizontalAlignment.STRETCH:
            return CenterImageAnchor()

    if isinstance(layout, GridFramedTileLayoutConfig):
        return _grid_content_anchor(
            layout.horizontal_alignment,
            layout.vertical_alignment,
        )

    raise StepOutputRenderError(
        f"Unsupported framed tile layout {type(layout).__name__}"
    )


def _buffer_content_horizontal_alignment(config: BufferPresentationConfig):
    if isinstance(config, CollageBufferPresentationConfig):
        return None
    if not isinstance(config, FramedTilesBufferPresentationConfig):
        raise StepOutputRenderError(
            f"Unsupported buffer presentation {type(config).__name__}"
        )

    layout = config.layout
    if isinstance(
        layout,
        HorizontalFramedTileLayoutConfig
        | VerticalFramedTileLayoutConfig
        | GridFramedTileLayoutConfig,
    ):
        return _collage_horizontal_alignment(layout.horizontal_alignment)

    raise StepOutputRenderError(
        f"Unsupported framed tile layout {type(layout).__name__}"
    )


def _buffer_content_vertical_alignment(config: BufferPresentationConfig):
    if isinstance(config, CollageBufferPresentationConfig):
        return None
    if not isinstance(config, FramedTilesBufferPresentationConfig):
        raise StepOutputRenderError(
            f"Unsupported buffer presentation {type(config).__name__}"
        )

    layout = config.layout
    if isinstance(
        layout,
        HorizontalFramedTileLayoutConfig
        | VerticalFramedTileLayoutConfig
        | GridFramedTileLayoutConfig,
    ):
        return _collage_vertical_alignment(layout.vertical_alignment)

    raise StepOutputRenderError(
        f"Unsupported framed tile layout {type(layout).__name__}"
    )


def _collage_horizontal_alignment(
    alignment: BufferTileHorizontalAlignment,
) -> CollageHorizontalAlignment:
    if alignment == BufferTileHorizontalAlignment.LEFT:
        return CollageHorizontalAlignment.LEFT
    if alignment == BufferTileHorizontalAlignment.CENTER:
        return CollageHorizontalAlignment.CENTER
    if alignment == BufferTileHorizontalAlignment.RIGHT:
        return CollageHorizontalAlignment.RIGHT
    if alignment == BufferTileHorizontalAlignment.STRETCH:
        return CollageHorizontalAlignment.STRETCH
    raise StepOutputRenderError("Unsupported framed tile horizontal alignment")


def _collage_vertical_alignment(
    alignment: BufferTileVerticalAlignment,
) -> CollageVerticalAlignment:
    if alignment == BufferTileVerticalAlignment.TOP:
        return CollageVerticalAlignment.TOP
    if alignment == BufferTileVerticalAlignment.CENTER:
        return CollageVerticalAlignment.CENTER
    if alignment == BufferTileVerticalAlignment.BOTTOM:
        return CollageVerticalAlignment.BOTTOM
    if alignment == BufferTileVerticalAlignment.STRETCH:
        return CollageVerticalAlignment.STRETCH
    raise StepOutputRenderError("Unsupported framed tile vertical alignment")


def _grid_content_anchor(
    horizontal_alignment: BufferTileHorizontalAlignment,
    vertical_alignment: BufferTileVerticalAlignment,
):
    if horizontal_alignment == BufferTileHorizontalAlignment.STRETCH:
        horizontal_alignment = BufferTileHorizontalAlignment.CENTER
    if vertical_alignment == BufferTileVerticalAlignment.STRETCH:
        vertical_alignment = BufferTileVerticalAlignment.CENTER
    if vertical_alignment == BufferTileVerticalAlignment.TOP:
        if horizontal_alignment == BufferTileHorizontalAlignment.LEFT:
            return TopLeftImageAnchor()
        if horizontal_alignment == BufferTileHorizontalAlignment.CENTER:
            return TopCenterImageAnchor()
        if horizontal_alignment == BufferTileHorizontalAlignment.RIGHT:
            return TopRightImageAnchor()
    if vertical_alignment == BufferTileVerticalAlignment.CENTER:
        if horizontal_alignment == BufferTileHorizontalAlignment.LEFT:
            return CenterLeftImageAnchor()
        if horizontal_alignment == BufferTileHorizontalAlignment.CENTER:
            return CenterImageAnchor()
        if horizontal_alignment == BufferTileHorizontalAlignment.RIGHT:
            return CenterRightImageAnchor()
    if vertical_alignment == BufferTileVerticalAlignment.BOTTOM:
        if horizontal_alignment == BufferTileHorizontalAlignment.LEFT:
            return BottomLeftImageAnchor()
        if horizontal_alignment == BufferTileHorizontalAlignment.CENTER:
            return BottomCenterImageAnchor()
        if horizontal_alignment == BufferTileHorizontalAlignment.RIGHT:
            return BottomRightImageAnchor()
    raise StepOutputRenderError("Unsupported framed tile alignment")


def _complex_overlay_target_size(
    image_size: ImageSize,
    canvas_size: ImageSize,
    config: ComplexStepOverlayConfig,
) -> ImageSize:
    width_px = max(1, round(canvas_size.width_px * config.scale))
    if config.aspect_ratio is None:
        height_px = max(1, round(width_px * image_size.height_px / image_size.width_px))
    else:
        height_px = max(1, round(width_px / config.aspect_ratio))

    max_height = max(1, round(canvas_size.height_px * config.scale))
    if height_px > max_height:
        height_px = max_height
        width_px = (
            max(1, round(height_px * config.aspect_ratio))
            if config.aspect_ratio is not None
            else max(1, round(height_px * image_size.width_px / image_size.height_px))
        )

    if config.aspect_ratio is not None:
        return _fit_image_size_to_box(image_size, width_px, height_px)
    return ImageSize(width_px=width_px, height_px=height_px)


def _fit_image_size_to_box(
    image_size: ImageSize,
    box_width_px: int,
    box_height_px: int,
) -> ImageSize:
    width_px = max(1, box_width_px)
    height_px = max(1, round(width_px * image_size.height_px / image_size.width_px))
    if height_px > box_height_px:
        height_px = max(1, box_height_px)
        width_px = max(1, round(height_px * image_size.width_px / image_size.height_px))
    return ImageSize(width_px=width_px, height_px=height_px)


def _unique_buffer_materialized_brick_ids(
    items: tuple[BufferedBrickItem, ...],
) -> tuple[MaterializedBrickAssetReference, ...]:
    return tuple(dict.fromkeys(item.materialized_brick_id for item in items))


def _complex_base_framing(
    framing,
    margin_ratio: float,
) -> FitCameraFraming:
    if isinstance(framing, FitCameraFraming):
        return FitCameraFraming(
            target=framing.target,
            margin_ratio=margin_ratio,
        )
    return FitCameraFraming(
        target=FrameVisibleObjects(),
        margin_ratio=margin_ratio,
    )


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
    if mode == CountLabelMode.ALWAYS:
        return f"x {count}"

    if mode == CountLabelMode.ONLY_MULTIPLE:
        return f"x {count}" if count > 1 else None

    raise StepOutputRenderError(f"Unsupported count label mode {mode!r}")


def _repetition_uses_source_tile(
    config: SubassemblyRepetitionOutputRenderConfig,
) -> bool:
    if config.presentation == SubassemblyRepetitionPresentation.MULTIPLICATION:
        return True

    return not config.hide_original


def _repetition_collage_canvas(
    config: SubassemblyRepetitionOutputRenderConfig,
) -> CanvasSpec | None:
    if config.collage_output is None:
        return None
    resolved = config.collage_output.resolve()
    return CanvasSpec(
        size=resolved.pixel_size,
        background=config.collage_background,
        physical_size=resolved.physical_size,
        resolution=resolved.resolution,
    )


class DefaultStepOutputRenderSession(StepOutputRenderSession):
    """
    Stateful renderer for a sequence of main assembly step outputs.
    """

    def __init__(
        self,
        *,
        renderer_session: RendererSession,
        initial_request: RenderRequest,
        owner: DefaultStepOutputRenderer,
    ) -> None:
        self._renderer_session = renderer_session
        self._previous_request: RenderRequest | None = initial_request
        self._owner = owner

    def render(self, request: StepOutputRenderRequest) -> RasterImage | None:
        """
        Render one output by applying a main-assembly render-scene delta.
        """
        render_request = self._owner._main_assembly_render_request(request)
        if render_request is None:
            return self._owner.render(request)
        self._apply(render_request)
        base = _render_result_to_raster(self._renderer_session.render())
        if isinstance(request.output, ComplexStepOutput):
            return self._owner._render_complex_output(request, base=base)
        return base

    def close(self) -> None:
        """
        Release backend session resources.
        """
        self._renderer_session.close()

    def _apply(self, request: RenderRequest) -> None:
        delta = diff_render_requests(self._previous_request, request)
        self._renderer_session.apply(delta)
        self._previous_request = request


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
