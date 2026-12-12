import dataclasses
import decimal
import unittest

from bricklib_core.colors.model import RgbaColor, RgbColor
from bricklib_core.geometry.primitives.quantity import (
    Angle,
    AngleUnit,
    Distance,
    DistanceUnit,
    Number,
)
from bricklib_core.geometry.primitives.transformation import IdentityStep
from bricklib_core.geometry.primitives.vector import DirectionVector
from bricklib_core.ids.asset_library import MaterialId
from bricklib_core.models.reference import FileModelReference
from bricklib_rendering.camera import DirectionalCamera
from bricklib_rendering.errors import InvalidRenderOutputError, UnknownRenderObjectError
from bricklib_rendering.framing import (
    FitCameraFraming,
    FixedCameraFraming,
    FrameObjects,
    FrameVisibleObjects,
    FrameWholeScene,
    ResolvedOrthographicCameraFrame,
    interpolate_orthographic_camera_frame,
)
from bricklib_rendering.incremental import (
    AddRenderObject,
    RemoveRenderObject,
    RenderObjectChange,
    UpdateRenderObject,
    diff_render_requests,
)
from bricklib_rendering.lighting import AmbientLight
from bricklib_rendering.materialization import SingleRenderMaterial
from bricklib_rendering.output import (
    ImageSize,
    OutputResolution,
    PhysicalPadding,
    PhysicalRenderOutput,
    PhysicalSize,
    PixelPadding,
    PixelRenderOutput,
)
from bricklib_rendering.renderer import Renderer
from bricklib_rendering.result import RenderResult
from bricklib_rendering.scene import (
    EdgeShading,
    EdgeStyle,
    Emphasis,
    Faded,
    FixedEdgeShading,
    FloorSettings,
    Invisible,
    NoEdgeShading,
    Normal,
    RelativeEdgeShading,
    RenderEnvironment,
    RenderObject,
    RenderRequest,
    RenderScene,
    RenderStyle,
    ScenePreset,
    ShadowSettings,
    Transparent,
)


class FakeRenderer(Renderer):
    """
    Minimal concrete renderer used to verify the renderer inheritance contract.
    """

    def render(self, request: RenderRequest) -> RenderResult:
        resolved_output = request.output.resolve()
        return RenderResult(
            image=b"fake-image",
            mime_type="image/png",
            pixel_size=resolved_output.pixel_size,
            physical_size=resolved_output.physical_size,
            resolution=resolved_output.resolution,
        )


