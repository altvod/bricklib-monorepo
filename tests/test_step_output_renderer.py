import decimal
import unittest

from bricklib.geometry.primitives.quantity import Number
from bricklib.geometry.primitives.transformation import NullTransformation
from bricklib.geometry.primitives.vector import DirectionVector
from bricklib.ids.assembly import BrickInstanceId
from bricklib.ids.registry import MaterialId, MaterializedBrickId
from bricklib.manual.buffer import BufferedBrickItem
from bricklib.manual.output import (
    AssemblyObjectSnapshot,
    AssemblyPartMultiplicationStepOutput,
    AssemblyPartStepOutput,
    BufferStepOutput,
    CountedBrickTypeBufferView,
    GridBufferLayout,
    HorizontalBufferLayout,
    LooseBrickBufferView,
    NoStepOutput,
)
from bricklib.manual.rendering.assets import StepRenderAsset, StepRenderAssetResolver
from bricklib.manual.rendering.config import (
    AssemblyPartMultiplicationOutputRenderConfig,
    AssemblyPartOutputRenderConfig,
    AssemblyPartOutputRenderOverrides,
    BufferOutputRenderConfig,
    BufferOutputRenderOverrides,
    StepOutputRendererConfig,
)
from bricklib.manual.rendering.renderer import DefaultStepOutputRenderer
from bricklib.manual.rendering.request import (
    StepOutputRenderOverrides,
    StepOutputRenderRequest,
)
from bricklib.models.reference import ModelReference
from bricklib.rendering.camera import DirectionalCamera
from bricklib.rendering.composition.composer import ImageComposer
from bricklib.rendering.composition.model import (
    GridCollageLayout,
    HorizontalCollageLayout,
    ImageCollageRequest,
    ImageCompositionRequest,
    ImageCompositionResult,
    RasterImage,
)
from bricklib.rendering.framing import FitCameraFraming, FrameVisibleObjects
from bricklib.rendering.lighting import AmbientLight
from bricklib.rendering.material import Color
from bricklib.rendering.materialization import SingleRenderMaterial
from bricklib.rendering.output import ImageSize, PixelPadding, PixelRenderOutput
from bricklib.rendering.renderer import Renderer
from bricklib.rendering.result import RenderResult
from bricklib.rendering.scene import (
    RenderRequest,
    RenderStyle,
    ScenePreset,
    Transparent,
)


