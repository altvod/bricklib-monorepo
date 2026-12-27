"""Brick layout coordinates and transient render requests."""

import json
import unittest
from pathlib import Path
from unittest.mock import patch

from bricklib_application.app import BricklibApplication
from bricklib_application.brick_layout import positions, square_cell
from bricklib_server.server import BricklibApiRouter, BricklibServerConfig
from bricklib_workspace.project.project_loader import ProjectLoader


def row(kind, name, count=1):
    return dict(
        asset_ref=dict(owner=dict(type="library", id="example"), kind=kind, id=name),
        count=count,
    )


class LayoutTest(unittest.TestCase):
    def test_square_growth(self):
        self.assertEqual(
            [square_cell(i) for i in range(10)],
            [
                (0, 0),
                (1, 0),
                (0, 1),
                (1, 1),
                (2, 0),
                (2, 1),
                (0, 2),
                (1, 2),
                (2, 2),
                (3, 0),
            ],
        )

    def test_spacing_with_offset_origins(self):
        a = ((-1, -1, 4), (1, 3, 7))
        b = ((0, 1, -1), (6, 3, 4))
        self.assertEqual(
            list(positions([a, b, a], "linear", 1)),
            [[1, -1, -4], [3, -2, 1], [11, -1, -4]],
        )
        self.assertEqual(
            list(positions([a, b, a], "square", 1)),
            [[0, -1, -4], [4, -2, 1], [0, 4, -4]],
        )


class LayoutPreviewTest(unittest.TestCase):
    def setUp(self):
        project = Path("examples/basic/project").resolve()
        self.registry = ProjectLoader().load_project(str(project))
        self.app = BricklibApplication(project, self.registry)
        self.router = BricklibApiRouter(
            self.app, BricklibServerConfig("127.0.0.1", 8765)
        )

    def preview(self, bricks):
        data = dict(
            scene_preset_id="default-trimetric", placement="square", bricks=bricks
        )
        return self.router.handle_post(
            "/api/previews/brick-layout", json.dumps(data).encode()
        )

    def test_layout_render(self):
        with patch(
            "bricklib_application.brick_layout._render", return_value=(b"png", None)
        ) as render:
            for kind, name in [
                ("brick-geometry", "brick-01"),
                ("materialized-brick", "brick-01-default"),
            ]:
                response = self.preview(
                    [
                        row(kind, name),
                        row(kind, name.replace("01", "02")),
                        row(kind, name),
                    ]
                )
                self.assertEqual(response.status, 200, response.json())
                items = response.json()["instances"]
                self.assertEqual(len(items), 3)
                self.assertLess(items[0]["position_mm"][0], items[1]["position_mm"][0])
                self.assertIs(self.app.registry, self.registry)
                assets = render.call_args.kwargs["layout_assets"]
                self.assertIs(assets[0], assets[2])
                self.assertNotEqual(assets[0].model, assets[1].model)
                if kind == "brick-geometry":
                    self.assertNotIn("materialized_brick_id", items[0])
                else:
                    self.assertEqual(
                        items[0]["materialized_brick_id"], "example." + name
                    )

    def test_invalid_layout(self):
        for rows in [
            [],
            [row("brick-geometry", "brick-01", 0)],
            [
                row("brick-geometry", "brick-01"),
                row("materialized-brick", "brick-01-default"),
            ],
        ]:
            self.assertEqual(self.preview(rows).status, 400)