class RenderingInterfaceTest(unittest.TestCase):
    def test_renderer_base_requires_subclass_implementation(self) -> None:
        with self.assertRaises(TypeError):
            Renderer()

        self.assertIsInstance(FakeRenderer(), Renderer)

    def test_edge_shading_base_requires_subclass_implementation(self) -> None:
        with self.assertRaises(TypeError):
            EdgeShading()

        self.assertIsInstance(
            FixedEdgeShading(RgbaColor(0.1, 0.2, 0.3)),
            EdgeShading,
        )
        self.assertIsInstance(RelativeEdgeShading(), EdgeShading)
        self.assertIsInstance(NoEdgeShading(), EdgeShading)

    def test_emphasis_base_requires_subclass_implementation(self) -> None:
        with self.assertRaises(TypeError):
            Emphasis()

    def test_emphasis_applies_visibility_color_and_opacity(self) -> None:
        color = RgbColor(0.0, 0.5, 1.0)

        self.assertTrue(Normal().is_visible())
        self.assertEqual(Normal().apply_to_color(color), color)
        self.assertEqual(Normal().apply_to_opacity(0.5), 0.5)

        self.assertFalse(Invisible().is_visible())
        self.assertEqual(Invisible().apply_to_opacity(0.5), 0.0)

        self.assertFalse(Transparent(0.0).is_visible())
        self.assertTrue(Transparent(0.4).is_visible())
        self.assertEqual(Transparent(0.4).apply_to_opacity(0.5), 0.2)

        self.assertEqual(
            Faded(RgbColor(1.0, 0.5, 0.0), 0.5).apply_to_color(color),
            RgbColor(0.5, 0.5, 0.5),
        )
        self.assertEqual(
            Faded(RgbColor(1.0, 0.5, 0.0), 0.5).apply_to_opacity(0.5),
            0.5,
        )
        with self.assertRaises(ValueError):
            Transparent(-0.1)
        with self.assertRaises(ValueError):
            Faded(RgbColor(1.0, 1.0, 1.0), 1.1)

    def test_fake_renderer_returns_pixel_output_metadata(self) -> None:
        request = self._render_request(
            PixelRenderOutput(
                size=ImageSize(640, 480),
                padding=PixelPadding(1, 2, 3, 4),
            )
        )

        result = FakeRenderer().render(request)

        self.assertEqual(result.image, b"fake-image")
        self.assertEqual(result.mime_type, "image/png")
        self.assertEqual(result.pixel_size, ImageSize(640, 480))
        self.assertIsNone(result.physical_size)
        self.assertIsNone(result.resolution)
        self.assertEqual(
            request.output.resolve().pixel_padding,
            PixelPadding(1, 2, 3, 4),
        )

    def test_physical_output_resolves_to_pixels_and_keeps_print_metadata(self) -> None:
        output = PhysicalRenderOutput(
            size=PhysicalSize(self._mm("50.8"), self._mm("25.4")),
            resolution=OutputResolution(100),
            padding=PhysicalPadding(
                top=self._mm("2.54"),
                right=self._mm("5.08"),
                bottom=self._mm("7.62"),
                left=self._mm("10.16"),
            ),
        )

        resolved = output.resolve()
        result = FakeRenderer().render(self._render_request(output))

        self.assertEqual(resolved.pixel_size, ImageSize(200, 100))
        self.assertEqual(resolved.pixel_padding, PixelPadding(10, 20, 30, 40))
        self.assertEqual(result.pixel_size, ImageSize(200, 100))
        self.assertEqual(result.physical_size, output.size)
        self.assertEqual(result.resolution, OutputResolution(100))

    def test_output_rejects_invalid_sizes_and_padding(self) -> None:
        with self.assertRaises(InvalidRenderOutputError):
            ImageSize(0, 100)

        with self.assertRaises(InvalidRenderOutputError):
            OutputResolution(0)

        with self.assertRaises(InvalidRenderOutputError):
            PixelPadding(0, -1, 0, 0)

        with self.assertRaises(InvalidRenderOutputError):
            PhysicalRenderOutput(
                size=PhysicalSize(self._degrees("90"), self._mm("10")),
                resolution=OutputResolution(100),
            ).resolve()

    def test_camera_framing_uses_margin_ratio(self) -> None:
        framing = FitCameraFraming(FrameWholeScene(), margin_ratio=0.25)

        self.assertEqual(framing.margin_ratio, 0.25)
        with self.assertRaises(ValueError):
            FitCameraFraming(FrameWholeScene(), margin_ratio=-0.1)

    def test_fixed_camera_framing_wraps_resolved_orthographic_frame(self) -> None:
        frame = ResolvedOrthographicCameraFrame(
            eye=(0, -100, 50),
            target=(0, 0, 0),
            up=(0, 0, 1),
            xmag=10,
            ymag=8,
            znear=0.01,
            zfar=1000,
        )

        framing = FixedCameraFraming(frame)

        self.assertEqual(framing.frame, frame)
        with self.assertRaises(ValueError):
            ResolvedOrthographicCameraFrame(
                eye=(0, 0, 0),
                target=(0, 0, 0),
                up=(0, 0, 1),
                xmag=0,
                ymag=1,
                znear=0.01,
                zfar=1000,
            )

    def test_interpolates_resolved_orthographic_camera_frame(self) -> None:
        start = ResolvedOrthographicCameraFrame(
            eye=(0, 0, 10),
            target=(0, 0, 0),
            up=(0, 0, 1),
            xmag=10,
            ymag=8,
            znear=0.01,
            zfar=1000,
        )
        end = ResolvedOrthographicCameraFrame(
            eye=(10, 20, 30),
            target=(2, 4, 6),
            up=(0, 0, 1),
            xmag=20,
            ymag=12,
            znear=0.11,
            zfar=1200,
        )

        frame = interpolate_orthographic_camera_frame(start, end, 0.25)

        self.assertEqual(frame.eye, (2.5, 5.0, 15.0))
        self.assertEqual(frame.target, (0.5, 1.0, 1.5))
        self.assertEqual(frame.up, (0.0, 0.0, 1.0))
        self.assertEqual(frame.xmag, 12.5)
        self.assertEqual(frame.ymag, 9.0)
        self.assertAlmostEqual(frame.znear, 0.035)
        self.assertEqual(frame.zfar, 1050.0)

    def test_edge_style_validates_settings(self) -> None:
        edge_style = EdgeStyle(
            FixedEdgeShading(RgbaColor(0.1, 0.2, 0.3)),
            crease_angle_degrees=25,
            surface_offset_mm=0.02,
            width_mm=0.1,
        )

        self.assertEqual(edge_style.crease_angle_degrees, 25)
        self.assertEqual(edge_style.surface_offset_mm, 0.02)
        self.assertEqual(edge_style.width_mm, 0.1)
        self.assertIsInstance(EdgeStyle(NoEdgeShading()).shading, NoEdgeShading)
        with self.assertRaises(ValueError):
            EdgeStyle(
                FixedEdgeShading(RgbaColor(0.1, 0.2, 0.3)),
                crease_angle_degrees=181,
            )
        with self.assertRaises(ValueError):
            EdgeStyle(
                FixedEdgeShading(RgbaColor(0.1, 0.2, 0.3)),
                surface_offset_mm=-0.01,
            )
        with self.assertRaises(ValueError):
            EdgeStyle(FixedEdgeShading(RgbaColor(0.1, 0.2, 0.3)), width_mm=0.0)
        with self.assertRaises(ValueError):
            RelativeEdgeShading(lightness_delta=1.01)

    def test_render_environment_defaults_and_validation(self) -> None:
        environment = RenderEnvironment()

        self.assertFalse(environment.shadows.enabled)
        self.assertFalse(environment.floor.enabled)

        enabled = RenderEnvironment(
            shadows=ShadowSettings(enabled=True),
            floor=FloorSettings(
                enabled=True,
                color=RgbColor(0.9, 0.9, 0.9),
                offset_z=self._mm("1"),
                padding=self._mm("20"),
            ),
        )

        self.assertTrue(enabled.shadows.enabled)
        self.assertTrue(enabled.floor.enabled)
        with self.assertRaises(ValueError):
            FloorSettings(offset_z=self._mm("-1"))

    def test_render_scene_selects_framing_objects(self) -> None:
        first = self._render_object("first")
        hidden = self._render_object("hidden", style=RenderStyle(Invisible()))
        transparent = self._render_object(
            "transparent",
            style=RenderStyle(Transparent(0.0)),
        )
        second = self._render_object("second")
        scene = RenderScene(
            objects=(first, hidden, transparent, second),
            background=RgbaColor(1.0, 1.0, 1.0),
        )

        self.assertEqual(
            scene.get_framing_objects(FrameWholeScene()),
            (first, hidden, transparent, second),
        )
        self.assertEqual(
            scene.get_framing_objects(FrameVisibleObjects()),
            (first, second),
        )
        self.assertEqual(
            scene.get_framing_objects(FrameObjects(("second", "first"))),
            (second, first),
        )

        with self.assertRaises(UnknownRenderObjectError):
            scene.get_framing_objects(FrameObjects(("missing",)))

    def test_render_request_diff_adds_initial_objects(self) -> None:
        current = self._render_request(PixelRenderOutput(ImageSize(100, 50)))

        delta = diff_render_requests(None, current)

        self.assertFalse(delta.full_reset)
        self.assertEqual(delta.request, current)
        self.assertEqual(
            [type(change) for change in delta.object_changes],
            [AddRenderObject],
        )

    def test_render_request_diff_updates_only_changed_objects(self) -> None:
        output = PixelRenderOutput(ImageSize(100, 50))
        previous = self._render_request(output)
        changed = self._render_object("brick-1", RenderStyle(Transparent(0.5)))
        added = self._render_object("brick-2")
        current = dataclasses.replace(
            previous,
            scene=dataclasses.replace(previous.scene, objects=(changed, added)),
        )

        delta = diff_render_requests(previous, current)

        changes_by_type: dict[type[RenderObjectChange], int] = {}
        for change in delta.object_changes:
            changes_by_type[type(change)] = changes_by_type.get(type(change), 0) + 1
        self.assertEqual(changes_by_type[UpdateRenderObject], 1)
        self.assertEqual(changes_by_type[AddRenderObject], 1)

    def test_render_request_diff_removes_missing_objects(self) -> None:
        output = PixelRenderOutput(ImageSize(100, 50))
        previous = dataclasses.replace(
            self._render_request(output),
            scene=RenderScene(
                objects=(
                    self._render_object("brick-1"),
                    self._render_object("brick-2"),
                ),
                background=RgbaColor(0.95, 0.95, 0.95),
            ),
        )
        current = self._render_request(output)

        delta = diff_render_requests(previous, current)

        self.assertEqual(
            [type(change) for change in delta.object_changes],
            [RemoveRenderObject],
        )

    def _render_request(self, output) -> RenderRequest:
        return RenderRequest(
            scene=RenderScene(
                objects=(self._render_object("brick-1"),),
                background=RgbaColor(0.95, 0.95, 0.95),
            ),
            scene_preset=ScenePreset(
                name="test",
                camera=DirectionalCamera(
                    direction=DirectionVector(
                        self._none("1"),
                        self._none("-1"),
                        self._none("1"),
                    ),
                    up=DirectionVector(
                        self._none("0"),
                        self._none("0"),
                        self._none("1"),
                    ),
                ),
                lights=(AmbientLight(RgbColor(1.0, 1.0, 1.0), intensity=0.5),),
            ),
            output=output,
            framing=FitCameraFraming(FrameWholeScene()),
        )

    def _render_object(
        self,
        value: str,
        style: RenderStyle | None = None,
    ) -> RenderObject:
        return RenderObject(
            id=value,
            model=FileModelReference(f"{value}.3mf"),
            materialization=SingleRenderMaterial(MaterialId("red")),
            transform=IdentityStep(),
            style=style or RenderStyle(),
        )

    def _mm(self, value: str) -> Distance:
        return Distance(decimal.Decimal(value), DistanceUnit.MILLIMETERS)

    def _degrees(self, value: str) -> Angle:
        return Angle(decimal.Decimal(value), AngleUnit.DEGREES)

    def _none(self, value: str) -> Number:
        return Number(decimal.Decimal(value))
