"""Generate and round-trip static pile drafts with and without native physics."""

import dataclasses
import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bricklib_application.app import BricklibApplication
from bricklib_application.compositions import save_generated_composition
from bricklib_application.scattering import Pose, Shape, default_scatterer
from bricklib_application.set_composition import prepare_set_composition
from bricklib_server.server import BricklibApiRouter, BricklibServerConfig
from bricklib_workspace.project.project_loader import ProjectLoader


class Layout:
    def scatter(self, shapes, seed):
        self.shapes = shapes
        return [Pose((index, seed, 0), (0, 0, 90)) for index in range(len(shapes))]


class ScatteringTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name) / "basic"
        shutil.copytree("examples/basic", root)
        project = root / "project"
        self.app = BricklibApplication(project, ProjectLoader().load_project(project))
        self.layout = Layout()

    def generate(self, **kwargs):
        return prepare_set_composition(
            self.app, "set-001", "pile", scatterer=self.layout, **kwargs
        )

    def test_inventory_and_static_roundtrip(self):
        result = self.generate(seed=23)
        detail = result["detail"]
        self.assertFalse(result["existing"])
        self.assertEqual(len(detail["instances"]), 10)
        self.assertIs(self.layout.shapes[0], self.layout.shapes[3])
        self.assertEqual(
            detail["instances"][0]["materialized_brick_id"], "example.brick-01-default"
        )
        self.assertEqual(detail["instances"][-1]["position_mm"], [9, 23, 0])
        self.assertEqual([v["id"] for v in detail["views"]], ["cover", "overview"])
        self.assertEqual(detail["floor_position"], "fixed")
        self.assertEqual(detail["floor_z_mm"], 0)
        detail["views"][0]["pitch_degrees"] = -49
        save_generated_composition(self.app, "set-001", "pile", result, False)
        updated = self.generate(seed=32, scene_preset_id="default-trimetric-flat")
        self.assertEqual(
            updated["detail"]["scene_preset_id"], detail["scene_preset_id"]
        )
        self.assertTrue(updated["existing"])
        self.assertEqual(updated["detail"]["views"], detail["views"])
        self.assertNotEqual(updated["detail"]["instances"], detail["instances"])
        with self.assertRaisesRegex(ValueError, "exists"):
            save_generated_composition(self.app, "set-001", "pile", updated, False)

    def test_scene_changes_do_not_affect_placement_inputs(self):
        first = self.generate(seed=31)["detail"]
        shapes = self.layout.shapes
        second = self.generate(seed=31, scene_preset_id="default-trimetric-flat")[
            "detail"
        ]
        self.assertEqual(shapes, self.layout.shapes)
        self.assertEqual(first["instances"], second["instances"])
        self.assertNotEqual(first["scene_preset_id"], second["scene_preset_id"])

    def test_spares_and_empty_inventory(self):
        group = self.app.registry.sets[0]
        self.app.registry.sets = (
            dataclasses.replace(
                group,
                bricks=(dataclasses.replace(group.bricks[0], count=0, extra_count=2),),
            ),
        )
        with self.assertRaisesRegex(ValueError, "no bricks"):
            self.generate()
        result = self.generate(include_extras=True)
        self.assertEqual(len(result["detail"]["instances"]), 2)

    def test_scene_selection_ignores_names_and_honors_studio_scope(self):
        scenes = self.app.project_dir.parent / "asset-library/scene-presets"
        source = (scenes / "default-trimetric.yaml").read_text()
        (scenes / "zz-extra.yaml").write_text(
            source.replace("id: default-trimetric", "id: studio-realistic", 1)
        )
        self.app.registry = ProjectLoader().load_project(self.app.project_dir)
        self.app.registry.studio["composition"]["scene_preset_id"] = (
            "default-trimetric-flat"
        )
        self.assertEqual(
            self.generate()["detail"]["scene_preset_id"], "default-trimetric"
        )
        router = BricklibApiRouter(self.app, BricklibServerConfig("127.0.0.1", 8765))
        data = dict(set_id="set-001", composition_id="pile")
        with patch(
            "bricklib_application.set_composition.default_scatterer",
            return_value=self.layout,
        ):
            for expected in ["default-trimetric-flat", "studio-realistic"]:
                response = router.handle_post(
                    "/api/sets/scatter", json.dumps(data).encode()
                )
                self.assertEqual(response.json()["detail"]["scene_preset_id"], expected)
                data["scene_preset_id"] = "studio-realistic"

    def test_read_only_api(self):
        router = BricklibApiRouter(self.app, BricklibServerConfig("127.0.0.1", 8765))
        data = dict(set_id="set-001", composition_id="pile")
        with patch(
            "bricklib_application.set_composition.default_scatterer",
            return_value=self.layout,
        ):
            response = router.handle_post(
                "/api/sets/scatter", json.dumps(data).encode()
            )
        self.assertEqual(response.status, 200, response.json())
        self.assertEqual(len(response.json()["detail"]["instances"]), 10)
        self.assertFalse(list(self.app.project_dir.rglob("pile.yaml")))
        for invalid in [
            dict(seed=True),
            dict(include_extras=1),
            dict(composition_id="../pile"),
            dict(composition_id="assembled-line"),
        ]:
            response = router.handle_post(
                "/api/sets/scatter", json.dumps(data | invalid).encode()
            )
            self.assertEqual(response.status, 400, response.json())

    def test_missing_optional_engine(self):
        with patch.dict(sys.modules, {"rapier3d": None}):
            with self.assertRaisesRegex(ValueError, "scattering extra"):
                default_scatterer().scatter([Shape((0, 0, 0), (2, 2, 2), 8)], 1)


@unittest.skipUnless(importlib.util.find_spec("rapier3d"), "optional scattering extra")
class PhysicsTests(unittest.TestCase):
    def test_repeatable_world_and_center_offset(self):
        engine = default_scatterer()
        shape = Shape((0, 0, 0), (10, 10, 10), 1000)
        a = engine.scatter([shape], 13)
        self.assertEqual(a, engine.scatter([shape], 13))
        self.assertNotEqual(a, engine.scatter([shape], 14))
        self.assertAlmostEqual(a[0].position_mm[2], 5, delta=0.1)
        shifted = engine.scatter([dataclasses.replace(shape, center=(3, 4, 0))], 13)
        self.assertEqual(a[0].rotation_degrees, shifted[0].rotation_degrees)
        import math

        self.assertAlmostEqual(
            math.dist(a[0].position_mm, shifted[0].position_mm), 5, places=4
        )
