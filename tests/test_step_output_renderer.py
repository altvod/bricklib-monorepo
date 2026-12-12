import dataclasses
import decimal
import unittest

from bricklib_core.colors.model import RgbaColor, RgbColor
from bricklib_core.geometry.primitives.quantity import Distance, DistanceUnit, Number
from bricklib_core.geometry.primitives.transformation import (
    IdentityStep,
    Transformation,
    TranslationStep,
)
from bricklib_core.geometry.primitives.vector import DirectionVector, DistanceVector
from bricklib_core.ids.assembly import BrickInstanceId
from bricklib_core.ids.asset_library import MaterialId, MaterializedBrickId
from bricklib_core.models.reference import FileModelReference, ModelReference
from bricklib_manuals.buffer import BufferedBrickItem
from bricklib_manuals.output import (
    AssemblyObjectSnapshot,
    BufferStepOutput,
    ComplexStepOutput,
    CountedBrickTypeBufferView,
    GridBufferLayout,
    HorizontalBufferLayout,
    LooseBrickBufferView,
    NoStepOutput,
    SubassemblyRepetitionStepOutput,
    SubassemblyStepOutput,
)
from bricklib_manuals.rendering.assets import StepRenderAsset, StepRenderAssetResolver
from bricklib_manuals.rendering.config import (
    BufferOutputRenderConfig,
    BufferOutputRenderOverrides,
    BufferTileScaleMode,
    BufferTileStyleConfig,
    BufferTileVerticalAlignment,
    CollageBufferPresentationConfig,
    ComplexStepOutputRenderConfig,
    ComplexStepOverlayConfig,
    CountLabelConfig,
    CountLabelMode,
    FramedTilesBufferPresentationConfig,
    HorizontalFramedTileLayoutConfig,
    StepOutputRendererConfig,
    SubassemblyOutputRenderConfig,
    SubassemblyOutputRenderOverrides,
    SubassemblyRepetitionOutputRenderConfig,
    SubassemblyRepetitionPresentation,
)
from bricklib_manuals.rendering.renderer import DefaultStepOutputRenderer
from bricklib_manuals.rendering.request import (
    StepOutputRenderOverrides,
    StepOutputRenderRequest,
)
from bricklib_rendering.camera import DirectionalCamera
from bricklib_rendering.composition.composer import ImageComposer
from bricklib_rendering.composition.model import (
    BorderLineStyle,
    BottomLeftTextAnchor,
    BottomRightImageAnchor,
    CanvasSpec,
    CollageContentFitMode,
    CollageHorizontalAlignment,
    CollageVerticalAlignment,
    CornerShape,
    GridCollageLayout,
    HorizontalCollageLayout,
    ImageCollageRequest,
    ImageCompositionRequest,
    ImageCompositionResult,
    ImageLayerBorder,
    ImageLayerCorners,
    ImageLayerFrame,
    ImagePlacement,
    RasterImage,
    TextPlacement,
    TextStyle,
    TopCenterImageAnchor,
    TopLeftImageAnchor,
)
from bricklib_rendering.framing import (
    FitCameraFraming,
    FrameObjects,
    FrameVisibleObjects,
    ResolvedOrthographicCameraFrame,
)
from bricklib_rendering.incremental import RenderSceneDelta
from bricklib_rendering.lighting import AmbientLight
from bricklib_rendering.materialization import SingleRenderMaterial
from bricklib_rendering.output import ImageSize, PixelPadding, PixelRenderOutput
from bricklib_rendering.renderer import Renderer, RendererSession
from bricklib_rendering.result import RenderResult
from bricklib_rendering.scene import (
    FloorSettings,
    RenderEnvironment,
    RenderRequest,
    RenderStyle,
    ScenePreset,
    ShadowSettings,
    Transparent,
)


class FakeRenderer(Renderer):
    """
    Renderer test double that records requests and returns unique raster bytes.
    """

    def __init__(self) -> None:
        self.requests: list[RenderRequest] = []
        self.camera_frame_requests: list[RenderRequest] = []

    def render(self, request: RenderRequest) -> RenderResult:
        """
        Record the request and return a small fake render result.
        """
        self.requests.append(request)
        resolved_output = request.output.resolve()
        return RenderResult(
            image=f"render-{len(self.requests)}".encode(),
            mime_type="image/png",
            pixel_size=resolved_output.pixel_size,
            physical_size=resolved_output.physical_size,
            resolution=resolved_output.resolution,
        )

    def resolve_camera_frame(
        self,
        request: RenderRequest,
    ) -> ResolvedOrthographicCameraFrame:
        """
        Record the camera-frame request and return a fixed fake frame.
        """
        self.camera_frame_requests.append(request)
        return ResolvedOrthographicCameraFrame(
            eye=(0, -100, 50),
            target=(0, 0, 0),
            up=(0, 0, 1),
            xmag=10,
            ymag=8,
            znear=0.01,
            zfar=1000,
        )


class SessionRecordingRenderer(FakeRenderer):
    """
    Renderer test double that records stateful render sessions.
    """

    def __init__(self) -> None:
        super().__init__()
        self.begin_requests: list[RenderRequest] = []
        self.sessions: list[RecordingRendererSession] = []

    def begin_session(self, request: RenderRequest) -> RendererSession:
        """
        Begin a fake render session and record the initial request.
        """
        self.begin_requests.append(request)
        session = RecordingRendererSession(request)
        self.sessions.append(session)
        return session


class RecordingRendererSession(RendererSession):
    """
    Renderer session test double that records deltas and returns unique rasters.
    """

    def __init__(self, request: RenderRequest) -> None:
        self.initial_request = request
        self.deltas: list[RenderSceneDelta] = []
        self.render_count = 0
        self.closed = False

    def apply(self, delta: RenderSceneDelta) -> None:
        """
        Record one render-scene delta.
        """
        self.deltas.append(delta)

    def render(self) -> RenderResult:
        """
        Return a fake session render result.
        """
        self.render_count += 1
        resolved_output = self.initial_request.output.resolve()
        return RenderResult(
            image=f"session-render-{self.render_count}".encode(),
            mime_type="image/png",
            pixel_size=resolved_output.pixel_size,
            physical_size=resolved_output.physical_size,
            resolution=resolved_output.resolution,
        )

    def close(self) -> None:
        """
        Record session closure.
        """
        self.closed = True


class FakeImageComposer(ImageComposer):
    """
    Image-composer test double that records composition requests.
    """

    def __init__(self) -> None:
        self.composition_requests: list[ImageCompositionRequest] = []
        self.collage_requests: list[ImageCollageRequest] = []

    def compose(
        self,
        request: ImageCompositionRequest,
    ) -> ImageCompositionResult:
        """
        Record a composition request and return fake image bytes.
        """
        self.composition_requests.append(request)
        return ImageCompositionResult(
            image=f"compose-{len(self.composition_requests)}".encode(),
            mime_type="image/png",
            pixel_size=request.canvas.size,
            physical_size=request.canvas.physical_size,
            resolution=request.canvas.resolution,
        )

    def compose_collage(
        self,
        request: ImageCollageRequest,
    ) -> ImageCompositionResult:
        """
        Record a collage request and return fake image bytes.
        """
        self.collage_requests.append(request)
        return ImageCompositionResult(
            image=f"collage-{len(self.collage_requests)}".encode(),
            mime_type="image/png",
            pixel_size=ImageSize(320, 240),
        )