class FakeRenderer(Renderer):
    """
    Renderer test double that records requests and returns unique raster bytes.
    """

    def __init__(self) -> None:
        self.requests: list[RenderRequest] = []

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
                model=ModelReference("assets/block.3mf"),
                materialization=SingleRenderMaterial(MaterialId("blue")),
            ),
            self.connector_id: StepRenderAsset(
                model=ModelReference("assets/connector.3mf"),
                materialization=SingleRenderMaterial(MaterialId("orange")),
            ),
        }
        self.renderer = FakeRenderer()
        self.image_composer = FakeImageComposer()
        self.asset_resolver = FakeAssetResolver(self.assets)
        self.config = StepOutputRendererConfig(
            assembly_part=AssemblyPartOutputRenderConfig(
                scene_preset=self.default_scene_preset,
                output=PixelRenderOutput(ImageSize(100, 80)),
                background=Color(0.9, 0.9, 0.9),
            ),
            buffer=BufferOutputRenderConfig(
                scene_preset=self.default_scene_preset,
                tile_output=PixelRenderOutput(ImageSize(48, 48)),
                tile_background=Color(1.0, 1.0, 1.0),
            ),
            assembly_part_multiplication=(
                AssemblyPartMultiplicationOutputRenderConfig(
                    scene_preset=self.default_scene_preset,
                    tile_output=PixelRenderOutput(ImageSize(120, 90)),
                    tile_background=Color(0.95, 0.95, 0.95),
                )
            ),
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

    def test_renders_assembly_part_output_with_overrides(self) -> None:
        style = RenderStyle(emphasis=Transparent(0.4))
        snapshot = self._snapshot(
            brick_instance_id=BrickInstanceId("brick-1"),
            materialized_brick_id=self.block_id,
            model=ModelReference("snapshots/block.3mf"),
        )
        framing = FitCameraFraming(FrameVisibleObjects(), margin_ratio=0.2)
        output_override = PixelRenderOutput(ImageSize(160, 120))

        result = self.step_renderer.render(
            StepOutputRenderRequest(
                AssemblyPartStepOutput(
                    assembly_part_name="main",
                    objects=(snapshot,),
                    styles={BrickInstanceId("brick-1"): style},
                ),
                overrides=StepOutputRenderOverrides(
                    assembly_part=AssemblyPartOutputRenderOverrides(
                        scene_preset=self.alt_scene_preset,
                        output=output_override,
                        background=Color(0.2, 0.3, 0.4),
                        framing=framing,
                    )
                ),
            )
        )

        self.assertIsInstance(result, RasterImage)
        self.assertEqual(result.image, b"render-1")
        self.assertEqual(len(self.renderer.requests), 1)

        request = self.renderer.requests[0]
        self.assertEqual(request.scene.background, Color(0.2, 0.3, 0.4))
        self.assertEqual(request.scene_preset, self.alt_scene_preset)
        self.assertEqual(request.output, output_override)
        self.assertEqual(request.framing, framing)
        self.assertEqual(len(request.scene.objects), 1)

        render_object = request.scene.objects[0]
        self.assertEqual(render_object.id, "brick-1")
        self.assertEqual(render_object.model, ModelReference("snapshots/block.3mf"))
        self.assertEqual(
            render_object.materialization,
            self.assets[self.block_id].materialization,
        )
        self.assertEqual(render_object.transform, NullTransformation())
        self.assertEqual(render_object.style, style)

    def test_renders_counted_buffer_as_labeled_collage(self) -> None:
        tile_output = PixelRenderOutput(ImageSize(64, 64))
        padding = PixelPadding(top_px=4, right_px=5, bottom_px=6, left_px=7)

        result = self.step_renderer.render(
            StepOutputRenderRequest(
                BufferStepOutput(
                    items=(
                        BufferedBrickItem(self.block_id, 3),
                        BufferedBrickItem(self.connector_id, 1),
                    ),
                    view=CountedBrickTypeBufferView(
                        GridBufferLayout(columns=2, spacing_px=9)
                    ),
                ),
                overrides=StepOutputRenderOverrides(
                    buffer=BufferOutputRenderOverrides(
                        scene_preset=self.alt_scene_preset,
                        tile_output=tile_output,
                        tile_background=Color(0.8, 0.85, 0.9),
                        collage_background=Color(0.1, 0.1, 0.1),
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
        self.assertEqual(
            self.renderer.requests[0].scene.background,
            Color(0.8, 0.85, 0.9),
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
        self.assertEqual(collage_request.background, Color(0.1, 0.1, 0.1))
        self.assertEqual(collage_request.padding, padding)
        self.assertEqual([tile.label for tile in collage_request.tiles], ["x 3", "x 1"])
        self.assertEqual(
            [tile.image.image for tile in collage_request.tiles],
            [b"render-1", b"render-2"],
        )

    def test_renders_loose_buffer_as_repeated_unlabeled_tiles(self) -> None:
        result = self.step_renderer.render(
            StepOutputRenderRequest(
                BufferStepOutput(
                    items=(BufferedBrickItem(self.block_id, 2),),
                    view=LooseBrickBufferView(HorizontalBufferLayout(spacing_px=5)),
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

    def test_renders_assembly_part_multiplication_as_labeled_tile(self) -> None:
        style = RenderStyle(emphasis=Transparent(0.6))
        snapshot = self._snapshot(
            brick_instance_id=BrickInstanceId("brick-1"),
            materialized_brick_id=self.block_id,
            model=ModelReference("snapshots/block.3mf"),
        )

        result = self.step_renderer.render(
            StepOutputRenderRequest(
                AssemblyPartMultiplicationStepOutput(
                    assembly_part_name="main",
                    objects=(snapshot,),
                    total_count=4,
                    styles={BrickInstanceId("brick-1"): style},
                )
            )
        )

        self.assertIsInstance(result, RasterImage)
        self.assertEqual(result.image, b"collage-1")
        self.assertEqual(len(self.renderer.requests), 1)

        render_request = self.renderer.requests[0]
        self.assertEqual(
            render_request.scene.background,
            self.config.assembly_part_multiplication.tile_background,
        )
        self.assertEqual(
            render_request.output,
            self.config.assembly_part_multiplication.tile_output,
        )
        self.assertEqual(render_request.scene.objects[0].style, style)

        collage_request = self.image_composer.collage_requests[0]
        self.assertIsInstance(collage_request.layout, HorizontalCollageLayout)
        self.assertEqual(collage_request.layout.spacing_px, 0)
        self.assertEqual(len(collage_request.tiles), 1)
        self.assertEqual(collage_request.tiles[0].image.image, b"render-1")
        self.assertEqual(collage_request.tiles[0].label, "x 4")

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
            transform=NullTransformation(),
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
            lights=(AmbientLight(color=Color(1.0, 1.0, 1.0), intensity=0.5),),
        )
