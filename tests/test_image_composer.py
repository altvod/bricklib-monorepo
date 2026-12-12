import io
import unittest

from bricklib_core.colors.model import RgbaColor
from bricklib_rendering.composition.composer import ImageComposer
from bricklib_rendering.composition.model import (
    BorderLineStyle,
    BottomCenterTextAnchor,
    BottomRightTextAnchor,
    CanvasSpec,
    CollageContentFitMode,
    CollageHorizontalAlignment,
    CollageLayout,
    CollageVerticalAlignment,
    CornerShape,
    FontFile,
    FontSelector,
    GridCollageLayout,
    HorizontalCollageLayout,
    ImageAnchor,
    ImageCollageRequest,
    ImageCompositionRequest,
    ImageLayer,
    ImageLayerBorder,
    ImageLayerCorners,
    ImageLayerFrame,
    ImagePlacement,
    ImageTile,
    RasterImage,
    TextAnchor,
    TextAnnotation,
    TextPlacement,
    TextStyle,
    TopLeftTextAnchor,
    TopRightImageAnchor,
)
from bricklib_rendering.composition.pillow import (
    ImageCompositionError,
    PillowImageComposer,
    import_pillow_image_composer_dependencies,
)
from bricklib_rendering.output import ImageSize, PixelPadding


class ImageComposerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.dependencies = import_pillow_image_composer_dependencies()
        self.composer = PillowImageComposer(self.dependencies)

    def test_base_classes_are_abstract(self) -> None:
        for base_type in (
            ImageComposer,
            ImageAnchor,
            TextAnchor,
            FontSelector,
            CollageLayout,
        ):
            with self.subTest(base_type=base_type.__name__):
                with self.assertRaises(TypeError):
                    base_type()

    def test_composes_layer_with_anchor_and_offset(self) -> None:
        red = self._solid_raster(10, 10, (255, 0, 0, 255))

        result = self.composer.compose(
            ImageCompositionRequest(
                canvas=CanvasSpec(
                    size=ImageSize(100, 80),
                    background=RgbaColor(1.0, 1.0, 1.0),
                ),
                layers=(
                    ImageLayer(
                        image=red,
                        placement=ImagePlacement(
                            anchor=TopRightImageAnchor(),
                            offset_x_px=-5,
                            offset_y_px=4,
                        ),
                    ),
                ),
            )
        )

        image = self._open_rgba(result.image)
        self.assertEqual(result.mime_type, "image/png")
        self.assertEqual(result.pixel_size, ImageSize(100, 80))
        self.assertEqual(image.getpixel((84, 4)), (255, 255, 255, 255))
        self.assertEqual(image.getpixel((85, 4)), (255, 0, 0, 255))
        self.assertEqual(image.getpixel((94, 13)), (255, 0, 0, 255))
        self.assertEqual(image.getpixel((95, 13)), (255, 255, 255, 255))

    def test_composes_framed_layer_with_cut_corners_and_dashed_border(self) -> None:
        red = self._solid_raster(20, 20, (255, 0, 0, 255))

        result = self.composer.compose(
            ImageCompositionRequest(
                canvas=CanvasSpec(
                    size=ImageSize(40, 40),
                    background=RgbaColor(1.0, 1.0, 1.0),
                ),
                layers=(
                    ImageLayer(
                        image=red,
                        placement=ImagePlacement(offset_x_px=10, offset_y_px=10),
                        frame=ImageLayerFrame(
                            border=ImageLayerBorder(
                                thickness_px=2,
                                color=RgbaColor(0.0, 0.0, 1.0),
                                style=BorderLineStyle.DASHED,
                            ),
                            corners=ImageLayerCorners(
                                shape=CornerShape.CUT,
                                size_px=6,
                            ),
                        ),
                    ),
                ),
            )
        )

        image = self._open_rgba(result.image)
        self.assertEqual(image.getpixel((10, 10)), (255, 255, 255, 255))
        self.assertGreater(
            sum(
                1
                for x_px in range(10, 30)
                for y_px in range(10, 14)
                if image.getpixel((x_px, y_px)) == (0, 0, 255, 255)
            ),
            0,
        )
        self.assertEqual(image.getpixel((20, 20)), (255, 0, 0, 255))

    def test_composes_framed_layer_with_rounded_corners_and_dotted_border(
        self,
    ) -> None:
        red = self._solid_raster(40, 30, (255, 0, 0, 255))

        result = self.composer.compose(
            ImageCompositionRequest(
                canvas=CanvasSpec(
                    size=ImageSize(60, 50),
                    background=RgbaColor(1.0, 1.0, 1.0),
                ),
                layers=(
                    ImageLayer(
                        image=red,
                        placement=ImagePlacement(offset_x_px=10, offset_y_px=10),
                        frame=ImageLayerFrame(
                            border=ImageLayerBorder(
                                thickness_px=2,
                                color=RgbaColor(0.0, 0.0, 1.0),
                                style=BorderLineStyle.DOTTED,
                            ),
                            corners=ImageLayerCorners(
                                shape=CornerShape.ROUNDED,
                                size_px=10,
                            ),
                        ),
                    ),
                ),
            )
        )

        image = self._open_rgba(result.image)
        self.assertEqual(image.getpixel((10, 10)), (255, 255, 255, 255))
        self.assertGreater(
            sum(
                1
                for x_px in range(18, 28)
                for y_px in range(10, 13)
                if image.getpixel((x_px, y_px)) == (0, 0, 255, 255)
            ),
            0,
        )
        self.assertGreater(
            sum(
                1
                for x_px in range(10, 16)
                for y_px in range(18, 26)
                if image.getpixel((x_px, y_px)) == (0, 0, 255, 255)
            ),
            0,
        )
        self.assertEqual(image.getpixel((30, 25)), (255, 0, 0, 255))

    def test_composes_collage_tile_frame(self) -> None:
        red = self._solid_raster(20, 20, (255, 0, 0, 255))

        result = self.composer.compose_collage(
            ImageCollageRequest(
                tiles=(
                    ImageTile(
                        image=red,
                        frame=ImageLayerFrame(
                            border=ImageLayerBorder(
                                thickness_px=2,
                                color=RgbaColor(0.0, 0.0, 1.0),
                            ),
                            corners=ImageLayerCorners(
                                shape=CornerShape.CUT,
                                size_px=6,
                            ),
                        ),
                    ),
                ),
                layout=GridCollageLayout(columns=1),
                background=RgbaColor(1.0, 1.0, 1.0),
            )
        )

        image = self._open_rgba(result.image)
        self.assertEqual(image.getpixel((0, 0)), (255, 255, 255, 255))
        self.assertEqual(image.getpixel((8, 0)), (0, 0, 255, 255))
        self.assertEqual(image.getpixel((10, 10)), (255, 0, 0, 255))

    def test_composes_extended_layer_border_line_styles(self) -> None:
        red = self._solid_raster(80, 20, (255, 0, 0, 255))

        for style in (
            BorderLineStyle.LONG_DASHED,
            BorderLineStyle.DASH_DOT,
            BorderLineStyle.DASH_DOT_DOT,
        ):
            with self.subTest(style=style):
                result = self.composer.compose(
                    ImageCompositionRequest(
                        canvas=CanvasSpec(
                            size=ImageSize(80, 20),
                            background=RgbaColor(1.0, 1.0, 1.0),
                        ),
                        layers=(
                            ImageLayer(
                                image=red,
                                frame=ImageLayerFrame(
                                    border=ImageLayerBorder(
                                        thickness_px=2,
                                        color=RgbaColor(0.0, 0.0, 1.0),
                                        style=style,
                                    )
                                ),
                            ),
                        ),
                    )
                )

                image = self._open_rgba(result.image)
                top_border = [
                    image.getpixel((x_px, 0)) for x_px in range(4, image.width - 4)
                ]
                self.assertIn((0, 0, 255, 255), top_border)
                self.assertIn((255, 0, 0, 255), top_border)

    def test_composes_text_with_anchor_and_offset(self) -> None:
        result = self.composer.compose(
            ImageCompositionRequest(
                canvas=CanvasSpec(
                    size=ImageSize(80, 50),
                    background=RgbaColor(1.0, 1.0, 1.0),
                ),
                annotations=(
                    TextAnnotation(
                        text="x",
                        placement=TextPlacement(
                            anchor=TopLeftTextAnchor(),
                            offset_x_px=8,
                            offset_y_px=9,
                        ),
                        style=TextStyle(
                            color=RgbaColor(0.0, 0.0, 0.0),
                            font_size_px=16,
                        ),
                    ),
                ),
            )
        )

        dark_pixels = self._dark_pixels(self._open_rgba(result.image))
        self.assertGreater(len(dark_pixels), 0)
        self.assertGreaterEqual(min(x for x, _ in dark_pixels), 8)
        self.assertGreaterEqual(min(y for _, y in dark_pixels), 9)

    def test_rejects_missing_font_file(self) -> None:
        with self.assertRaises(ImageCompositionError):
            self.composer.compose(
                ImageCompositionRequest(
                    canvas=CanvasSpec(
                        size=ImageSize(80, 50),
                        background=RgbaColor(1.0, 1.0, 1.0),
                    ),
                    annotations=(
                        TextAnnotation(
                            text="x",
                            placement=TextPlacement(anchor=TopLeftTextAnchor()),
                            style=TextStyle(
                                color=RgbaColor(0.0, 0.0, 0.0),
                                font=FontFile("missing-font-file.ttf"),
                            ),
                        ),
                    ),
                )
            )

    def test_composes_horizontal_collage_with_padding_and_centering(self) -> None:
        red = self._solid_raster(10, 10, (255, 0, 0, 255))
        blue = self._solid_raster(5, 8, (0, 0, 255, 255))

        result = self.composer.compose_collage(
            ImageCollageRequest(
                tiles=(ImageTile(red), ImageTile(blue)),
                layout=HorizontalCollageLayout(spacing_px=7),
                background=RgbaColor(1.0, 1.0, 1.0),
                padding=PixelPadding(top_px=2, right_px=4, bottom_px=5, left_px=3),
            )
        )

        image = self._open_rgba(result.image)
        self.assertEqual(result.pixel_size, ImageSize(29, 17))
        self.assertEqual(image.getpixel((3, 2)), (255, 0, 0, 255))
        self.assertEqual(image.getpixel((12, 11)), (255, 0, 0, 255))
        self.assertEqual(image.getpixel((20, 3)), (0, 0, 255, 255))
        self.assertEqual(image.getpixel((24, 10)), (0, 0, 255, 255))

    def test_composes_collage_inside_fixed_canvas(self) -> None:
        red = self._solid_raster(10, 10, (255, 0, 0, 255))

        result = self.composer.compose_collage(
            ImageCollageRequest(
                tiles=(ImageTile(red),),
                layout=HorizontalCollageLayout(spacing_px=0),
                background=RgbaColor(1.0, 1.0, 1.0),
                canvas=CanvasSpec(
                    size=ImageSize(50, 40),
                    background=RgbaColor(0.0, 0.0, 1.0),
                ),
            )
        )

        image = self._open_rgba(result.image)
        self.assertEqual(result.pixel_size, ImageSize(50, 40))
        self.assertEqual(image.getpixel((0, 0)), (0, 0, 255, 255))
        self.assertEqual(image.getpixel((20, 15)), (255, 0, 0, 255))
        self.assertEqual(image.getpixel((29, 24)), (255, 0, 0, 255))

    def test_stretches_horizontal_collage_positions_without_resizing_tiles(
        self,
    ) -> None:
        red = self._solid_raster(10, 10, (255, 0, 0, 255))
        blue = self._solid_raster(10, 10, (0, 0, 255, 255))

        result = self.composer.compose_collage(
            ImageCollageRequest(
                tiles=(ImageTile(red), ImageTile(blue)),
                layout=HorizontalCollageLayout(spacing_px=5),
                background=RgbaColor(1.0, 1.0, 1.0),
                canvas=CanvasSpec(
                    size=ImageSize(50, 20),
                    background=RgbaColor(1.0, 1.0, 1.0),
                ),
                content_horizontal_alignment=CollageHorizontalAlignment.STRETCH,
                content_vertical_alignment=CollageVerticalAlignment.CENTER,
            )
        )

        image = self._open_rgba(result.image)
        self.assertEqual(image.getpixel((0, 5)), (255, 0, 0, 255))
        self.assertEqual(image.getpixel((9, 14)), (255, 0, 0, 255))
        self.assertEqual(image.getpixel((10, 5)), (255, 255, 255, 255))
        self.assertEqual(image.getpixel((40, 5)), (0, 0, 255, 255))
        self.assertEqual(image.getpixel((49, 14)), (0, 0, 255, 255))

    def test_single_item_stretch_collage_behaves_like_center(self) -> None:
        red = self._solid_raster(10, 10, (255, 0, 0, 255))

        result = self.composer.compose_collage(
            ImageCollageRequest(
                tiles=(ImageTile(red),),
                layout=HorizontalCollageLayout(spacing_px=5),
                background=RgbaColor(1.0, 1.0, 1.0),
                canvas=CanvasSpec(
                    size=ImageSize(50, 20),
                    background=RgbaColor(1.0, 1.0, 1.0),
                ),
                content_horizontal_alignment=CollageHorizontalAlignment.STRETCH,
                content_vertical_alignment=CollageVerticalAlignment.STRETCH,
            )
        )

        image = self._open_rgba(result.image)
        self.assertEqual(image.getpixel((20, 5)), (255, 0, 0, 255))
        self.assertEqual(image.getpixel((29, 14)), (255, 0, 0, 255))
        self.assertEqual(image.getpixel((19, 5)), (255, 255, 255, 255))
        self.assertEqual(image.getpixel((30, 14)), (255, 255, 255, 255))

    def test_shrinks_fixed_canvas_collage_to_fit(self) -> None:
        red = self._solid_raster(100, 50, (255, 0, 0, 255))

        result = self.composer.compose_collage(
            ImageCollageRequest(
                tiles=(ImageTile(red),),
                layout=HorizontalCollageLayout(spacing_px=0),
                background=RgbaColor(1.0, 1.0, 1.0),
                canvas=CanvasSpec(
                    size=ImageSize(50, 50),
                    background=RgbaColor(0.0, 0.0, 1.0),
                ),
            )
        )

        image = self._open_rgba(result.image)
        self.assertEqual(result.pixel_size, ImageSize(50, 50))
        self.assertEqual(image.getpixel((0, 12)), (255, 0, 0, 255))
        self.assertEqual(image.getpixel((49, 36)), (255, 0, 0, 255))
        self.assertEqual(image.getpixel((0, 0)), (0, 0, 255, 255))

    def test_none_fit_rejects_oversized_fixed_canvas_collage(self) -> None:
        red = self._solid_raster(100, 50, (255, 0, 0, 255))

        with self.assertRaises(ImageCompositionError):
            self.composer.compose_collage(
                ImageCollageRequest(
                    tiles=(ImageTile(red),),
                    layout=HorizontalCollageLayout(spacing_px=0),
                    background=RgbaColor(1.0, 1.0, 1.0),
                    canvas=CanvasSpec(
                        size=ImageSize(50, 50),
                        background=RgbaColor(0.0, 0.0, 1.0),
                    ),
                    content_fit=CollageContentFitMode.NONE,
                )
            )

    def test_composes_tile_label_with_offset_from_tile_corner(self) -> None:
        white = self._solid_raster(60, 40, (255, 255, 255, 255))

        result = self.composer.compose_collage(
            ImageCollageRequest(
                tiles=(
                    ImageTile(
                        image=white,
                        label="x 4",
                        label_placement=TextPlacement(
                            anchor=BottomRightTextAnchor(),
                            offset_x_px=-4,
                            offset_y_px=-4,
                        ),
                    ),
                ),
                layout=GridCollageLayout(columns=1),
                background=RgbaColor(1.0, 1.0, 1.0),
                tile_label_style=TextStyle(
                    color=RgbaColor(0.0, 0.0, 0.0),
                    font_size_px=16,
                ),
            )
        )

        dark_pixels = self._dark_pixels(self._open_rgba(result.image))
        self.assertGreater(len(dark_pixels), 0)
        self.assertGreater(min(x for x, _ in dark_pixels), 20)
        self.assertGreater(min(y for _, y in dark_pixels), 15)

    def test_composes_tile_label_with_edge_center_anchor(self) -> None:
        white = self._solid_raster(60, 40, (255, 255, 255, 255))

        result = self.composer.compose_collage(
            ImageCollageRequest(
                tiles=(
                    ImageTile(
                        image=white,
                        label="x",
                        label_placement=TextPlacement(
                            anchor=BottomCenterTextAnchor(),
                            offset_x_px=0,
                            offset_y_px=-4,
                        ),
                    ),
                ),
                layout=GridCollageLayout(columns=1),
                background=RgbaColor(1.0, 1.0, 1.0),
                tile_label_style=TextStyle(
                    color=RgbaColor(0.0, 0.0, 0.0),
                    font_size_px=16,
                ),
            )
        )

        dark_pixels = self._dark_pixels(self._open_rgba(result.image))
        self.assertGreater(len(dark_pixels), 0)
        self.assertGreater(min(x for x, _ in dark_pixels), 20)
        self.assertLess(max(x for x, _ in dark_pixels), 40)
        self.assertGreater(min(y for _, y in dark_pixels), 20)

    def test_validates_inputs_and_declared_raster_size(self) -> None:
        raster = self._solid_raster(10, 10, (255, 0, 0, 255))

        with self.assertRaises(ValueError):
            RasterImage(b"", "image/png", ImageSize(1, 1))
        with self.assertRaises(ValueError):
            ImageLayer(raster, opacity=1.1)
        with self.assertRaises(ValueError):
            HorizontalCollageLayout(spacing_px=-1)
        with self.assertRaises(ValueError):
            GridCollageLayout(columns=0)
        with self.assertRaises(ValueError):
            ImageTile(raster, label="")
        with self.assertRaises(ValueError):
            ImageCollageRequest(
                (), GridCollageLayout(columns=1), RgbaColor(1.0, 1.0, 1.0)
            )

        with self.assertRaises(ImageCompositionError):
            self.composer.compose(
                ImageCompositionRequest(
                    canvas=CanvasSpec(ImageSize(20, 20), RgbaColor(1.0, 1.0, 1.0)),
                    layers=(
                        ImageLayer(
                            RasterImage(
                                image=raster.image,
                                mime_type="image/png",
                                pixel_size=ImageSize(9, 10),
                            )
                        ),
                    ),
                )
            )

    def _solid_raster(
        self,
        width_px: int,
        height_px: int,
        rgba: tuple[int, int, int, int],
    ) -> RasterImage:
        image = self.dependencies.image.new("RGBA", (width_px, height_px), rgba)
        output = io.BytesIO()
        image.save(output, format="PNG")
        return RasterImage(
            image=output.getvalue(),
            mime_type="image/png",
            pixel_size=ImageSize(width_px, height_px),
        )

    def _open_rgba(self, image: bytes):
        return self.dependencies.image.open(io.BytesIO(image)).convert("RGBA")

    def _dark_pixels(self, image) -> list[tuple[int, int]]:
        dark_pixels = []
        for y_px in range(image.height):
            for x_px in range(image.width):
                red, green, blue, alpha = image.getpixel((x_px, y_px))
                if alpha and red < 100 and green < 100 and blue < 100:
                    dark_pixels.append((x_px, y_px))
        return dark_pixels
