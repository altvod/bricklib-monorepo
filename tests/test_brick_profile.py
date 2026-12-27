"""Card composition and camera invariants without an OpenGL context."""

import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from bricklib_application.app import _BRICK_INSTANCE_ID, BricklibApplication
from bricklib_application.brick_profile import _views
from bricklib_application.profile_card import (
    _connection_images,
    _entry,
    connection_grid,
    profile_options,
)
from bricklib_core.colors.model import RgbaColor
from bricklib_rendering_pyrender.annotations import PortArrow
from bricklib_rendering_pyrender.port_layers import _crossings, _glyph, port_layers
from bricklib_workspace.project.project_loader import ProjectLoader


class BrickProfileTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        project = Path(__file__).resolve().parents[1] / "examples/basic/project"
        registry = ProjectLoader().load_project(str(project))
        cls.app = BricklibApplication(project, registry)
        cls.connections = next(
            g.connections
            for g in registry.asset_libraries[0].library.brick_geometries
            if g.id.value == "brick-01"
        )

    def test_fixed_sizes_and_defaults(self):
        self.assertEqual(
            profile_options({}),
            dict(width=3600, height=2400, connections="standard"),
        )
        # Older clients may still submit the removed preference.
        self.assertEqual(profile_options({"transparent": True}), profile_options({}))
        for layout, size in (("portrait", (2400, 3600)), ("square", (3000, 3000))):
            options = profile_options({"layout": layout})
            self.assertEqual((options["width"], options["height"]), size)
        for settings in (
            {"connections": "hidden"},
            {"layout": "wide"},
            True,
        ):
            with self.assertRaises(ValueError):
                profile_options(settings)

    def test_transmission_samples_white_before_card_compositing(self):
        state, instantiator = self.app._make_processor_with_brick(
            self.app._resolve_materialized_brick("example.brick-01-default"),
            _BRICK_INSTANCE_ID,
        )
        views = _views(
            self.app,
            state,
            instantiator,
            np.array([[-10, -10, -10], [10, 10, 10]]),
            self.app.get_default_scene_preset_id(),
        )
        self.assertEqual(
            [view.scene.background for view in views], [RgbaColor(1, 1, 1, 0)] * 10
        )

    def test_formulas_retain_source_order_and_units(self):
        bottom = next(c for c in self.connections if c.name.name == "bottom")
        self.assertEqual(
            _entry(bottom, False), [("bottom", True), ("block-socket", False)]
        )
        self.assertEqual(
            _entry(bottom, True)[2:],
            [
                ("Rotate X   180 deg", False),
                ("Translate (0, 0, -[block_size] / 2)", False),
            ],
        )

    def test_grid_decides_once_and_preserves_every_connection(self):
        self.assertTrue(connection_grid(self.connections[:2], 3400, 700, "auto")[0])
        self.assertFalse(connection_grid(self.connections[:2], 400, 130, "auto")[0])
        dense = (self.connections * 6)[:33]
        for mode in ("detailed", "auto", "standard"):
            detailed, grid = connection_grid(dense, 2800, 1400, mode)
            self.assertEqual(detailed, mode == "detailed")
            self.assertEqual(len(grid[-1]), 33)
            self.assertTrue(all((len(entry) > 2) == detailed for entry in grid[-1]))

    def test_opposing_ports_share_one_projection(self):
        vertices = np.array([[-0.8, -0.8, 0], [0.8, -0.8, 0], [0, 0.8, 0]])
        meshes = [(vertices, np.array([[0, 1, 2]]))]
        top = PortArrow("top", (0, 0.3, -0.5), (0, 1, 0))
        bottom = PortArrow("bottom", (0, -0.3, 0.5), (0, -1, 0))
        _, (upper, lower) = port_layers(np.eye(4), meshes, [top, bottom], 1, size=256)
        self.assertLess(upper.y.max(), lower.y.min())
        self.assertFalse(upper.layers.any())
        self.assertTrue(lower.layers.any())

        # Occlusion reduces the contrast of both ink and white outline.
        base = Image.new("RGBA", (256, 256), (220, 220, 220, 255))
        front, back = (
            np.asarray(image) for image in _connection_images(base, [upper, lower])
        )
        self.assertTrue((front[upper.y[upper.ink], upper.x[upper.ink], 0] == 23).all())
        hidden = lower.layers > 0
        red = back[lower.y, lower.x, 0]
        self.assertTrue((red[hidden & lower.ink] > 23).all())
        self.assertTrue((red[hidden & ~lower.ink] < 255).all())

    def test_partial_occlusion_opening_and_duplicate_triangle_boundaries(self):
        # A hole at column 2. Two panels touch along each diagonal.
        triangles = []
        for z in (-0.6, 0.3):
            for x in (0, 3):
                a, b, c, d = (x, 0, z), (x + 2, 0, z), (x + 2, 2, z), (x, 2, z)
                triangles.extend([[a, b, c], [a, c, d]])
        counts = _crossings(
            np.array(triangles),
            np.arange(5),
            np.zeros(5, int),
            np.array([-0.8, 0, 0.8, 0.8, 0]),
        )
        self.assertEqual(counts.tolist(), [0, 1, 0, 2, 1])

    def test_depth_along_shaft_and_head_on_symbols(self):
        start = np.array([50.0, 50.0, -0.5])
        x, _, depth, _ = _glyph(start, np.array([110.0, 50.0, 0.5]), 100, 128)
        self.assertTrue((depth[x < 65] < 0).all())
        self.assertTrue((depth[x > 90] > 0).all())
        for direction, cross in ((0.5, False), (-0.9, True)):
            x, y, _, ink = _glyph(start, np.array([50.0, 50.0, direction]), 200, 128)
            self.assertEqual(ink[(x == 54) & (y == 54)].item(), cross)