class FakeAssetResolver(StepRenderAssetResolver):
    """
    Resolves materialized brick IDs from an in-memory asset map.
    """

    def __init__(self, assets: dict[MaterializedBrickId, StepRenderAsset]) -> None:
        self.assets = dict(assets)
        self.calls: list[MaterializedBrickId] = []

    def resolve_asset(
        self,
        materialized_brick_id: MaterializedBrickId,
    ) -> StepRenderAsset:
        """
        Resolve assets and record the lookup.
        """
        self.calls.append(materialized_brick_id)
        return self.assets[materialized_brick_id]


class StepOutputRendererTest(unittest.TestCase):
    def setUp(self) -> None:
        self.block_id = MaterializedBrickId("block")
        self.connector_id = MaterializedBrickId("connector")
        self.default_scene_preset = self._scene_preset("default")
        self.alt_scene_preset = self._scene_preset("alt")
        self.assets = {
            self.block_id: StepRenderAsset(
                model=FileModelReference("assets/block.3mf"),
                materialization=SingleRenderMaterial(MaterialId("blue")),
            ),
            self.connector_id: StepRenderAsset(
                model=FileModelReference("assets/connector.3mf"),
                materialization=SingleRenderMaterial(MaterialId("orange")),
            ),
        }
        self.renderer = FakeRenderer()
        self.image_composer = FakeImageComposer()
        self.asset_resolver = FakeAssetResolver(self.assets)
        self.assembly_environment = RenderEnvironment(
            shadows=ShadowSettings(enabled=True)
        )
        self.buffer_environment = RenderEnvironment(
            shadows=ShadowSettings(enabled=False)
        )
        self.repetition_environment = RenderEnvironment(
            shadows=ShadowSettings(enabled=True),
            floor=FloorSettings(enabled=True, color=RgbColor(0.8, 0.9, 1.0)),
        )
        self.default_style = RenderStyle(emphasis=Transparent(0.6))
        self.config = StepOutputRendererConfig(
            subassembly=SubassemblyOutputRenderConfig(
                scene_preset=self.default_scene_preset,
                output=PixelRenderOutput(ImageSize(100, 80)),
                background=RgbaColor(0.9, 0.9, 0.9),
                environment=self.assembly_environment,
            ),
            buffer=BufferOutputRenderConfig(
                scene_preset=self.default_scene_preset,
                tile_output=PixelRenderOutput(ImageSize(48, 48)),
                tile_background=RgbaColor(1.0, 1.0, 1.0),
                tile_scale_mode=BufferTileScaleMode.FIT_EACH,
                environment=self.buffer_environment,
            ),
            subassembly_repetition=(
                SubassemblyRepetitionOutputRenderConfig(
                    scene_preset=self.default_scene_preset,
                    tile_output=PixelRenderOutput(ImageSize(120, 90)),
                    tile_background=RgbaColor(0.95, 0.95, 0.95),
                    environment=self.repetition_environment,
                )
            ),
            default_style=self.default_style,
        )
        self.step_renderer = DefaultStepOutputRenderer(
            renderer=self.renderer,
            image_composer=self.image_composer,
            asset_resolver=self.asset_resolver,
            config=self.config,
        )

    def test_no_step_output_returns_no_image(self) -> None:
        result = self.step_renderer.render(StepOutputRenderRequest(NoStepOutput()))

        self.assertIsNone(result)
        self.assertEqual(self.renderer.requests, [])
        self.assertEqual(self.image_composer.collage_requests, [])

    def test_renders_subsubassembly_output_with_overrides(self) -> None:
        style = RenderStyle(emphasis=Transparent(0.4))
        snapshot = self._snapshot(
            brick_instance_id=BrickInstanceId("brick-1"),
            materialized_brick_id=self.block_id,
            model=FileModelReference("snapshots/block.3mf"),
        )
        framing = FitCameraFraming(FrameVisibleObjects(), margin_ratio=0.2)
        output_override = PixelRenderOutput(ImageSize(160, 120))

        result = self.step_renderer.render(
            StepOutputRenderRequest(
                SubassemblyStepOutput(
                    subassembly_name="main",
                    objects=(snapshot,),
                    styles={BrickInstanceId("brick-1"): style},
                ),
                overrides=StepOutputRenderOverrides(
                    subassembly=SubassemblyOutputRenderOverrides(
                        scene_preset=self.alt_scene_preset,
                        output=output_override,
                        background=RgbaColor(0.2, 0.3, 0.4),
                        framing=framing,
                    )
                ),
            )
        )

        self.assertIsInstance(result, RasterImage)
        self.assertEqual(result.image, b"render-1")
        self.assertEqual(len(self.renderer.requests), 1)

        request = self.renderer.requests[0]
        self.assertEqual(request.scene.background, RgbaColor(0.2, 0.3, 0.4))
        self.assertEqual(request.scene_preset, self.alt_scene_preset)
        self.assertEqual(request.output, output_override)
        self.assertEqual(request.framing, framing)
        self.assertEqual(request.environment, self.assembly_environment)
        self.assertEqual(len(request.scene.objects), 1)

        render_object = request.scene.objects[0]
        self.assertEqual(render_object.id, "brick-1")
        self.assertEqual(render_object.model, FileModelReference("snapshots/block.3mf"))
        self.assertEqual(
            render_object.materialization,
            self.assets[self.block_id].materialization,
        )
        self.assertEqual(render_object.transform, Transformation((IdentityStep(),)))
        self.assertEqual(render_object.style, style)

    def test_applies_asset_model_offsets_to_manual_render_objects(self) -> None:
        offset = self._translation_transform("4", "0", "0")
        placement = self._translation_transform("0", "5", "0")
        self.asset_resolver.assets[self.block_id] = StepRenderAsset(
            model=FileModelReference("assets/block.3mf"),
            materialization=SingleRenderMaterial(MaterialId("blue")),
            model_offset=offset,
        )
        snapshot = AssemblyObjectSnapshot(
            brick_instance_id=BrickInstanceId("brick-1"),
            materialized_brick_id=self.block_id,
            model=FileModelReference("snapshots/block.3mf"),
            transform=placement,
        )

        self.step_renderer.render(
            StepOutputRenderRequest(
                SubassemblyStepOutput(
                    subassembly_name="main",
                    objects=(snapshot,),
                )
            )
        )

        self.assertEqual(
            self.renderer.requests[0].scene.objects[0].transform,
            Transformation((*offset.steps, *placement.steps)),
        )

        self.renderer.requests.clear()
        self.step_renderer.render(
            StepOutputRenderRequest(
                BufferStepOutput(
                    items=(BufferedBrickItem(self.block_id, 1),),
                    view=LooseBrickBufferView(),
                )
            )
        )

        self.assertEqual(
            self.renderer.requests[0].scene.objects[0].transform,
            offset,
        )

        self.renderer.requests.clear()
        self.step_renderer.render(
            StepOutputRenderRequest(
                BufferStepOutput(
                    items=(BufferedBrickItem(self.block_id, 1),),
                    view=LooseBrickBufferView(),
                ),
                overrides=StepOutputRenderOverrides(
                    buffer=BufferOutputRenderOverrides(
                        tile_scale_mode=BufferTileScaleMode.SAME_SCALE_STEP,
                    )
                ),
            )
        )

        self.assertEqual(
            self.renderer.requests[0].scene.objects[0].transform,
            offset,
        )

    def test_resolves_subassembly_camera_frame_with_framing_objects(self) -> None:
        visible = self._snapshot(
            brick_instance_id=BrickInstanceId("visible"),
            materialized_brick_id=self.block_id,
            model=FileModelReference("snapshots/block.3mf"),
        )
        anchor = self._snapshot(
            brick_instance_id=BrickInstanceId("anchor"),
            materialized_brick_id=self.connector_id,
            model=FileModelReference("snapshots/connector.3mf"),
        )
        framing = FitCameraFraming(FrameVisibleObjects(), margin_ratio=0.2)

        frame = self.step_renderer.resolve_camera_frame(
            StepOutputRenderRequest(
                output=SubassemblyStepOutput(
                    subassembly_name="main",
                    objects=(visible,),
                ),
                framing_objects=(anchor,),
                framing=framing,
            )
        )

        self.assertIsNotNone(frame)
        self.assertEqual(len(self.renderer.camera_frame_requests), 1)
        request = self.renderer.camera_frame_requests[0]
        self.assertEqual(request.framing, framing)
        self.assertEqual(len(request.scene.objects), 1)
        self.assertEqual(request.scene.objects[0].id, "visible")
        self.assertEqual(len(request.framing_objects), 1)
        self.assertEqual(request.framing_objects[0].id, "anchor")

    def test_renders_counted_buffer_as_labeled_collage(self) -> None:
        tile_output = PixelRenderOutput(ImageSize(64, 64))
        padding = PixelPadding(top_px=4, right_px=5, bottom_px=6, left_px=7)

        step_renderer = DefaultStepOutputRenderer(
            renderer=self.renderer,
            image_composer=self.image_composer,
            asset_resolver=self.asset_resolver,
            config=dataclasses.replace(
                self.config,
                buffer=dataclasses.replace(
                    self.config.buffer,
                    presentation=CollageBufferPresentationConfig(
                        layout=GridBufferLayout(columns=2, spacing_px=9)
                    ),
                ),
            ),
        )

        result = step_renderer.render(
            StepOutputRenderRequest(
                BufferStepOutput(
                    items=(
                        BufferedBrickItem(self.block_id, 3),
                        BufferedBrickItem(self.connector_id, 1),
                    ),
                    view=CountedBrickTypeBufferView(),
                ),
                overrides=StepOutputRenderOverrides(
                    buffer=BufferOutputRenderOverrides(
                        scene_preset=self.alt_scene_preset,
                        tile_output=tile_output,
                        tile_background=RgbaColor(0.8, 0.85, 0.9),
                        collage_background=RgbaColor(0.1, 0.1, 0.1),
                        collage_padding=padding,
                    )
                ),
            )
        )

        self.assertIsInstance(result, RasterImage)
        self.assertEqual(result.image, b"collage-1")
        self.assertEqual(len(self.renderer.requests), 2)
        self.assertEqual(self.renderer.requests[0].scene_preset, self.alt_scene_preset)
        self.assertEqual(self.renderer.requests[0].output, tile_output)
        self.assertEqual(self.renderer.requests[0].environment, self.buffer_environment)
        self.assertEqual(
            self.renderer.requests[0].scene.objects[0].style,
            self.default_style,
        )
        self.assertEqual(self.renderer.requests[1].environment, self.buffer_environment)
        self.assertEqual(
            self.renderer.requests[0].scene.background,
            RgbaColor(0.8, 0.85, 0.9),
        )
        self.assertEqual(
            self.renderer.requests[0].scene.objects[0].model,
            self.assets[self.block_id].model,
        )
        self.assertEqual(
            self.renderer.requests[1].scene.objects[0].model,
            self.assets[self.connector_id].model,
        )

        collage_request = self.image_composer.collage_requests[0]
        self.assertIsInstance(collage_request.layout, GridCollageLayout)
        self.assertEqual(collage_request.layout.columns, 2)
        self.assertEqual(collage_request.layout.spacing_px, 9)
        self.assertEqual(collage_request.background, RgbaColor(0.1, 0.1, 0.1))
        self.assertEqual(collage_request.padding, padding)
        self.assertEqual([tile.label for tile in collage_request.tiles], ["x 3", None])
        self.assertEqual(
            [tile.image.image for tile in collage_request.tiles],
            [b"render-1", b"render-2"],
        )

    def test_counted_buffer_label_modes_control_labels(self) -> None:
        for mode, expected_labels in (
            (CountLabelMode.ALWAYS, ["x 3", "x 1"]),
            (CountLabelMode.ONLY_MULTIPLE, ["x 3", None]),
        ):
            with self.subTest(mode=mode):
                renderer = FakeRenderer()
                image_composer = FakeImageComposer()
                step_renderer = DefaultStepOutputRenderer(
                    renderer=renderer,
                    image_composer=image_composer,
                    asset_resolver=self.asset_resolver,
                    config=StepOutputRendererConfig(
                        subassembly=self.config.subassembly,
                        buffer=BufferOutputRenderConfig(
                            scene_preset=self.config.buffer.scene_preset,
                            tile_output=self.config.buffer.tile_output,
                            tile_background=self.config.buffer.tile_background,
                            tile_scale_mode=self.config.buffer.tile_scale_mode,
                            presentation=CollageBufferPresentationConfig(
                                count_label=CountLabelConfig(mode=mode),
                            ),
                        ),
                        subassembly_repetition=(self.config.subassembly_repetition),
                    ),
                )

                step_renderer.render(
                    StepOutputRenderRequest(
                        BufferStepOutput(
                            items=(
                                BufferedBrickItem(self.block_id, 3),
                                BufferedBrickItem(self.connector_id, 1),
                            ),
                            view=CountedBrickTypeBufferView(),
                        )
                    )
                )

                collage_request = image_composer.collage_requests[0]
                self.assertEqual(
                    [tile.label for tile in collage_request.tiles],
                    expected_labels,
                )

    def test_counted_buffer_uses_configured_label_style_and_placement(self) -> None:
        label_style = TextStyle(RgbaColor(0.2, 0.3, 0.4), font_size_px=31)
        label_placement = TextPlacement(
            anchor=BottomLeftTextAnchor(),
            offset_x_px=7,
            offset_y_px=-8,
        )
        step_renderer = DefaultStepOutputRenderer(
            renderer=self.renderer,
            image_composer=self.image_composer,
            asset_resolver=self.asset_resolver,
            config=StepOutputRendererConfig(
                subassembly=self.config.subassembly,
                buffer=BufferOutputRenderConfig(
                    scene_preset=self.default_scene_preset,
                    tile_output=PixelRenderOutput(ImageSize(48, 48)),
                    tile_background=RgbaColor(1.0, 1.0, 1.0),
                    tile_scale_mode=BufferTileScaleMode.FIT_EACH,
                    presentation=CollageBufferPresentationConfig(
                        count_label=CountLabelConfig(
                            mode=CountLabelMode.ALWAYS,
                            style=label_style,
                            placement=label_placement,
                        ),
                    ),
                ),
                subassembly_repetition=(self.config.subassembly_repetition),
            ),
        )

        step_renderer.render(
            StepOutputRenderRequest(
                BufferStepOutput(
                    items=(BufferedBrickItem(self.block_id, 2),),
                    view=CountedBrickTypeBufferView(),
                )
            )
        )

        collage_request = self.image_composer.collage_requests[0]
        self.assertEqual(collage_request.tile_label_style, label_style)
        self.assertEqual(collage_request.tiles[0].label_placement, label_placement)

    def test_framed_tiles_buffer_applies_frame_to_each_tile(self) -> None:
        frame = ImageLayerFrame(
            border=ImageLayerBorder(
                thickness_px=2,
                color=RgbaColor(0.1, 0.2, 0.3),
                style=BorderLineStyle.DASHED,
            ),
            corners=ImageLayerCorners(shape=CornerShape.ROUNDED, size_px=6),
        )
        step_renderer = DefaultStepOutputRenderer(
            renderer=self.renderer,
            image_composer=self.image_composer,
            asset_resolver=self.asset_resolver,
            config=StepOutputRendererConfig(
                subassembly=self.config.subassembly,
                buffer=BufferOutputRenderConfig(
                    scene_preset=self.default_scene_preset,
                    tile_output=PixelRenderOutput(ImageSize(48, 48)),
                    tile_background=RgbaColor(1.0, 1.0, 1.0),
                    tile_scale_mode=BufferTileScaleMode.FIT_EACH,
                    presentation=FramedTilesBufferPresentationConfig(
                        tile=BufferTileStyleConfig(frame=frame),
                    ),
                ),
                subassembly_repetition=(self.config.subassembly_repetition),
            ),
        )

        step_renderer.render(
            StepOutputRenderRequest(
                BufferStepOutput(
                    items=(
                        BufferedBrickItem(self.block_id, 2),
                        BufferedBrickItem(self.connector_id, 1),
                    ),
                    view=LooseBrickBufferView(),
                )
            )
        )

        collage_request = self.image_composer.collage_requests[0]
        self.assertEqual([tile.frame for tile in collage_request.tiles], [frame] * 3)

    def test_framed_tiles_buffer_derives_square_tiles_and_alignment(self) -> None:
        step_renderer = DefaultStepOutputRenderer(
            renderer=self.renderer,
            image_composer=self.image_composer,
            asset_resolver=self.asset_resolver,
            config=StepOutputRendererConfig(
                subassembly=self.config.subassembly,
                buffer=BufferOutputRenderConfig(
                    scene_preset=self.default_scene_preset,
                    tile_background=RgbaColor(1.0, 1.0, 1.0),
                    tile_scale_mode=BufferTileScaleMode.FIT_EACH,
                    presentation=FramedTilesBufferPresentationConfig(
                        layout=HorizontalFramedTileLayoutConfig(
                            spacing_px=10,
                            vertical_alignment=BufferTileVerticalAlignment.TOP,
                        ),
                        collage_output=PixelRenderOutput(ImageSize(100, 100)),
                    ),
                ),
                subassembly_repetition=(self.config.subassembly_repetition),
            ),
        )

        step_renderer.render(
            StepOutputRenderRequest(
                BufferStepOutput(
                    items=(
                        BufferedBrickItem(self.block_id, 1),
                        BufferedBrickItem(self.connector_id, 1),
                    ),
                    view=CountedBrickTypeBufferView(),
                )
            )
        )

        self.assertEqual(
            [request.output for request in self.renderer.requests],
            [
                PixelRenderOutput(ImageSize(45, 45)),
                PixelRenderOutput(ImageSize(45, 45)),
            ],
        )
        collage_request = self.image_composer.collage_requests[0]
        self.assertEqual(collage_request.layout, HorizontalCollageLayout(10))
        self.assertIsInstance(collage_request.content_anchor, TopCenterImageAnchor)
        self.assertEqual(
            collage_request.content_horizontal_alignment,
            CollageHorizontalAlignment.CENTER,
        )
        self.assertEqual(
            collage_request.content_vertical_alignment,
            CollageVerticalAlignment.TOP,
        )

    def test_buffer_presentation_frame_wraps_composed_collage(self) -> None:
        frame = ImageLayerFrame(
            border=ImageLayerBorder(
                thickness_px=2,
                color=RgbaColor(0.0, 0.0, 0.0),
            )
        )
        step_renderer = DefaultStepOutputRenderer(
            renderer=self.renderer,
            image_composer=self.image_composer,
            asset_resolver=self.asset_resolver,
            config=StepOutputRendererConfig(
                subassembly=self.config.subassembly,
                buffer=BufferOutputRenderConfig(
                    scene_preset=self.default_scene_preset,
                    tile_output=PixelRenderOutput(ImageSize(48, 48)),
                    tile_background=RgbaColor(1.0, 1.0, 1.0),
                    tile_scale_mode=BufferTileScaleMode.FIT_EACH,
                    presentation=CollageBufferPresentationConfig(frame=frame),
                ),
                subassembly_repetition=(self.config.subassembly_repetition),
            ),
        )

        step_renderer.render(
            StepOutputRenderRequest(
                BufferStepOutput(
                    items=(BufferedBrickItem(self.block_id, 1),),
                    view=CountedBrickTypeBufferView(),
                )
            )
        )

        composition_request = self.image_composer.composition_requests[-1]
        self.assertEqual(composition_request.layers[0].frame, frame)

    def test_renders_buffer_collage_on_fixed_output_canvas(self) -> None:
        collage_output = PixelRenderOutput(
            ImageSize(300, 200),
            padding=PixelPadding(top_px=1, right_px=2, bottom_px=3, left_px=4),
        )
        padding = PixelPadding(top_px=5, right_px=6, bottom_px=7, left_px=8)

        result = self.step_renderer.render(
            StepOutputRenderRequest(
                BufferStepOutput(
                    items=(BufferedBrickItem(self.block_id, 1),),
                    view=CountedBrickTypeBufferView(),
                ),
                overrides=StepOutputRenderOverrides(
                    buffer=BufferOutputRenderOverrides(
                        collage_output=collage_output,
                        collage_background=RgbaColor(0.2, 0.3, 0.4),
                        collage_padding=padding,
                        collage_content_fit=CollageContentFitMode.FIT_TO_CANVAS,
                    )
                ),
            )
        )

        self.assertIsInstance(result, RasterImage)
        collage_request = self.image_composer.collage_requests[0]
        self.assertEqual(
            collage_request.canvas,
            CanvasSpec(
                size=ImageSize(300, 200),
                background=RgbaColor(0.2, 0.3, 0.4),
            ),
        )
        self.assertEqual(
            collage_request.padding,
            PixelPadding(top_px=6, right_px=8, bottom_px=10, left_px=12),
        )
        self.assertEqual(
            collage_request.content_fit,
            CollageContentFitMode.FIT_TO_CANVAS,
        )

    def test_renders_same_scale_buffer_tiles_with_shared_framing(self) -> None:
        framing = FitCameraFraming(FrameVisibleObjects(), margin_ratio=0.23)

        result = self.step_renderer.render(
            StepOutputRenderRequest(
                BufferStepOutput(
                    items=(
                        BufferedBrickItem(self.block_id, 1),
                        BufferedBrickItem(self.connector_id, 1),
                    ),
                    view=CountedBrickTypeBufferView(),
                ),
                overrides=StepOutputRenderOverrides(
                    buffer=BufferOutputRenderOverrides(
                        tile_scale_mode=BufferTileScaleMode.SAME_SCALE_STEP,
                        tile_framing=framing,
                    )
                ),
            )
        )

        self.assertIsInstance(result, RasterImage)
        self.assertEqual(len(self.renderer.requests), 2)
        first_request = self.renderer.requests[0]
        second_request = self.renderer.requests[1]
        self.assertEqual(
            [render_object.id for render_object in first_request.scene.objects],
            ["buffer-scale-block", "buffer-scale-connector"],
        )
        self.assertEqual(
            first_request.framing,
            FitCameraFraming(
                FrameObjects(("buffer-scale-block", "buffer-scale-connector")),
                margin_ratio=0.23,
            ),
        )
        self.assertEqual(first_request.scene.objects[0].style, self.default_style)
        self.assertFalse(first_request.scene.objects[1].style.emphasis.is_visible())
        self.assertFalse(second_request.scene.objects[0].style.emphasis.is_visible())
        self.assertEqual(second_request.scene.objects[1].style, self.default_style)

    def test_derives_buffer_tile_output_from_fixed_collage_output(self) -> None:
        renderer = DefaultStepOutputRenderer(
            renderer=self.renderer,
            image_composer=self.image_composer,
            asset_resolver=self.asset_resolver,
            config=StepOutputRendererConfig(
                subassembly=self.config.subassembly,
                buffer=BufferOutputRenderConfig(
                    scene_preset=self.default_scene_preset,
                    tile_background=RgbaColor(1.0, 1.0, 1.0),
                    tile_scale_mode=BufferTileScaleMode.FIT_EACH,
                    presentation=CollageBufferPresentationConfig(
                        layout=HorizontalBufferLayout(spacing_px=24),
                        collage_output=PixelRenderOutput(ImageSize(1200, 900)),
                    ),
                ),
                subassembly_repetition=(self.config.subassembly_repetition),
            ),
        )

        result = renderer.render(
            StepOutputRenderRequest(
                BufferStepOutput(
                    items=(BufferedBrickItem(self.block_id, 1),),
                    view=CountedBrickTypeBufferView(),
                )
            )
        )

        self.assertIsInstance(result, RasterImage)
        self.assertEqual(
            self.renderer.requests[0].output,
            PixelRenderOutput(ImageSize(1200, 900)),
        )
        self.assertEqual(
            self.image_composer.collage_requests[0].canvas,
            CanvasSpec(ImageSize(1200, 900), RgbaColor(1.0, 1.0, 1.0)),
        )

    def test_derives_buffer_tile_output_cells_for_horizontal_layout(self) -> None:
        renderer = DefaultStepOutputRenderer(
            renderer=self.renderer,
            image_composer=self.image_composer,
            asset_resolver=self.asset_resolver,
            config=StepOutputRendererConfig(
                subassembly=self.config.subassembly,
                buffer=BufferOutputRenderConfig(
                    scene_preset=self.default_scene_preset,
                    tile_background=RgbaColor(1.0, 1.0, 1.0),
                    tile_scale_mode=BufferTileScaleMode.FIT_EACH,
                    presentation=CollageBufferPresentationConfig(
                        layout=HorizontalBufferLayout(spacing_px=24),
                        collage_output=PixelRenderOutput(ImageSize(1200, 900)),
                    ),
                ),
                subassembly_repetition=(self.config.subassembly_repetition),
            ),
        )

        renderer.render(
            StepOutputRenderRequest(
                BufferStepOutput(
                    items=(
                        BufferedBrickItem(self.block_id, 1),
                        BufferedBrickItem(self.connector_id, 1),
                    ),
                    view=CountedBrickTypeBufferView(),
                )
            )
        )

        self.assertEqual(
            [request.output for request in self.renderer.requests],
            [
                PixelRenderOutput(ImageSize(588, 900)),
                PixelRenderOutput(ImageSize(588, 900)),
            ],
        )

    def test_renders_loose_buffer_as_repeated_unlabeled_tiles(self) -> None:
        step_renderer = DefaultStepOutputRenderer(
            renderer=self.renderer,
            image_composer=self.image_composer,
            asset_resolver=self.asset_resolver,
            config=dataclasses.replace(
                self.config,
                buffer=dataclasses.replace(
                    self.config.buffer,
                    presentation=CollageBufferPresentationConfig(
                        layout=HorizontalBufferLayout(spacing_px=5)
                    ),
                ),
            ),
        )

        result = step_renderer.render(
            StepOutputRenderRequest(
                BufferStepOutput(
                    items=(BufferedBrickItem(self.block_id, 2),),
                    view=LooseBrickBufferView(),
                )
            )
        )

        self.assertIsInstance(result, RasterImage)
        self.assertEqual(result.image, b"collage-1")
        self.assertEqual(len(self.renderer.requests), 2)

        collage_request = self.image_composer.collage_requests[0]
        self.assertIsInstance(collage_request.layout, HorizontalCollageLayout)
        self.assertEqual(collage_request.layout.spacing_px, 5)
        self.assertEqual([tile.label for tile in collage_request.tiles], [None, None])

    def test_renders_subassembly_repetition_as_labeled_tile(self) -> None:
        snapshot = self._snapshot(
            brick_instance_id=BrickInstanceId("brick-1"),
            materialized_brick_id=self.block_id,
            model=FileModelReference("snapshots/block.3mf"),
        )

        result = self.step_renderer.render(
            StepOutputRenderRequest(
                SubassemblyRepetitionStepOutput(
                    subassembly_name="main",
                    source_objects=(snapshot,),
                    copy_objects=(snapshot,),
                    copy_count=3,
                )
            )
        )

        self.assertIsInstance(result, RasterImage)
        self.assertEqual(result.image, b"collage-1")
        self.assertEqual(len(self.renderer.requests), 2)

        render_request = self.renderer.requests[0]
        self.assertEqual(
            render_request.scene.background,
            self.config.subassembly_repetition.tile_background,
        )
        self.assertEqual(
            render_request.output,
            self.config.subassembly_repetition.tile_output,
        )
        self.assertEqual(render_request.environment, self.repetition_environment)
        self.assertEqual(render_request.scene.objects[0].style, self.default_style)
        self.assertEqual(
            self.renderer.requests[1].scene.objects[0].style,
            self.default_style,
        )

        collage_request = self.image_composer.collage_requests[0]
        self.assertIsInstance(collage_request.layout, HorizontalCollageLayout)
        self.assertEqual(collage_request.layout.spacing_px, 12)
        self.assertEqual(len(collage_request.tiles), 3)
        self.assertEqual(collage_request.tiles[0].image.image, b"render-1")
        self.assertEqual(collage_request.tiles[2].label, "x 3")

    def test_repetition_frame_wraps_composed_collage(self) -> None:
        snapshot = self._snapshot(
            brick_instance_id=BrickInstanceId("brick-1"),
            materialized_brick_id=self.block_id,
            model=FileModelReference("snapshots/block.3mf"),
        )
        frame = ImageLayerFrame(
            border=ImageLayerBorder(
                thickness_px=2,
                color=RgbaColor(0.0, 0.0, 0.0),
            )
        )
        step_renderer = DefaultStepOutputRenderer(
            renderer=self.renderer,
            image_composer=self.image_composer,
            asset_resolver=self.asset_resolver,
            config=dataclasses.replace(
                self.config,
                subassembly_repetition=dataclasses.replace(
                    self.config.subassembly_repetition,
                    frame=frame,
                ),
            ),
        )

        result = step_renderer.render(
            StepOutputRenderRequest(
                SubassemblyRepetitionStepOutput(
                    subassembly_name="main",
                    source_objects=(snapshot,),
                    copy_objects=(snapshot,),
                    copy_count=2,
                )
            )
        )

        self.assertEqual(result.image, b"compose-2")
        composition_request = self.image_composer.composition_requests[-1]
        self.assertEqual(composition_request.layers[0].frame, frame)

    def test_repetition_presentation_modes_control_tiles_and_labels(self) -> None:
        snapshot = self._snapshot(
            brick_instance_id=BrickInstanceId("brick-1"),
            materialized_brick_id=self.block_id,
            model=FileModelReference("snapshots/block.3mf"),
        )
        output = SubassemblyRepetitionStepOutput(
            subassembly_name="main",
            source_objects=(snapshot,),
            copy_objects=(snapshot,),
            copy_count=2,
        )

        for presentation, expected_labels in (
            (SubassemblyRepetitionPresentation.MULTIPLICATION, ["x 3"]),
            (
                SubassemblyRepetitionPresentation.COUNTED_ADDITION,
                [None, None, "x 2"],
            ),
            (
                SubassemblyRepetitionPresentation.LOOSE_ADDITION,
                [None, None, None, None, None],
            ),
        ):
            with self.subTest(presentation=presentation):
                image_composer = FakeImageComposer()
                renderer = DefaultStepOutputRenderer(
                    renderer=FakeRenderer(),
                    image_composer=image_composer,
                    asset_resolver=self.asset_resolver,
                    config=StepOutputRendererConfig(
                        subassembly=self.config.subassembly,
                        buffer=self.config.buffer,
                        subassembly_repetition=SubassemblyRepetitionOutputRenderConfig(
                            scene_preset=self.default_scene_preset,
                            tile_output=PixelRenderOutput(ImageSize(120, 90)),
                            tile_background=RgbaColor(1.0, 1.0, 1.0),
                            presentation=presentation,
                        ),
                    ),
                )

                renderer.render(StepOutputRenderRequest(output))

                self.assertEqual(
                    [tile.label for tile in image_composer.collage_requests[0].tiles],
                    expected_labels,
                )

    def test_repetition_count_label_always_shows_x1(self) -> None:
        snapshot = self._snapshot(
            brick_instance_id=BrickInstanceId("brick-1"),
            materialized_brick_id=self.block_id,
            model=FileModelReference("snapshots/block.3mf"),
        )
        config = SubassemblyRepetitionOutputRenderConfig(
            scene_preset=self.default_scene_preset,
            tile_output=PixelRenderOutput(ImageSize(120, 90)),
            tile_background=RgbaColor(1.0, 1.0, 1.0),
            count_label=CountLabelConfig(mode=CountLabelMode.ALWAYS),
        )
        renderer = DefaultStepOutputRenderer(
            renderer=FakeRenderer(),
            image_composer=self.image_composer,
            asset_resolver=self.asset_resolver,
            config=StepOutputRendererConfig(
                subassembly=self.config.subassembly,
                buffer=self.config.buffer,
                subassembly_repetition=config,
            ),
        )

        renderer.render(
            StepOutputRenderRequest(
                SubassemblyRepetitionStepOutput(
                    "main",
                    (snapshot,),
                    (snapshot,),
                    copy_count=1,
                )
            )
        )

        self.assertEqual(self.image_composer.collage_requests[0].tiles[2].label, "x 1")

    def test_repetition_hide_original_omits_source_from_counted_addition(
        self,
    ) -> None:
        source_snapshot = self._snapshot(
            brick_instance_id=BrickInstanceId("source"),
            materialized_brick_id=self.block_id,
            model=FileModelReference("snapshots/source.3mf"),
        )
        copy_snapshot = self._snapshot(
            brick_instance_id=BrickInstanceId("copy"),
            materialized_brick_id=self.block_id,
            model=FileModelReference("snapshots/copy.3mf"),
        )
        renderer = FakeRenderer()
        image_composer = FakeImageComposer()
        step_renderer = DefaultStepOutputRenderer(
            renderer=renderer,
            image_composer=image_composer,
            asset_resolver=self.asset_resolver,
            config=StepOutputRendererConfig(
                subassembly=self.config.subassembly,
                buffer=self.config.buffer,
                subassembly_repetition=SubassemblyRepetitionOutputRenderConfig(
                    scene_preset=self.default_scene_preset,
                    tile_output=PixelRenderOutput(ImageSize(120, 90)),
                    tile_background=RgbaColor(1.0, 1.0, 1.0),
                    presentation=SubassemblyRepetitionPresentation.COUNTED_ADDITION,
                    hide_original=True,
                ),
            ),
        )

        step_renderer.render(
            StepOutputRenderRequest(
                SubassemblyRepetitionStepOutput(
                    "main",
                    (source_snapshot,),
                    (copy_snapshot,),
                    copy_count=3,
                )
            )
        )

        self.assertEqual(len(renderer.requests), 1)
        self.assertEqual(renderer.requests[0].scene.objects[0].id, "copy")
        collage_request = image_composer.collage_requests[0]
        self.assertEqual(len(collage_request.tiles), 2)
        self.assertEqual(collage_request.tiles[0].image.image, b"compose-1")
        self.assertEqual(collage_request.tiles[1].image.image, b"render-1")
        self.assertEqual([tile.label for tile in collage_request.tiles], [None, "x 3"])
        plus_request = image_composer.composition_requests[0]
        self.assertEqual(plus_request.canvas.size, ImageSize(1280, 640))
        self.assertEqual(plus_request.annotations[0].style.font_size_px, 640)

    def test_repetition_hide_original_omits_source_from_loose_addition(
        self,
    ) -> None:
        source_snapshot = self._snapshot(
            brick_instance_id=BrickInstanceId("source"),
            materialized_brick_id=self.block_id,
            model=FileModelReference("snapshots/source.3mf"),
        )
        copy_snapshot = self._snapshot(
            brick_instance_id=BrickInstanceId("copy"),
            materialized_brick_id=self.block_id,
            model=FileModelReference("snapshots/copy.3mf"),
        )
        renderer = FakeRenderer()
        image_composer = FakeImageComposer()
        step_renderer = DefaultStepOutputRenderer(
            renderer=renderer,
            image_composer=image_composer,
            asset_resolver=self.asset_resolver,
            config=StepOutputRendererConfig(
                subassembly=self.config.subassembly,
                buffer=self.config.buffer,
                subassembly_repetition=SubassemblyRepetitionOutputRenderConfig(
                    scene_preset=self.default_scene_preset,
                    tile_output=PixelRenderOutput(ImageSize(120, 90)),
                    tile_background=RgbaColor(1.0, 1.0, 1.0),
                    presentation=SubassemblyRepetitionPresentation.LOOSE_ADDITION,
                    hide_original=True,
                ),
            ),
        )

        step_renderer.render(
            StepOutputRenderRequest(
                SubassemblyRepetitionStepOutput(
                    "main",
                    (source_snapshot,),
                    (copy_snapshot,),
                    copy_count=2,
                )
            )
        )

        self.assertEqual(len(renderer.requests), 1)
        collage_request = image_composer.collage_requests[0]
        self.assertEqual(
            [tile.image.image for tile in collage_request.tiles],
            [b"compose-1", b"render-1", b"compose-1", b"render-1"],
        )

    def test_repetition_hide_original_does_not_affect_multiplication(self) -> None:
        source_snapshot = self._snapshot(
            brick_instance_id=BrickInstanceId("source"),
            materialized_brick_id=self.block_id,
            model=FileModelReference("snapshots/source.3mf"),
        )
        copy_snapshot = self._snapshot(
            brick_instance_id=BrickInstanceId("copy"),
            materialized_brick_id=self.block_id,
            model=FileModelReference("snapshots/copy.3mf"),
        )
        renderer = FakeRenderer()
        image_composer = FakeImageComposer()
        step_renderer = DefaultStepOutputRenderer(
            renderer=renderer,
            image_composer=image_composer,
            asset_resolver=self.asset_resolver,
            config=StepOutputRendererConfig(
                subassembly=self.config.subassembly,
                buffer=self.config.buffer,
                subassembly_repetition=SubassemblyRepetitionOutputRenderConfig(
                    scene_preset=self.default_scene_preset,
                    tile_output=PixelRenderOutput(ImageSize(120, 90)),
                    tile_background=RgbaColor(1.0, 1.0, 1.0),
                    presentation=SubassemblyRepetitionPresentation.MULTIPLICATION,
                    hide_original=True,
                ),
            ),
        )

        step_renderer.render(
            StepOutputRenderRequest(
                SubassemblyRepetitionStepOutput(
                    "main",
                    (source_snapshot,),
                    (copy_snapshot,),
                    copy_count=3,
                )
            )
        )

        self.assertEqual(len(renderer.requests), 2)
        self.assertEqual(renderer.requests[0].scene.objects[0].id, "source")
        collage_request = image_composer.collage_requests[0]
        self.assertEqual(len(collage_request.tiles), 1)
        self.assertEqual(collage_request.tiles[0].image.image, b"render-1")
        self.assertEqual(collage_request.tiles[0].label, "x 4")

    def test_renders_complex_output_with_component_framed_overlays(self) -> None:
        connection_snapshot = self._snapshot(
            brick_instance_id=BrickInstanceId("connection"),
            materialized_brick_id=self.block_id,
            model=FileModelReference("snapshots/connection.3mf"),
        )
        copy_snapshot = self._snapshot(
            brick_instance_id=BrickInstanceId("copy"),
            materialized_brick_id=self.connector_id,
            model=FileModelReference("snapshots/copy.3mf"),
        )
        frame = ImageLayerFrame(
            border=ImageLayerBorder(
                thickness_px=3,
                color=RgbaColor(0.1, 0.2, 0.3, 1.0),
                style=BorderLineStyle.DASHED,
            ),
            corners=ImageLayerCorners(shape=CornerShape.CUT, size_px=8),
        )
        renderer = FakeRenderer()
        image_composer = FakeImageComposer()
        step_renderer = DefaultStepOutputRenderer(
            renderer=renderer,
            image_composer=image_composer,
            asset_resolver=self.asset_resolver,
            config=StepOutputRendererConfig(
                subassembly=self.config.subassembly,
                buffer=self.config.buffer,
                complex_buffer=dataclasses.replace(
                    self.config.buffer,
                    presentation=CollageBufferPresentationConfig(frame=frame),
                ),
                subassembly_repetition=self.config.subassembly_repetition,
                complex=ComplexStepOutputRenderConfig(
                    base_margin_ratio=0.28,
                    buffer_overlay=ComplexStepOverlayConfig(
                        placement=ImagePlacement(anchor=TopLeftImageAnchor()),
                        scale=0.25,
                        aspect_ratio=2.0,
                    ),
                    repetition_overlay=ComplexStepOverlayConfig(
                        placement=ImagePlacement(anchor=BottomRightImageAnchor()),
                        scale=0.2,
                    ),
                ),
            ),
        )

        result = step_renderer.render(
            StepOutputRenderRequest(
                ComplexStepOutput(
                    connection=SubassemblyStepOutput(
                        "main",
                        (connection_snapshot,),
                    ),
                    buffer=BufferStepOutput(
                        items=(BufferedBrickItem(self.block_id, 1),),
                        view=CountedBrickTypeBufferView(),
                    ),
                    repetition=SubassemblyRepetitionStepOutput(
                        "main",
                        (connection_snapshot,),
                        (copy_snapshot,),
                        copy_count=1,
                    ),
                )
            )
        )

        self.assertIsInstance(result, RasterImage)
        self.assertIsInstance(renderer.requests[0].framing, FitCameraFraming)
        self.assertEqual(renderer.requests[0].framing.margin_ratio, 0.28)
        composition_request = image_composer.composition_requests[-1]
        self.assertEqual(composition_request.canvas.size, ImageSize(100, 80))
        self.assertEqual(len(composition_request.layers), 3)
        base_layer, buffer_layer, repetition_layer = composition_request.layers
        self.assertEqual(base_layer.image.image, b"render-1")
        self.assertEqual(base_layer.placement.offset_x_px, 0)
        self.assertEqual(base_layer.placement.offset_y_px, 0)
        self.assertEqual(image_composer.composition_requests[0].layers[0].frame, frame)
        self.assertIsNone(buffer_layer.frame)
        self.assertEqual(buffer_layer.image.image, b"compose-1")
        self.assertEqual(buffer_layer.target_size, ImageSize(16, 12))
        self.assertIsInstance(buffer_layer.placement.anchor, TopLeftImageAnchor)
        self.assertEqual(repetition_layer.target_size, ImageSize(20, 15))
        self.assertIsInstance(
            repetition_layer.placement.anchor,
            BottomRightImageAnchor,
        )

    def test_session_renders_complex_base_and_composes_overlays(self) -> None:
        connection_snapshot = self._snapshot(
            brick_instance_id=BrickInstanceId("connection"),
            materialized_brick_id=self.block_id,
            model=FileModelReference("snapshots/connection.3mf"),
        )
        renderer = SessionRecordingRenderer()
        image_composer = FakeImageComposer()
        step_renderer = DefaultStepOutputRenderer(
            renderer=renderer,
            image_composer=image_composer,
            asset_resolver=self.asset_resolver,
            config=self.config,
        )
        request = StepOutputRenderRequest(
            ComplexStepOutput(
                connection=SubassemblyStepOutput(
                    "main",
                    (connection_snapshot,),
                ),
                buffer=BufferStepOutput(
                    items=(BufferedBrickItem(self.connector_id, 1),),
                    view=CountedBrickTypeBufferView(),
                ),
            )
        )

        self.assertTrue(step_renderer.supports_render_session(request))

        session = step_renderer.begin_session(request)
        try:
            result = session.render(request)
        finally:
            session.close()

        self.assertIsInstance(result, RasterImage)
        self.assertEqual(len(renderer.begin_requests), 1)
        self.assertEqual(renderer.begin_requests[0].scene.objects[0].id, "connection")
        self.assertEqual(len(renderer.sessions), 1)
        self.assertEqual(len(renderer.sessions[0].deltas), 1)
        self.assertTrue(renderer.sessions[0].closed)
        composition_request = image_composer.composition_requests[-1]
        base_layer, buffer_layer = composition_request.layers
        self.assertEqual(base_layer.image.image, b"session-render-1")
        self.assertEqual(buffer_layer.image.image, b"collage-1")

    def test_complex_output_uses_complex_buffer_render_config(self) -> None:
        connection_snapshot = self._snapshot(
            brick_instance_id=BrickInstanceId("connection"),
            materialized_brick_id=self.block_id,
            model=FileModelReference("snapshots/connection.3mf"),
        )
        complex_background = RgbaColor(0.2, 0.3, 0.4)
        renderer = FakeRenderer()
        image_composer = FakeImageComposer()
        step_renderer = DefaultStepOutputRenderer(
            renderer=renderer,
            image_composer=image_composer,
            asset_resolver=self.asset_resolver,
            config=StepOutputRendererConfig(
                subassembly=self.config.subassembly,
                buffer=self.config.buffer,
                complex_buffer=BufferOutputRenderConfig(
                    scene_preset=self.alt_scene_preset,
                    tile_output=PixelRenderOutput(ImageSize(32, 24)),
                    tile_background=complex_background,
                    tile_scale_mode=BufferTileScaleMode.FIT_EACH,
                    presentation=CollageBufferPresentationConfig(
                        collage_background=RgbaColor(0.5, 0.6, 0.7),
                    ),
                ),
                subassembly_repetition=self.config.subassembly_repetition,
            ),
        )

        step_renderer.render(
            StepOutputRenderRequest(
                ComplexStepOutput(
                    connection=SubassemblyStepOutput(
                        "main",
                        (connection_snapshot,),
                    ),
                    buffer=BufferStepOutput(
                        items=(BufferedBrickItem(self.connector_id, 1),),
                        view=CountedBrickTypeBufferView(),
                    ),
                )
            )
        )

        buffer_request = renderer.requests[1]
        self.assertEqual(buffer_request.scene_preset, self.alt_scene_preset)
        self.assertEqual(buffer_request.output, PixelRenderOutput(ImageSize(32, 24)))
        self.assertEqual(buffer_request.scene.background, complex_background)
        self.assertEqual(
            image_composer.collage_requests[0].background,
            RgbaColor(0.5, 0.6, 0.7),
        )

    def test_complex_output_uses_complex_repetition_render_config(self) -> None:
        connection_snapshot = self._snapshot(
            brick_instance_id=BrickInstanceId("connection"),
            materialized_brick_id=self.block_id,
            model=FileModelReference("snapshots/connection.3mf"),
        )
        copy_snapshot = self._snapshot(
            brick_instance_id=BrickInstanceId("copy"),
            materialized_brick_id=self.connector_id,
            model=FileModelReference("snapshots/copy.3mf"),
        )
        complex_background = RgbaColor(0.4, 0.3, 0.2)
        renderer = FakeRenderer()
        image_composer = FakeImageComposer()
        step_renderer = DefaultStepOutputRenderer(
            renderer=renderer,
            image_composer=image_composer,
            asset_resolver=self.asset_resolver,
            config=StepOutputRendererConfig(
                subassembly=self.config.subassembly,
                buffer=self.config.buffer,
                subassembly_repetition=self.config.subassembly_repetition,
                complex_subassembly_repetition=SubassemblyRepetitionOutputRenderConfig(
                    scene_preset=self.alt_scene_preset,
                    tile_output=PixelRenderOutput(ImageSize(32, 24)),
                    tile_background=complex_background,
                    environment=self.buffer_environment,
                ),
            ),
        )

        step_renderer.render(
            StepOutputRenderRequest(
                ComplexStepOutput(
                    connection=SubassemblyStepOutput(
                        "main",
                        (connection_snapshot,),
                    ),
                    repetition=SubassemblyRepetitionStepOutput(
                        "main",
                        (connection_snapshot,),
                        (copy_snapshot,),
                        copy_count=1,
                    ),
                )
            )
        )

        repetition_source_request = renderer.requests[1]
        self.assertEqual(repetition_source_request.scene_preset, self.alt_scene_preset)
        self.assertEqual(
            repetition_source_request.output,
            PixelRenderOutput(ImageSize(32, 24)),
        )
        self.assertEqual(repetition_source_request.scene.background, complex_background)
        self.assertEqual(repetition_source_request.environment, self.buffer_environment)

    def _snapshot(
        self,
        brick_instance_id: BrickInstanceId,
        materialized_brick_id: MaterializedBrickId,
        model: ModelReference,
    ) -> AssemblyObjectSnapshot:
        return AssemblyObjectSnapshot(
            brick_instance_id=brick_instance_id,
            materialized_brick_id=materialized_brick_id,
            model=model,
            transform=Transformation((IdentityStep(),)),
        )

    def _scene_preset(self, name: str) -> ScenePreset:
        return ScenePreset(
            name=name,
            camera=DirectionalCamera(
                direction=DirectionVector(
                    Number(decimal.Decimal("1")),
                    Number(decimal.Decimal("-1")),
                    Number(decimal.Decimal("1")),
                ),
                up=DirectionVector(
                    Number(decimal.Decimal("0")),
                    Number(decimal.Decimal("0")),
                    Number(decimal.Decimal("1")),
                ),
            ),
            lights=(AmbientLight(color=RgbColor(1.0, 1.0, 1.0), intensity=0.5),),
        )

    def _mm(self, value: str) -> Distance:
        return Distance(decimal.Decimal(value), DistanceUnit.MILLIMETERS)

    def _translation_transform(self, dx: str, dy: str, dz: str) -> Transformation:
        return Transformation(
            (TranslationStep(DistanceVector(self._mm(dx), self._mm(dy), self._mm(dz))),)
        )
