"""Composition storage, export and rendering regression tests."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from bricklib_application.app import BricklibApplication
from bricklib_application.compositions import instance_transform, placement
from bricklib_rendering_pyrender.matrix import transformation_to_matrix
from bricklib_server.server import BricklibApiRouter, BricklibServerConfig
from bricklib_workspace.project.project_loader import ProjectLoader


def ref(kind, name):
    return dict(owner=dict(type="project", id="example-project"), kind=kind, id=name)


class CompositionTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name) / "basic"
        shutil.copytree(Path("examples/basic"), root)
        self.project = root / "project"
        self.app = BricklibApplication(
            self.project, ProjectLoader().load_project(str(self.project))
        )
        self.router = BricklibApiRouter(
            self.app, BricklibServerConfig("127.0.0.1", 8765)
        )
        self.target = ref("composition", "house")
        self.request = dict(
            asset_ref=ref("manual", "three-block-line"),
            updated_content=(
                self.project / "manuals/three-block-line.bams"
            ).read_text(),
            composition_id="house",
        )

    def post(self, path, **data):
        response = self.router.handle_post("/api/" + path, json.dumps(data).encode())
        self.assertEqual(response.status, 200, response.json())
        return response.json()

    def export(self):
        groups = self.post("manuals/composition", **self.request)["groups"]
        self.assertEqual(len(groups), 3)
        return self.post("manuals/composition", **self.request, group=groups[0])[
            "detail"
        ]

    def test_manual_style_takes_precedence_over_composition_default(self):
        self.app.registry.studio["composition"]["scene_preset_id"] = (
            "default-trimetric-flat"
        )
        self.assertEqual(self.export()["scene_preset_id"], "default-trimetric")
        self.request["scene_preset_id"] = "default-trimetric-flat"
        self.assertEqual(self.export()["scene_preset_id"], "default-trimetric-flat")
        self.request.pop("scene_preset_id")
        self.app.registry.manual_styles = ()
        self.assertEqual(self.export()["scene_preset_id"], "default-trimetric-flat")

    def test_floor_position(self):
        from marshmallow import ValidationError

        from bricklib_application.compositions import composition_request
        from bricklib_workspace.serialization.schemas.composition import (
            CompositionSchema,
        )

        data = self.export()
        schema = CompositionSchema()
        for invalid in [
            dict(floor_position="fixed"),
            dict(floor_z_mm=0),
            dict(floor_position="bad"),
        ]:
            with self.assertRaises(ValidationError):
                schema.load(data | invalid)
        for settings in [
            {},
            dict(floor_position="geometry"),
            dict(floor_position="fixed", floor_z_mm=-3.5),
        ]:
            config = schema.load(data | settings)
            for view in config["views"]:
                floor = composition_request(self.app, config, view).environment.floor
                self.assertEqual(
                    floor.position, settings.get("floor_position", "bounds")
                )
                self.assertEqual(floor.fixed_z.value, settings.get("floor_z_mm", 0))

    def test_roundtrip(self):
        data = self.export()
        self.assertEqual([v["yaw_degrees"] for v in data["views"]], [0, 90, 180, 270])
        self.assertEqual(len(data["instances"]), 7)
        data.update(floor_position="fixed", floor_z_mm=0.0)
        data["views"][1].update(yaw_degrees=42, camera_preset_id="default-isometric")
        created = self.post(
            "assets/create",
            asset_ref=self.target,
            source_path_name="custom.yaml",
            detail_data=data,
        )
        self.assertTrue(created["can_save"], created)
        content = (self.project / "compositions/custom.yaml").read_text()
        self.assertEqual(yaml.safe_load(content), data)
        self.assertEqual(self.export(), data)
        result = self.post(
            "assets/render-structured-source", asset_ref=self.target, content=content
        )
        self.assertEqual(result["data"], data)
        invalid = content.replace("example.brick-01-default", "example.unknown")
        checked = self.post(
            "assets/check-updates",
            asset_ref=self.target,
            updates=dict(source=dict(content=invalid)),
        )
        self.assertFalse(checked["can_save"])
        self.assertTrue(checked["diagnostics"])
        self.app.validate_project()

    def test_set_export(self):
        group = self.app.registry.sets[0]
        manual = group.manuals[0]
        data = self.post(
            "manuals/composition",
            asset_ref=ref("manual", manual.id.value),
            updated_content=(self.project / manual.path).read_text(),
            composition_id="house",
            group="subassembly-1",
        )["detail"]
        self.assertEqual(
            data["instances"][0]["materialized_brick_id"], "example.brick-01-default"
        )
        result = self.post(
            "assets/create",
            asset_ref=self.target,
            source_path_name="saved.yaml",
            structural_parent=dict(type="asset", asset_ref=ref("set", group.id.value)),
            detail_data=data,
        )
        self.assertTrue(result["can_save"], result)
        self.assertEqual(
            self.app.registry.sets[0].compositions[0].owner_set_id, group.id
        )

    def test_rotation_round_trip(self):
        for pitch in (-90, 0, 45, 90, 160):
            pose = instance_transform(
                dict(position_mm=[2, -3, 8], rotation_degrees=[43, pitch, -26])
            )
            restored = instance_transform(placement(pose))
            for a, b in zip(
                transformation_to_matrix(pose),
                transformation_to_matrix(restored),
                strict=True,
            ):
                for x, y in zip(a, b, strict=True):
                    self.assertAlmostEqual(x, y)

    def test_create_blank_and_rename(self):
        result = self.post(
            "assets/create", asset_ref=self.target, source_path_name="custom.yaml"
        )
        self.assertTrue(result["can_save"], result)
        self.assertEqual(
            next(
                c.path for c in self.app.registry.compositions if c.id.value == "house"
            ),
            Path("compositions/custom.yaml"),
        )
        data = self.export()
        self.assertEqual(len(data["views"]), 1)
        result = self.post(
            "assets/render-structured-source", asset_ref=self.target, detail_data=data
        )
        saved = self.post(
            "assets/save-updates",
            asset_ref=self.target,
            updates=dict(
                source=dict(content=result["content"]),
                path=dict(name="other.yml"),
                id=dict(id="new-house"),
            ),
        )
        self.assertTrue(saved["can_save"], saved)
        file = self.project / "compositions/other.yml"
        self.assertEqual(yaml.safe_load(file.read_text())["id"], "new-house")
        brick = dict(
            owner=dict(type="library", id="example"),
            kind="materialized-brick",
            id="brick-01-default",
        )
        result = self.post(
            "assets/save-updates",
            asset_ref=brick,
            updates=dict(id=dict(id="block-renamed")),
        )
        self.assertTrue(result["can_save"], result)
        self.assertIn("example.block-renamed", file.read_text())

    def test_invalid_views(self):
        data = self.export()
        for views in (
            [],
            [{"id": "a"}, {"id": "a"}],
            [{"id": "../x"}],
            [{"id": "x", "framing": {"object_ids": ["missing"]}}],
        ):
            with self.subTest(views=views):
                response = self.router.handle_post(
                    "/api/assets/render-structured-source",
                    json.dumps(
                        dict(
                            asset_ref=self.target, detail_data=data | dict(views=views)
                        )
                    ).encode(),
                )
                self.assertEqual(response.status, 400)

    def test_export_rejects_unfinished_then_ignores_buffer(self):
        source = self.request["updated_content"]
        self.request["updated_content"] = source.split("first_connection_finished =")[0]
        response = self.router.handle_post(
            "/api/manuals/composition", json.dumps(self.request).encode()
        )
        self.assertEqual(response.status, 400)
        self.assertIn("unfinished", response.json()["error"])
        self.request["updated_content"] = source.split("line = step")[0]
        result = self.post("manuals/composition", **self.request)
        self.assertEqual(len(result["detail"]["instances"]), 2)
        self.assertEqual(result["buffered"], 3)

    def test_renderers_separate_cached_views_and_keep_overlays_interactive(self):
        from unittest.mock import Mock, patch

        from bricklib_application.compositions import render_view
        from bricklib_assets.serialization.schemas.rendering import RendererPresetSchema
        from bricklib_rendering.engines import configure

        library = self.app.registry.asset_library
        self.addCleanup(setattr, library, "renderer_presets", library.renderer_presets)
        library.renderer_presets += tuple(
            RendererPresetSchema().load(
                dict(id=f"quality-{n}", engine="cycles", settings={"max_samples": n})
            )
            for n in (32, 128, 512)
        )

        data = dict(detail=self.export(), view_id="default")
        cache = self.project.parent / "renderers"
        backend = Mock()
        backend.cache_identity.return_value = ("cycles", 1)
        with (
            patch.object(
                self.app, "renderer_for_config", return_value=backend
            ) as select,
            patch(
                "bricklib_application.compositions._render", return_value=(b"png", None)
            ) as render,
        ):
            for n in (None, 32, 128, 512):
                request = (
                    data
                    if n is None
                    else {**data, "renderer_preset_id": f"quality-{n}"}
                )
                choice = (
                    configure("pyrender")
                    if n is None
                    else configure("cycles", {"max_samples": n})
                )
                backend.cache_identity.return_value = choice.identity()
                for _ in range(2):
                    render_view(self.app, request, cache_dir=cache)
                    select.assert_called_with(choice)
            self.assertEqual(render.call_count, 4)
            backend.cache_identity.return_value = ("cycles", 2)
            render_view(self.app, request, cache_dir=cache)
            self.assertEqual(render.call_count, 5)
            render_view(
                self.app, {**request, "highlight_id": "selected"}, cache_dir=cache
            )
            select.assert_called_with(configure("pyrender"))
            self.assertEqual(render.call_count, 6)
            with self.assertRaises(ValueError):
                render_view(
                    self.app, {**data, "render_profile": "realistic"}, cache_dir=cache
                )

    def test_render_and_cache(self):
        import base64
        import io
        import zipfile
        from unittest.mock import Mock

        from bricklib_rendering.framing import ResolvedOrthographicCameraFrame

        data = self.export()
        renderer = self.app._renderer = Mock()
        renderer.resolve_camera_frame.return_value = ResolvedOrthographicCameraFrame(
            (0, 0, 10), (0, 0, 0), (0, 1, 0), 4, 3, 0.1, 100
        )
        renderer.render.return_value.image = b"png"
        self.router = BricklibApiRouter(
            self.app,
            BricklibServerConfig(
                "127.0.0.1", 8765, render_cache_dir=self.project.parent / "previews"
            ),
        )
        data["views"][0]["framing"] = dict(
            type="fixed", width_mm=24, center_mm=[1, 2, 3]
        )
        first = self.post("previews/composition", detail=data, view_id="default")
        self.assertEqual(first["crop"]["center_mm"], [1, 2, 3])
        frame = renderer.render.call_args.args[0].framing.frame
        self.assertEqual((frame.xmag, frame.ymag), (12, 9))
        result = self.post("previews/composition", detail=data, all=True)
        with zipfile.ZipFile(
            io.BytesIO(base64.b64decode(result["archive"].split(",")[1]))
        ) as archive:
            self.assertEqual(
                archive.namelist(), ["default.png", "right.png", "rear.png", "left.png"]
            )
        self.assertEqual(renderer.render.call_count, 4)
        data["instances"][0]["position_mm"][0] += 1
        self.post("previews/composition", detail=data, view_id="default")
        self.assertEqual(renderer.render.call_count, 5)
        preset = (
            self.project.parent / "asset-library/scene-presets/default-trimetric.yaml"
        )
        preset.write_text(preset.read_text() + "\n")
        self.post("previews/composition", detail=data, view_id="default")
        self.assertEqual(renderer.render.call_count, 6)
        plain = renderer.render.call_args.args[0].scene.objects
        selected = data["instances"][0]["id"]
        self.post(
            "previews/composition",
            detail=data,
            view_id="default",
            highlight_id=selected,
        )
        outlined = renderer.render.call_args.args[0].scene.objects
        self.assertEqual(
            [
                obj.id
                for obj, original in zip(outlined, plain, strict=True)
                if obj != original
            ],
            [selected],
        )
        self.assertEqual(outlined[0].style.edge_style.width_mm, 0.6)
        self.post("previews/composition", detail=data, all=True, highlight_id=selected)
        self.assertEqual(renderer.render.call_args.args[0].scene.objects, plain)
        self.assertEqual(renderer.render.call_count, 10)
