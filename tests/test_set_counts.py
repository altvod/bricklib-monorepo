"""Quantity contracts for manual stock, structured YAML and document tiles."""

import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from marshmallow import ValidationError

from bricklib_application.app import (
    BricklibApplication,
    _ApplicationInventoryContentResolver,
)
from bricklib_application.manual_editor.runtime import inventory
from bricklib_assets.references import AssetRef, ProjectRef
from bricklib_documents.model import SetInventorySection
from bricklib_workspace.assets.editing.dtos import source_data_from_detail
from bricklib_workspace.project.project_loader import ProjectLoader
from bricklib_workspace.project.project_schema import BrickSetBrickSchema


class SetCountsTest(unittest.TestCase):
    def test_quantities_round_trip(self):
        ref = AssetRef(ProjectRef("example-project"), "set", "set-001")
        row = dict(
            alias="block",
            materialized_brick_id="brick-01-default",
            count=0,
            extra_count=2,
        )
        data = source_data_from_detail(ref, {"bricks": [row]})
        self.assertEqual(data["bricks"], [row])
        for field in ("count", "extra_count"):
            for value in (-1, 0.5, True, None):
                with (
                    self.subTest(field=field, value=value),
                    self.assertRaises(ValidationError),
                ):
                    BrickSetBrickSchema().load({**row, field: value})

    def test_zero_stock_and_packaging(self):
        root = Path("examples/basic/project").resolve()
        project = ProjectLoader().load_project(str(root))
        original = project.sets[0]
        block, connector, top = original.bricks
        bricks = (
            replace(block, count=0, extra_count=3),
            replace(connector, extra_count=1),
            replace(top, materialized_brick_id="example.brick-02-default"),
        )
        project = replace(project, sets=(replace(original, bricks=bricks),))
        self.assertEqual(
            [row["count"] for row in inventory(project, "set-001")], [0, 6]
        )
        resolver = _ApplicationInventoryContentResolver(
            BricklibApplication(root, project)
        )
        with patch.object(type(resolver), "_render_inventory_preview"):
            for extras, expected in [(False, [6]), (True, [3, 7])]:
                section = SetInventorySection(
                    name="parts", set_id="set-001", include_extras=extras
                )
                items = resolver.resolve_inventory(section).inventory_items
                self.assertEqual([item.count for item in items], expected)
