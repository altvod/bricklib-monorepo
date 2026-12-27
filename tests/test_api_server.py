from __future__ import annotations

import json
import shutil
import tempfile
import textwrap
import threading
import time
import unittest
from http import HTTPStatus
from pathlib import Path
from unittest.mock import patch

import yaml

from bricklib_application.app import (
    BricklibApplication,
    DocumentDraftExportResult,
    DocumentDraftImagesRenderResult,
    DocumentOutputFormat,
)
from bricklib_application.previews import _asset_ref_from_payload
from bricklib_application.rendering import RenderFileResult
from bricklib_application.videos import VideoDraftExportResult, VideoExportResult
from bricklib_core.ids.asset_library import ScenePresetId
from bricklib_core.model_inspection.model import ModelInspection, ModelPart
from bricklib_core.models.reference import FileModelReference
from bricklib_execution.model import TaskExecutionError, TaskSpec
from bricklib_execution.observer import TaskWorkerAssignment
from bricklib_execution.orchestrator import WorkerOrchestrator
from bricklib_rendering.composition.model import RasterImage
from bricklib_rendering.output import ImageSize
from bricklib_server.http import (
    _DOCUMENT_DRAFT_PREVIEW_CACHE_VERSION,
    BricklibServerConfig,
)
from bricklib_server.operations import OperationManager
from bricklib_server.previews import _document_draft_preview_cache_key
from bricklib_server.server import BricklibApiRouter
from bricklib_tasks.worker_task_types import (
    ASSEMBLY_CAPABILITIES,
    RENDER_CAPABILITIES,
    TASK_DOCUMENT_DRAFT_PREVIEW,
    TASK_VIDEO_EXPORT,
)
from bricklib_workspace.project.project_loader import ProjectLoader


class BricklibApiServerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.project_path = (
            Path(__file__).resolve().parents[1] / "examples/basic" / "project"
        )
        registry = ProjectLoader().load_project(str(self.project_path))
        self.app = BricklibApplication(self.project_path, registry)

    def _library_asset_source(self, relative_path: str) -> str:
        return (self.project_path.parent / "asset-library" / relative_path).read_text(
            encoding="utf-8"
        )

    def test_health_endpoint_reports_loaded_project(self) -> None:
        response = _router(self.app).handle_get("/api/health")
        payload = response.json()

        self.assertEqual(response.status, HTTPStatus.OK)
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["project_id"], "example-project")
        self.assertFalse(payload["ui_enabled"])

    def test_project_endpoint_returns_overview(self) -> None:
        payload = _router(self.app).handle_get("/api/project").json()

        self.assertEqual(payload["id"], "example-project")
        self.assertEqual(payload["counts"]["libraries"], 1)
        self.assertEqual(payload["libraries"][0]["id"], "example")

    def test_preview_capabilities_endpoint_reports_cache_and_modes(self) -> None:
        payload = (
            _router(
                self.app,
                render_cache_dir=Path("cache/previews"),
            )
            .handle_get("/api/previews/capabilities")
            .json()
        )

        self.assertEqual(payload["render_cache_dir"], "cache/previews")
        modes = [item["editor_mode"] for item in payload["capabilities"]]
        self.assertIn("brick-geometry", modes)
        self.assertIn("materialized-brick", modes)
        self.assertIn("material", modes)
        self.assertIn("transform-template", modes)
        self.assertIn("camera", modes)
        self.assertIn("lighting", modes)
        self.assertIn("scene", modes)
        self.assertIn("document", modes)
        camera = next(
            item for item in payload["capabilities"] if item["editor_mode"] == "camera"
        )
        lighting = next(
            item
            for item in payload["capabilities"]
            if item["editor_mode"] == "lighting"
        )
        scene = next(
            item for item in payload["capabilities"] if item["editor_mode"] == "scene"
        )
        materialized = next(
            item
            for item in payload["capabilities"]
            if item["editor_mode"] == "materialized-brick"
        )
        material = next(
            item
            for item in payload["capabilities"]
            if item["editor_mode"] == "material"
        )
        brick_geometry = next(
            item
            for item in payload["capabilities"]
            if item["editor_mode"] == "brick-geometry"
        )
        bams = next(
            item
            for item in payload["capabilities"]
            if item["editor_mode"] == "bams-script"
        )
        self.assertTrue(brick_geometry["preview_available"])
        self.assertEqual(brick_geometry["status"], "available")
        self.assertEqual(
            brick_geometry["view_controls"],
            {"enabled": True, "modes": ["camera", "object"]},
        )
        self.assertTrue(materialized["preview_available"])
        self.assertEqual(materialized["status"], "available")
        self.assertEqual(
            materialized["view_controls"],
            {"enabled": True, "modes": ["camera", "object"]},
        )
        self.assertEqual(
            camera["view_controls"],
            {"enabled": True, "modes": ["object"]},
        )
        self.assertEqual(
            lighting["view_controls"],
            {"enabled": True, "modes": ["camera", "object"]},
        )
        self.assertEqual(
            scene["view_controls"],
            {"enabled": True, "modes": ["object"]},
        )
        self.assertTrue(material["preview_available"])
        self.assertEqual(material["status"], "available")
        self.assertTrue(bams["preview_available"])
        self.assertEqual(bams["status"], "available")

    def test_materialized_brick_preview_renders_and_reuses_cache(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            render_cache_dir = Path(temporary_dir) / "render-cache"
            app = FakePreviewApplication(self.app)
            router = _router(app, render_cache_dir=render_cache_dir)

            first = router.handle_get(
                "/api/previews/asset?"
                "library_id=example&asset_type=materialized-brick&"
                "asset_id=brick-01-default&preview_width=448&preview_height=112&"
                "preview_scale=2"
            ).json()
            second = router.handle_get(
                "/api/previews/asset?"
                "library_id=example&asset_type=materialized-brick&"
                "asset_id=brick-01-default&preview_width=448&preview_height=112&"
                "preview_scale=2"
            ).json()

            self.assertEqual(first["status"], "ready")
            self.assertFalse(first["cache_hit"])
            self.assertTrue(first["preview_url"].startswith("/api/previews/cache/"))
            self.assertEqual(first["preview_width"], 448)
            self.assertEqual(first["preview_height"], 112)
            self.assertEqual(first["preview_scale"], 2)
            self.assertEqual(first["render_width"], 896)
            self.assertEqual(first["render_height"], 224)
            self.assertEqual(second["status"], "ready")
            self.assertTrue(second["cache_hit"])
            self.assertEqual(app.rendered_specs, ["example.brick-01-default"])

            image = router.handle_get(first["preview_url"])
            self.assertEqual(image.status, HTTPStatus.OK)
            self.assertEqual(image.content_type, "image/png")
            self.assertEqual(image.body, b"preview-png")

    def test_generated_object_preview_renders_and_reuses_cache(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            render_cache_dir = Path(temporary_dir) / "render-cache"
            app = FakePreviewApplication(self.app)
            router = _router(app, render_cache_dir=render_cache_dir)

            first = router.handle_get(
                "/api/previews/asset?"
                "library_id=example&asset_type=material&asset_id=example-material&"
                "preview_width=320&preview_height=180&preview_scale=2&"
                "generated_object_shape=dodecahedron&generated_object_size=35"
            ).json()
            second = router.handle_get(
                "/api/previews/asset?"
                "library_id=example&asset_type=material&asset_id=example-material&"
                "preview_width=320&preview_height=180&preview_scale=2&"
                "generated_object_shape=dodecahedron&generated_object_size=35"
            ).json()

            self.assertEqual(first["status"], "ready")
            self.assertFalse(first["cache_hit"])
            self.assertEqual(first["generated_object_shape"], "dodecahedron")
            self.assertEqual(first["generated_object_size"], 35.0)
            self.assertEqual(first["render_width"], 640)
            self.assertEqual(first["render_height"], 360)
            self.assertEqual(second["status"], "ready")
            self.assertTrue(second["cache_hit"])
            self.assertEqual(
                app.rendered_generated_previews,
                [("material", "example-material", "dodecahedron", 35.0)],
            )

    def test_scene_preset_preview_defaults_to_object_rotation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            render_cache_dir = Path(temporary_dir) / "render-cache"
            app = FakePreviewApplication(self.app)
            router = _router(app, render_cache_dir=render_cache_dir)

            payload = router.handle_get(
                "/api/previews/asset?"
                "library_id=example&asset_type=scene-preset&"
                "asset_id=default-trimetric-flat&preview_width=320&"
                "preview_height=180&preview_scale=2&preview_yaw=15"
            ).json()

            self.assertEqual(payload["status"], "ready")
            self.assertEqual(payload["preview_view"]["mode"], "object")
            self.assertEqual(payload["preview_view"]["yaw_degrees"], 15)
            self.assertEqual(
                app.rendered_generated_previews,
                [("scene-preset", "default-trimetric-flat", "cube", 20.0)],
            )
            self.assertIsNone(app.rendered_generated_options[0].camera_override)
            self.assertIsNotNone(app.rendered_generated_options[0].object_transform)

    def test_scene_preset_preview_rejects_camera_rotation(self) -> None:
        response = _router(
            self.app,
            render_cache_dir=Path("cache/previews"),
        ).handle_get(
            "/api/previews/asset?"
            "library_id=example&asset_type=scene-preset&"
            "asset_id=default-trimetric-flat&preview_width=320&"
            "preview_height=180&preview_scale=2&preview_view_mode=camera&"
            "preview_yaw=15"
        )

        self.assertEqual(response.status, HTTPStatus.BAD_REQUEST)
        self.assertIn(
            "Expected preview_view_mode for scene-preset to be 'object'",
            response.json()["error"],
        )

    def test_brick_geometry_port_options_report_compatible_matches(self) -> None:
        content = self._library_asset_source("brick-geometries/brick-01-block.yaml")

        payload = _post_json(
            _router(self.app),
            "/api/previews/brick-geometry/ports/options",
            {
                "asset_ref": _asset_ref("example", "brick-geometry", "brick-01"),
                "updated_content": content,
            },
        )

        self.assertEqual(payload["status"], "ready")
        groups = {group["connection_port_id"]: group for group in payload["groups"]}
        self.assertIn("block-socket", groups)
        group = groups["block-socket"]
        self.assertEqual(
            [item["name"] for item in group["target_connections"]],
            ["top", "bottom", "right", "left", "back", "front"],
        )
        self.assertEqual(group["compatible_connection_port_ids"], ["connector-half"])
        compatible = {
            geometry["asset_id"]: [item["name"] for item in geometry["connections"]]
            for geometry in group["compatible_geometries"]
        }
        self.assertEqual(compatible["brick-02"], ["top", "bottom"])

    def test_brick_geometry_port_options_use_draft_source(self) -> None:
        content = self._library_asset_source(
            "brick-geometries/brick-02-connector.yaml"
        ).replace("name: top", "name: preview-top", 1)

        payload = _post_json(
            _router(self.app),
            "/api/previews/brick-geometry/ports/options",
            {
                "asset_ref": _asset_ref("example", "brick-geometry", "brick-02"),
                "updated_content": content,
            },
        )

        groups = {group["connection_port_id"]: group for group in payload["groups"]}
        self.assertEqual(
            [item["name"] for item in groups["connector-half"]["target_connections"]],
            ["preview-top", "bottom"],
        )

    def test_brick_geometry_port_preview_renders_and_varies_cache(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            render_cache_dir = Path(temporary_dir) / "render-cache"
            app = FakePreviewApplication(self.app)
            router = _router(app, render_cache_dir=render_cache_dir)
            content = self._library_asset_source("brick-geometries/brick-01-block.yaml")
            payload = {
                "asset_ref": _asset_ref("example", "brick-geometry", "brick-01"),
                "updated_content": content,
                "preview_width": 320,
                "preview_height": 220,
                "preview_scale": 2,
                "preview_color": "#E19F5A",
                "matching_preview_color": "#5A9CE1",
                "main_opacity": 0.3,
                "matching_opacity": 1.0,
                "enact": True,
                "matches": [
                    {
                        "target_connection_name": "top",
                        "matching_brick_geometry_id": "brick-02",
                        "matching_connection_name": "top",
                    }
                ],
                "preview_view_mode": "object",
                "preview_yaw": 15,
            }

            first = _post_json(
                router,
                "/api/previews/brick-geometry/ports/draft",
                payload,
            )
            second = _post_json(
                router,
                "/api/previews/brick-geometry/ports/draft",
                payload,
            )
            changed_color = _post_json(
                router,
                "/api/previews/brick-geometry/ports/draft",
                {**payload, "matching_preview_color": "#5AE19F"},
            )
            changed_enact = _post_json(
                router,
                "/api/previews/brick-geometry/ports/draft",
                {**payload, "enact": False},
            )

            self.assertEqual(first["status"], "ready")
            self.assertFalse(first["cache_hit"])
            self.assertTrue(second["cache_hit"])
            self.assertNotEqual(first["preview_url"], changed_color["preview_url"])
            self.assertNotEqual(first["preview_url"], changed_enact["preview_url"])
            self.assertEqual(first["main_opacity"], 0.3)
            self.assertEqual(first["matching_opacity"], 1.0)
            self.assertEqual(first["matching_preview_color"], "#5A9CE1")
            self.assertTrue(first["enact"])
            self.assertEqual(first["preview_view"]["mode"], "object")
            self.assertEqual(first["preview_view"]["yaw_degrees"], 15)
            self.assertEqual(len(app.rendered_port_previews), 3)
            spec = app.rendered_port_previews[0]
            self.assertEqual(spec.brick_geometry_id, "brick-01")
            self.assertTrue(spec.enact)
            self.assertEqual(spec.matches[0].target_connection_name.name, "top")
            self.assertEqual(spec.matches[0].matching_brick_geometry_id, "brick-02")
            self.assertIsNotNone(app.rendered_port_preview_options[0].object_transform)

    def test_brick_geometry_port_preview_rejects_incompatible_match(self) -> None:
        content = self._library_asset_source("brick-geometries/brick-01-block.yaml")

        response = _router(
            self.app,
            render_cache_dir=Path("cache/previews"),
        ).handle_post(
            "/api/previews/brick-geometry/ports/draft",
            json.dumps(
                {
                    "asset_ref": _asset_ref("example", "brick-geometry", "brick-01"),
                    "updated_content": content,
                    "matches": [
                        {
                            "target_connection_name": "top",
                            "matching_brick_geometry_id": "brick-01",
                            "matching_connection_name": "bottom",
                        }
                    ],
                }
            ).encode("utf-8"),
        )

        self.assertEqual(response.status, HTTPStatus.BAD_REQUEST)
        self.assertIn("is not compatible", response.json()["error"])

    def test_brick_geometry_port_preview_rejects_non_boolean_enact(self) -> None:
        content = self._library_asset_source("brick-geometries/brick-01-block.yaml")

        response = _router(
            self.app,
            render_cache_dir=Path("cache/previews"),
        ).handle_post(
            "/api/previews/brick-geometry/ports/draft",
            json.dumps(
                {
                    "asset_ref": _asset_ref("example", "brick-geometry", "brick-01"),
                    "updated_content": content,
                    "enact": "yes",
                }
            ).encode("utf-8"),
        )

        self.assertEqual(response.status, HTTPStatus.BAD_REQUEST)
        self.assertIn("Expected boolean field 'enact'", response.json()["error"])

    def test_default_preview_view_reuses_default_cache_key(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            render_cache_dir = Path(temporary_dir) / "render-cache"
            app = FakePreviewApplication(self.app)
            router = _router(app, render_cache_dir=render_cache_dir)

            first = router.handle_get(
                "/api/previews/asset?"
                "library_id=example&asset_type=materialized-brick&"
                "asset_id=brick-01-default&preview_width=448&preview_height=112&"
                "preview_scale=2"
            ).json()
            second = router.handle_get(
                "/api/previews/asset?"
                "library_id=example&asset_type=materialized-brick&"
                "asset_id=brick-01-default&preview_width=448&preview_height=112&"
                "preview_scale=2&preview_view_mode=object&preview_yaw=0&"
                "preview_pitch=0"
            ).json()

            self.assertEqual(first["preview_url"], second["preview_url"])
            self.assertFalse(first["cache_hit"])
            self.assertTrue(second["cache_hit"])
            self.assertEqual(app.rendered_specs, ["example.brick-01-default"])

    def test_rotated_preview_view_uses_distinct_cache_entry(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            render_cache_dir = Path(temporary_dir) / "render-cache"
            app = FakePreviewApplication(self.app)
            router = _router(app, render_cache_dir=render_cache_dir)

            default = router.handle_get(
                "/api/previews/asset?"
                "library_id=example&asset_type=materialized-brick&"
                "asset_id=brick-01-default&preview_width=448&preview_height=112&"
                "preview_scale=2"
            ).json()
            rotated = router.handle_get(
                "/api/previews/asset?"
                "library_id=example&asset_type=materialized-brick&"
                "asset_id=brick-01-default&preview_width=448&preview_height=112&"
                "preview_scale=2&preview_view_mode=object&preview_yaw=15&"
                "preview_pitch=-15"
            ).json()

            self.assertNotEqual(default["preview_url"], rotated["preview_url"])
            self.assertFalse(default["cache_hit"])
            self.assertFalse(rotated["cache_hit"])
            self.assertEqual(rotated["preview_view"]["mode"], "object")
            self.assertEqual(rotated["preview_view"]["yaw_degrees"], 15)
            self.assertEqual(rotated["preview_view"]["pitch_degrees"], -15)
            self.assertEqual(len(app.rendered_specs), 2)
            self.assertIsNone(app.rendered_brick_options[0].object_transform)
            self.assertIsNotNone(app.rendered_brick_options[1].object_transform)

    def test_preview_view_rotation_parameters_are_normalized(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            render_cache_dir = Path(temporary_dir) / "render-cache"
            app = FakePreviewApplication(self.app)
            router = _router(app, render_cache_dir=render_cache_dir)

            first = router.handle_get(
                "/api/previews/asset?"
                "library_id=example&asset_type=brick-geometry&asset_id=brick-01&"
                "preview_width=448&preview_height=112&preview_scale=2&"
                "preview_color=%23E19F5A&preview_yaw=375&preview_pitch=120"
            ).json()
            second = router.handle_get(
                "/api/previews/asset?"
                "library_id=example&asset_type=brick-geometry&asset_id=brick-01&"
                "preview_width=448&preview_height=112&preview_scale=2&"
                "preview_color=%23E19F5A&preview_yaw=15&preview_pitch=90"
            ).json()

            self.assertEqual(first["preview_url"], second["preview_url"])
            self.assertFalse(first["cache_hit"])
            self.assertTrue(second["cache_hit"])
            self.assertEqual(first["preview_view"]["mode"], "camera")
            self.assertEqual(first["preview_view"]["yaw_degrees"], 15)
            self.assertEqual(first["preview_view"]["pitch_degrees"], 90)
            self.assertEqual(len(app.rendered_geometries), 1)
            self.assertIsNotNone(app.rendered_geometry_options[0].camera_override)

    def test_brick_geometry_preview_renders_with_preview_color(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            render_cache_dir = Path(temporary_dir) / "render-cache"
            app = FakePreviewApplication(self.app)
            router = _router(app, render_cache_dir=render_cache_dir)

            first = router.handle_get(
                "/api/previews/asset?"
                "library_id=example&asset_type=brick-geometry&"
                "asset_id=brick-01&preview_width=448&preview_height=112&"
                "preview_scale=2&preview_color=%23E19F5A"
            ).json()
            second = router.handle_get(
                "/api/previews/asset?"
                "library_id=example&asset_type=brick-geometry&"
                "asset_id=brick-01&preview_width=448&preview_height=112&"
                "preview_scale=2&preview_color=%23E19F5A"
            ).json()

            self.assertEqual(first["status"], "ready")
            self.assertFalse(first["cache_hit"])
            self.assertEqual(first["preview_color"], "#E19F5A")
            self.assertEqual(second["status"], "ready")
            self.assertTrue(second["cache_hit"])
            self.assertEqual(app.rendered_geometries, ["example.brick-01:#E19F5A"])

    def test_draft_asset_preview_renders_unsaved_content_and_reuses_cache(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            render_cache_dir = Path(temporary_dir) / "render-cache"
            app = FakePreviewApplication(self.app)
            router = _router(app, render_cache_dir=render_cache_dir)
            content = router.handle_get(
                "/api/assets/content?"
                "owner_type=library&owner_id=example&kind=materialized-brick&"
                "id=brick-01-default"
            ).json()["content"]
            updated = content.replace(
                "material_id: example-material",
                "material_id: example-accent-material",
            )
            payload = {
                "asset_ref": {
                    "owner": {"type": "library", "id": "example"},
                    "kind": "materialized-brick",
                    "id": "brick-01-default",
                },
                "updated_content": updated,
                "preview_width": 448,
                "preview_height": 112,
                "preview_scale": 2,
            }

            first = _post_json(router, "/api/previews/asset/draft", payload)
            second = _post_json(router, "/api/previews/asset/draft", payload)

            self.assertEqual(first["status"], "ready")
            self.assertFalse(first["cache_hit"])
            self.assertEqual(second["status"], "ready")
            self.assertTrue(second["cache_hit"])
            self.assertEqual(app.rendered_specs, ["example.brick-01-default"])
            self.assertEqual(first["render_width"], 896)
            self.assertEqual(first["render_height"], 224)

            path = "/api/previews/asset/draft"
            from bricklib_assets.serialization.schemas.rendering import (
                RendererPresetSchema,
            )
            from bricklib_rendering.engines import configure

            library = app.registry.asset_library
            self.addCleanup(
                setattr, library, "renderer_presets", library.renderer_presets
            )
            library.renderer_presets = tuple(
                RendererPresetSchema().load(
                    dict(
                        id=f"quality-{n}", engine="cycles", settings={"max_samples": n}
                    )
                )
                for n in (32, 128, 512)
            )
            expected = [configure("pyrender")]
            self.assertEqual(first["renderer"], expected[0].payload())
            for n in (32, 128, 512):
                request = {**payload, "renderer_preset_id": f"quality-{n}"}
                result = _post_json(router, path, request)
                expected.append(configure("cycles", {"max_samples": n}))
                self.assertEqual(result["renderer"], expected[-1].payload())
                self.assertFalse(result["cache_hit"])
                self.assertTrue(_post_json(router, path, request)["cache_hit"])
            invalid = json.dumps({**payload, "render_profile": "realistic"}).encode()
            self.assertEqual(router.handle_post(path, invalid).status, 400)
            self.assertEqual(app.rendered_configs, expected)

    def test_generated_object_draft_preview_renders_unsaved_content(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            render_cache_dir = Path(temporary_dir) / "render-cache"
            app = FakePreviewApplication(self.app)
            router = _router(app, render_cache_dir=render_cache_dir)
            content = router.handle_get(
                "/api/assets/content?"
                "owner_type=library&owner_id=example&kind=material&"
                "id=example-material"
            ).json()["content"]
            updated = content.replace("#3094ff", "#ff6633")
            payload = {
                "asset_ref": {
                    "owner": {"type": "library", "id": "example"},
                    "kind": "material",
                    "id": "example-material",
                },
                "updated_content": updated,
                "preview_width": 320,
                "preview_height": 180,
                "preview_scale": 2,
                "preview_color": "#E19F5A",
                "generated_object_shape": "sphere",
                "generated_object_size": 42,
            }

            first = _post_json(router, "/api/previews/asset/draft", payload)
            second = _post_json(router, "/api/previews/asset/draft", payload)

            self.assertEqual(first["status"], "ready")
            self.assertFalse(first["cache_hit"])
            self.assertEqual(first["generated_object_shape"], "sphere")
            self.assertEqual(first["generated_object_size"], 42.0)
            self.assertEqual(first["preview_color"], "#E19F5A")
            self.assertEqual(first["render_width"], 640)
            self.assertEqual(first["render_height"], 360)
            self.assertEqual(second["status"], "ready")
            self.assertTrue(second["cache_hit"])
            self.assertEqual(
                app.rendered_generated_previews,
                [("material", "example-material", "sphere", 42.0)],
            )

    def test_scene_preset_draft_preview_rejects_camera_rotation(self) -> None:
        router = _router(self.app, render_cache_dir=Path("cache/previews"))
        content = router.handle_get(
            "/api/assets/content?"
            "owner_type=library&owner_id=example&kind=scene-preset&"
            "id=default-trimetric-flat"
        ).json()["content"]

        response = router.handle_post(
            "/api/previews/asset/draft",
            json.dumps(
                {
                    "asset_ref": {
                        "owner": {"type": "library", "id": "example"},
                        "kind": "scene-preset",
                        "id": "default-trimetric-flat",
                    },
                    "updated_content": content,
                    "preview_width": 320,
                    "preview_height": 180,
                    "preview_scale": 2,
                    "preview_view_mode": "camera",
                    "preview_yaw": 15,
                }
            ).encode("utf-8"),
        )

        self.assertEqual(response.status, HTTPStatus.BAD_REQUEST)
        self.assertIn(
            "Expected preview_view_mode for scene-preset to be 'object'",
            response.json()["error"],
        )

    def test_preview_endpoint_reports_unavailable_for_unimplemented_asset_types(
        self,
    ) -> None:
        payload = (
            _router(self.app, render_cache_dir=Path("cache/previews"))
            .handle_get(
                "/api/previews/asset?"
                "library_id=example&asset_type=connection-port&asset_id=example-port&"
                "preview_view_mode=object&preview_yaw=15"
            )
            .json()
        )

        self.assertEqual(payload["status"], "unavailable")
        self.assertIsNone(payload["preview_url"])

    def test_clear_preview_cache_deletes_only_ui_previews(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            preview_dir = (
                Path(temporary_dir)
                / "cache"
                / "projects"
                / "example-project"
                / "previews"
                / "ui"
            )
            preview_dir.mkdir(parents=True)
            (preview_dir / "one.png").write_bytes(b"1")
            (preview_dir / "two.png").write_bytes(b"2")
            sibling = preview_dir.parent / "other-cache.txt"
            sibling.write_text("keep", encoding="utf-8")

            payload = _post_json(
                _router(self.app, render_cache_dir=preview_dir),
                "/api/cache/previews/clear",
                {},
            )

            self.assertTrue(payload["cleared"])
            self.assertEqual(payload["deleted_files"], 2)
            self.assertTrue(preview_dir.exists())
            self.assertEqual(list(preview_dir.iterdir()), [])
            self.assertEqual(sibling.read_text(encoding="utf-8"), "keep")

    def test_clear_all_cache_deletes_project_cache_only(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            cache_root_dir = Path(temporary_dir) / "cache"
            project_cache = cache_root_dir / "projects" / "example-project"
            preview_dir = project_cache / "previews" / "ui"
            manual_dir = project_cache / "manuals" / "manual"
            other_project = cache_root_dir / "projects" / "other-project"
            preview_dir.mkdir(parents=True)
            manual_dir.mkdir(parents=True)
            other_project.mkdir(parents=True)
            (preview_dir / "preview.png").write_bytes(b"p")
            (manual_dir / "manual-manifest.yaml").write_text("m", encoding="utf-8")
            (other_project / "keep.txt").write_text("keep", encoding="utf-8")

            payload = _post_json(
                _router(
                    self.app,
                    render_cache_dir=preview_dir,
                    cache_root_dir=cache_root_dir,
                ),
                "/api/cache/all/clear",
                {},
            )

            self.assertTrue(payload["cleared"])
            self.assertEqual(payload["deleted_files"], 2)
            self.assertTrue(preview_dir.exists())
            self.assertFalse(manual_dir.exists())
            self.assertEqual(
                (other_project / "keep.txt").read_text(encoding="utf-8"),
                "keep",
            )

    def test_clear_all_cache_deletes_explicit_preview_cache(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            root = Path(temporary_dir)
            cache_root_dir = root / "cache"
            project_cache = cache_root_dir / "projects" / "example-project"
            preview_dir = root / "explicit-preview-cache"
            manual_dir = project_cache / "manuals" / "manual"
            preview_dir.mkdir(parents=True)
            manual_dir.mkdir(parents=True)
            (preview_dir / "preview.png").write_bytes(b"p")
            (manual_dir / "manual-manifest.yaml").write_text("m", encoding="utf-8")

            payload = _post_json(
                _router(
                    self.app,
                    render_cache_dir=preview_dir,
                    cache_root_dir=cache_root_dir,
                ),
                "/api/cache/all/clear",
                {},
            )

            self.assertTrue(payload["cleared"])
            self.assertEqual(payload["deleted_files"], 2)
            self.assertTrue(preview_dir.exists())
            self.assertEqual(list(preview_dir.iterdir()), [])
            self.assertFalse(manual_dir.exists())

    def test_project_tree_endpoint_returns_library_assets(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            root = Path(temporary_dir)
            shutil.copytree(self.project_path, root / "project")
            shutil.copytree(
                self.project_path.parent / "asset-library",
                root / "asset-library",
            )
            project_path = root / "project"
            set_videos = project_path / "sets" / "set-001-basic-bricks" / "videos"
            set_videos.mkdir()
            (set_videos / "set-guide.yaml").write_text(
                textwrap.dedent(
                    """
                id: set-guide
                clips:
                  - type: manual
                    manual: set-001-three-block-line
                    manual_style: default-manual
                    animation_style: default-motion
                """
                ).strip()
                + "\n",
                encoding="utf-8",
            )
            app = BricklibApplication(
                project_path,
                ProjectLoader().load_project(project_path),
            )

            payload = _router(app).handle_get("/api/project/tree").json()

        libraries = payload["children"][0]
        self.assertEqual(libraries["kind"], "group")
        materialized_bricks = libraries["children"][0]["children"][4]
        self.assertEqual(materialized_bricks["kind"], "asset-type")
        self.assertEqual(
            [item["id"] for item in materialized_bricks["children"]],
            ["brick-01-default", "brick-02-default", "brick-03-two-color"],
        )
        project_config = payload["children"][1]["children"][0]
        self.assertEqual(
            ["studio.yaml", "cli.yaml"],
            [item["path"] for item in project_config["children"]],
        )
        manual_styles = payload["children"][1]["children"][1]
        self.assertEqual(manual_styles["kind"], "asset-type")
        library_asset_types = [
            item["title"] for item in libraries["children"][0]["children"]
        ]
        self.assertIn("transform-template", library_asset_types)
        sets = next(
            item for item in payload["children"][1]["children"] if item["id"] == "set"
        )
        set_001 = next(item for item in sets["children"] if item["id"] == "set-001")
        nested_manuals = next(
            item for item in set_001["children"] if item["id"] == "manual"
        )
        nested_documents = next(
            item for item in set_001["children"] if item["id"] == "document"
        )
        nested_videos = next(
            item for item in set_001["children"] if item["id"] == "video"
        )
        self.assertEqual(
            [item["id"] for item in nested_manuals["children"]],
            ["set-001-three-block-line"],
        )
        self.assertEqual(
            [item["id"] for item in nested_documents["children"]],
            ["instruction-book"],
        )
        self.assertEqual(
            [item["id"] for item in nested_videos["children"]],
            ["set-guide"],
        )

    def test_library_assets_endpoint_filters_by_tag(self) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/libraries/assets?"
                "asset_type=materialized-brick&library_id=example&tag=starter"
            )
            .json()
        )

        self.assertEqual(
            payload["items"],
            [
                {
                    "asset_id": "brick-01-default",
                    "asset_ref": {
                        "owner": {"type": "library", "id": "example"},
                        "kind": "materialized-brick",
                        "id": "brick-01-default",
                    },
                    "asset_type": "materialized-brick",
                    "capabilities": {
                        "asset_id_rename": True,
                        "source_path_rename": True,
                        "tags": True,
                    },
                    "library_id": "example",
                    "source_filename": "brick-01-block.yaml",
                    "preview": {
                        "brick_geometry_id": "brick-01",
                        "connections": [
                            {"name": "top", "connection_port_id": "block-socket"},
                            {"name": "bottom", "connection_port_id": "block-socket"},
                            {"name": "right", "connection_port_id": "block-socket"},
                            {"name": "left", "connection_port_id": "block-socket"},
                            {"name": "back", "connection_port_id": "block-socket"},
                            {"name": "front", "connection_port_id": "block-socket"},
                        ],
                    },
                    "tags": ["block", "starter"],
                }
            ],
        )

    def test_browser_items_endpoint_includes_library_project_assets_and_config_files(
        self,
    ) -> None:
        payload = _router(self.app).handle_get("/api/browser/items").json()

        library_assets = {
            (item["owner_type"], item["asset_type"], item["asset_id"])
            for item in payload["items"]
            if item["item_type"] == "asset"
        }
        config_files = {
            (item["kind"], item["id"])
            for item in payload["items"]
            if item["item_type"] == "config-file"
        }

        self.assertIn(
            ("library", "materialized-brick", "brick-01-default"),
            library_assets,
        )
        self.assertIn(("project", "manual-style", "default-manual"), library_assets)
        self.assertIn(
            ("project", "page-format", "a5-landscape-booklet"),
            library_assets,
        )
        self.assertIn(("project", "manual", "three-block-line"), library_assets)
        self.assertIn(("project", "set", "set-001"), library_assets)
        self.assertEqual(
            config_files, {("studio-config", "studio"), ("cli-config", "cli")}
        )

    def test_browser_filters_use_resolved_inventory_and_distinct_ports(self) -> None:
        items = _router(self.app).handle_get("/api/browser/items").json()["items"]
        assets = {
            item["asset_id"]: item for item in items if item["item_type"] == "asset"
        }
        self.assertCountEqual(
            assets["set-001"]["preview"]["brick_refs"],
            [
                assets[identifier]["asset_ref"]
                for identifier in (
                    "brick-01-default",
                    "brick-02-default",
                    "brick-03-two-color",
                )
            ],
        )
        self.assertEqual(
            assets["brick-01"]["preview"]["port_refs"],
            [assets["block-socket"]["asset_ref"]],
        )

    def test_browser_items_endpoint_filters_project_assets(self) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/browser/items?"
                "owner_type=project&owner_id=example-project&asset_type=manual"
            )
            .json()
        )

        self.assertEqual(
            {
                (
                    item["item_type"],
                    item["owner_type"],
                    item["asset_type"],
                    item["asset_id"],
                )
                for item in payload["items"]
            },
            {
                ("asset", "project", "manual", "set-001-three-block-line"),
                ("asset", "project", "manual", "three-block-line"),
            },
        )

    def test_browser_items_endpoint_filters_config_files_as_project_items(self) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/browser/items?"
                "owner_type=project&owner_id=example-project&asset_type=cli-config"
            )
            .json()
        )

        self.assertEqual(
            [
                (item["item_type"], item["kind"], item["id"], item["source_filename"])
                for item in payload["items"]
            ],
            [("config-file", "cli-config", "cli", "cli.yaml")],
        )

    def test_geometry_materialization_creation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            root = Path(temporary_dir)
            project = root / "project"
            library = root / "asset-library"
            shutil.copytree(self.project_path, project)
            shutil.copytree(self.project_path.parent / "asset-library", library)
            config = project / "project.yaml"
            config.write_text(
                config.read_text()
                + r"""
    materialized_brick_id:
      template: '{geometry_id}-{material_code}'
      material_pattern: '^example-(.*)-material$'
      material_replacement: 'm-\1'
"""
            )
            app = BricklibApplication(
                project, ProjectLoader().load_project(str(project))
            )
            router = _router(app)

            def ref(kind, name):
                return _asset_ref("example", kind, name)

            inputs = {
                "geometry": ref("brick-geometry", "brick-02"),
                "material": ref("material", "example-accent-material"),
            }
            request = {"materialization": inputs}
            check = "/api/assets/check-create"
            create = "/api/assets/create"
            name = "brick-02-m-accent"
            self.assertEqual(_post_json(router, check, request)["suggestion"], name)
            payload = dict(request, asset_ref=ref("materialized-brick", name))
            destination = library / "materialized-bricks" / (name + ".yaml")
            geometry = library / "brick-geometries" / "brick-02-connector.yaml"
            original = geometry.read_bytes()
            self.assertTrue(_post_json(router, check, payload)["can_save"])
            self.assertFalse(destination.exists())
            for invalid in [
                dict(payload, asset_ref=ref("materialized-brick", "../oops")),
                dict(payload, asset_ref=ref("material", "wrong-kind")),
                dict(
                    payload,
                    materialization=dict(inputs, material=ref("material", "absent")),
                ),
                dict(
                    payload,
                    materialization=dict(
                        inputs, geometry=ref("brick-geometry", "unsaved")
                    ),
                ),
                dict(
                    payload, asset_ref=_asset_ref("other", "materialized-brick", name)
                ),
            ]:
                self.assertIn("error", _post_json(router, create, invalid))
            self.assertFalse(destination.exists())
            self.assertTrue(_post_json(router, create, payload)["can_save"])
            self.assertEqual(geometry.read_bytes(), original)
            saved = destination.read_bytes()
            self.assertIn("error", _post_json(router, create, payload))
            self.assertEqual(destination.read_bytes(), saved)
            self.assertEqual(
                _post_json(router, check, request)["suggestion"], name + "-2"
            )
            custom = dict(payload, asset_ref=ref("materialized-brick", "custom"))
            self.assertTrue(_post_json(router, create, custom)["can_save"])
            items = router.handle_get(
                "/api/browser/items?asset_type=materialized-brick"
            ).json()["items"]
            previews = {item["asset_id"]: item["preview"] for item in items}
            self.assertEqual(previews[name], previews["custom"])
            self.assertEqual(previews[name]["brick_geometry_id"], "brick-02")
            self.assertEqual(previews[name]["geometry_library_id"], "example")
            self.assertEqual(
                previews[name]["assignments"],
                [{"part_id": None, "material_ref": inputs["material"]}],
            )
            multi = previews["brick-03-two-color"]
            self.assertEqual(multi["materialization_type"], "multi")
            self.assertEqual([a["part_id"] for a in multi["assignments"]], ["2", "3"])

    def test_model_inventory_and_geometry_creation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            root = Path(temporary_dir)
            library = root / "asset-library"
            shutil.copytree(self.project_path, root / "project")
            shutil.copytree(self.project_path.parent / "asset-library", library)
            model = library / "bricks" / "brick-01.3MF"
            shutil.copyfile(library / "bricks" / "block.3mf", model)
            app = BricklibApplication(
                root / "project", ProjectLoader().load_project(str(root / "project"))
            )
            router = _router(app)
            inventory = router.handle_get("/api/libraries/models").json()["libraries"][
                0
            ]
            files = {item["filename"]: item for item in inventory["models"]}
            self.assertEqual(
                files["bricks/block.3mf"]["geometries"][0]["id"], "brick-01"
            )
            item = files["bricks/brick-01.3MF"]
            self.assertEqual(item["suggestion"], "brick-01-2")
            self.assertEqual(item["geometries"], [])
            parsed = _post_json(
                router,
                "/api/assets/geometry-draft",
                {
                    "library_id": "example",
                    "content": item["content"],
                    "new_id": "extra",
                    "tags": ["sample"],
                },
            )
            content = parsed["content"]
            self.assertIn("sample", content)
            payload = {
                "asset_ref": _asset_ref("example", "brick-geometry", "extra"),
                "initial_content": content,
            }
            destination = library / "brick-geometries" / "extra.yaml"
            check = "/api/assets/check-create"
            self.assertTrue(_post_json(router, check, payload)["can_save"])
            shutil.copyfile(model, library / "outside.3mf")
            for bad in [
                "bricks/missing.3mf",
                "bricks/../outside.3mf",
                "bricks/not-a-model.txt",
            ]:
                invalid = dict(
                    payload, initial_content=content.replace(item["filename"], bad)
                )
                self.assertFalse(_post_json(router, check, invalid)["can_save"])
            self.assertFalse(destination.exists())
            self.assertTrue(
                _post_json(router, "/api/assets/create", payload)["can_save"]
            )
            self.assertFalse(_post_json(router, check, payload)["can_save"])
            self.assertEqual(destination.read_text(), content)
            refreshed = router.handle_get("/api/libraries/models").json()["libraries"][
                0
            ]
            saved = next(
                m for m in refreshed["models"] if m["filename"] == item["filename"]
            )
            self.assertEqual(saved["geometries"], [{"id": "extra", "tags": ["sample"]}])
            model.unlink()
            with self.assertRaisesRegex(ValueError, "extra.*missing"):
                app.validate_project()

    def test_create_and_copy_check_locally_then_validate_and_reload_once(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            project = root / "project"
            library = root / "asset-library"
            shutil.copytree(self.project_path, project)
            shutil.copytree(self.project_path.parent / "asset-library", library)
            app = BricklibApplication(project, ProjectLoader().load_project(project))
            router = _router(app)
            owner = app.registry.asset_libraries[0].reference.id.value
            source = _asset_ref(owner, "scene-preset", "new-scene")
            target = _asset_ref(owner, "scene-preset", "another-scene")
            for action, refs in (
                ("create", {"asset_ref": source}),
                ("copy", {"source_asset_ref": source, "target_asset_ref": target}),
            ):
                with self.subTest(action=action):
                    filename = f"{action}-destination.yaml"
                    path = library / "scene-presets" / filename
                    payload = dict(refs, source_path_name=filename)
                    check = f"/api/assets/check-{action}"
                    save = f"/api/assets/{action}"
                    with patch.object(
                        ProjectLoader,
                        "load_project",
                        wraps=ProjectLoader().load_project,
                    ) as load:
                        result = _post_json(router, check, payload)
                        self.assertTrue(result["can_save"], result)
                        load.assert_not_called()
                        self.assertFalse(path.exists())
                        load.side_effect = ValueError("Invalid staged project")
                        rejected = _post_json(router, save, payload)
                        self.assertFalse(rejected["can_save"])
                        self.assertFalse(path.exists())
                        load.reset_mock(side_effect=True)
                        saved = _post_json(router, save, payload)
                        self.assertTrue(saved["can_save"], saved)
                        self.assertTrue(path.exists())
                        self.assertEqual(load.call_count, 2)
                        staged, live = load.call_args_list
                        self.assertNotEqual(Path(staged.args[0]), project)
                        self.assertEqual(Path(live.args[0]), project)
                        payload["source_path_name"] = "unused.yaml"
                        duplicate = _post_json(router, check, payload)
                        self.assertFalse(duplicate["can_save"])
                        self.assertIn(
                            "Duplicate", duplicate["diagnostics"][0]["message"]
                        )
                        self.assertEqual(load.call_count, 2)

    def test_asset_create_endpoint_writes_new_library_asset(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            root = Path(temporary_dir)
            shutil.copytree(self.project_path, root / "project")
            shutil.copytree(
                self.project_path.parent / "asset-library",
                root / "asset-library",
            )
            app = BricklibApplication(
                root / "project",
                ProjectLoader().load_project(str(root / "project")),
            )

            payload = _post_json(
                _router(app),
                "/api/assets/create",
                {
                    "asset_ref": {
                        "owner": {"type": "library", "id": "example"},
                        "kind": "material",
                        "id": "context-menu-material",
                    },
                    "source_path_name": "context-menu-material.yaml",
                    "structural_parent": {"type": "library", "id": "example"},
                },
            )

            self.assertTrue(payload["can_save"])
            created = (
                root / "asset-library" / "materials" / "context-menu-material.yaml"
            )
            self.assertTrue(created.exists())
            self.assertIn(
                "id: context-menu-material",
                created.read_text(encoding="utf-8"),
            )

    def test_asset_copy_endpoint_rejects_set_contents_for_now(self) -> None:
        payload = _post_json(
            _router(self.app),
            "/api/assets/check-copy",
            {
                "source_asset_ref": {
                    "owner": {"type": "project", "id": "example-project"},
                    "kind": "set",
                    "id": "set-001",
                },
                "target_asset_ref": {
                    "owner": {"type": "project", "id": "example-project"},
                    "kind": "set",
                    "id": "set-001-copy",
                },
                "source_path_name": "set-001-copy",
                "structural_parent": {"type": "project", "id": "example-project"},
                "copy_contents": True,
            },
        )

        self.assertFalse(payload["can_save"])
        self.assertEqual(
            payload["diagnostics"][0]["message"],
            "Copying set contents is not implemented yet.",
        )

    def test_asset_create_endpoint_validates_source_path_extension(self) -> None:
        payload = _post_json(
            _router(self.app),
            "/api/assets/check-create",
            {
                "asset_ref": {
                    "owner": {"type": "project", "id": "example-project"},
                    "kind": "manual",
                    "id": "new-manual",
                },
                "source_path_name": "new-manual.yaml",
                "structural_parent": {"type": "project", "id": "example-project"},
            },
        )

        self.assertFalse(payload["can_save"])
        self.assertIn(".bams", payload["diagnostics"][0]["message"])

    def test_library_assets_endpoint_includes_variable_preview(self) -> None:
        payload = (
            _router(self.app)
            .handle_get("/api/libraries/assets?asset_type=variable&library_id=example")
            .json()
        )

        self.assertEqual(len(payload["items"]), 1)
        preview = payload["items"][0]["preview"]
        self.assertEqual(preview["formula"], "20 mm")
        self.assertEqual(preview["formatted_value"], "20 mm")
        self.assertIsNone(preview["error"])

    def test_library_assets_endpoint_includes_transform_template_preview(
        self,
    ) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/libraries/assets?asset_type=transform-template&library_id=example"
            )
            .json()
        )

        previews = {item["asset_id"]: item["preview"] for item in payload["items"]}
        self.assertEqual(previews["identity"]["steps"][0]["type"], "identity")
        self.assertEqual(
            previews["block-half-up"]["steps"],
            [
                {
                    "type": "translation",
                    "label": "Translation",
                    "parameters": [
                        "dx: 0 mm",
                        "dy: 0 mm",
                        "dz: [block_size] / 2",
                    ],
                }
            ],
        )
        self.assertEqual(previews["rotate-quarter-z"]["steps"][0]["type"], "rotation")

    def test_library_assets_endpoint_includes_material_preview(self) -> None:
        payload = (
            _router(self.app)
            .handle_get("/api/libraries/assets?asset_type=material&library_id=example")
            .json()
        )

        previews = {item["asset_id"]: item["preview"] for item in payload["items"]}
        self.assertEqual(
            previews["example-material"],
            {
                "color": "#3094FF",
                "hex": "#3094FF",
                "opacity": 1.0,
                "metallic": 0.0,
                "roughness": 0.65,
                "specular_strength": 0.5,
                "type": "generic",
                "vendor_name": None,
                "vendor_material_id": None,
                "vendor_material_name": None,
            },
        )

    def test_library_assets_endpoint_includes_materialized_brick_preview(self) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/libraries/assets?asset_type=materialized-brick&library_id=example"
            )
            .json()
        )

        previews = {item["asset_id"]: item["preview"] for item in payload["items"]}
        self.assertEqual(
            previews["brick-02-default"],
            {
                "brick_geometry_id": "brick-02",
                "connections": [
                    {"name": "top", "connection_port_id": "connector-half"},
                    {"name": "bottom", "connection_port_id": "connector-half"},
                ],
            },
        )

    def test_library_assets_endpoint_includes_brick_geometry_preview(self) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/libraries/assets?asset_type=brick-geometry&library_id=example"
            )
            .json()
        )

        previews = {item["asset_id"]: item["preview"] for item in payload["items"]}
        self.assertEqual(
            previews["brick-02"],
            {
                "connections": [
                    {"name": "top", "connection_port_id": "connector-half"},
                    {"name": "bottom", "connection_port_id": "connector-half"},
                ],
            },
        )

    def test_asset_content_endpoint_returns_source(self) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/assets/content?"
                "owner_type=library&owner_id=example&kind=materialized-brick&"
                "id=brick-01-default"
            )
            .json()
        )

        self.assertEqual(payload["source_filename"], "brick-01-block.yaml")
        self.assertIn("id: brick-01-default", payload["content"])

    def test_transform_template_content_endpoint_returns_source(self) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/assets/content?"
                "owner_type=library&owner_id=example&kind=transform-template&"
                "id=block-half-up"
            )
            .json()
        )

        self.assertEqual(payload["source_filename"], "block-half-up.yaml")
        self.assertIn("id: block-half-up", payload["content"])

    def test_asset_metadata_endpoint_returns_precomputed_references(self) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/assets/metadata?"
                "owner_type=library&owner_id=example&kind=materialized-brick&"
                "id=brick-01-default"
            )
            .json()
        )

        direct_dependencies = {
            (item["scope"], item.get("asset_type"), item.get("asset_id"))
            for item in payload["dependencies"]["direct"]
        }
        direct_used_by = {
            (item["scope"], item.get("kind"), item.get("id"))
            for item in payload["used_by"]["direct"]
        }

        self.assertIn(
            ("library-asset", "brick-geometry", "brick-01"),
            direct_dependencies,
        )
        self.assertIn(("project-asset", "set", "set-001"), direct_used_by)

    def test_asset_details_endpoint_returns_materialized_brick_companion_data(
        self,
    ) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/assets/details?"
                "owner_type=library&owner_id=example&kind=materialized-brick&"
                "id=brick-03-two-color"
            )
            .json()
        )

        self.assertEqual(payload["asset_type"], "materialized-brick")
        self.assertEqual(payload["data"]["geometry"]["asset_id"], "brick-03")
        self.assertEqual(payload["data"]["materialization_type"], "multi")
        materials = payload["data"]["materials"]
        self.assertEqual([item["part_id"] for item in materials], ["2", "3"])
        self.assertEqual(materials[0]["material"]["asset_id"], "example-material")
        self.assertEqual(materials[0]["color"], "#3094FF")

    def test_asset_details_endpoint_returns_material_editor_data(self) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/assets/details?"
                "owner_type=library&owner_id=example&kind=material&"
                "id=example-material"
            )
            .json()
        )

        self.assertEqual(payload["asset_type"], "material")
        self.assertEqual(payload["data"]["type"], "generic")
        self.assertEqual(payload["data"]["color"], "#3094FF")
        self.assertEqual(payload["data"]["opacity"], 1.0)
        self.assertEqual(payload["data"]["vendor_info"]["vendor_name"], None)
        self.assertEqual(payload["data"]["vendor_info"]["vendor_material_id"], None)
        self.assertEqual(payload["data"]["vendor_info"]["vendor_material_name"], None)

    def test_material_specks_structured_and_raw_source(self):
        router = _router(self.app)
        ref = {
            "owner": {"type": "library", "id": "example"},
            "kind": "material",
            "id": "example-material",
        }
        specks = [
            {"color": "#223344", "size": 0.4, "coverage": 0.05},
            {"color": "#FFFFFF", "size": 0.2, "coverage": 0.08},
        ]
        detail = {
            "type": "generic",
            "vendor_info": dict.fromkeys(
                ["vendor_name", "vendor_material_id", "vendor_material_name"]
            ),
            "representation": {
                "color": "#3094FF",
                "specks": specks,
                "specular_strength": 0.66,
                "bevel_radius_mm": 0.23,
                "transmission": {
                    "haze": 0.25,
                    "weight": 0.87,
                    "ior": 1.49,
                    "layer_height_mm": 0.2,
                },
                "print_layers": {
                    "enabled": False,
                    "direction": "x",
                    "layer_height_mm": 0.18,
                    "strength": 3.25,
                },
                "surface_texture": {"scale_mm": 0.32, "normal_strength": 0},
            },
        }
        result = _post_json(
            router,
            "/api/assets/render-structured-source",
            {"asset_ref": ref, "detail_data": detail},
        )
        self.assertEqual(
            result["data"]["transmission"], detail["representation"]["transmission"]
        )
        self.assertEqual(result["data"]["specular_strength"], 0.66)
        self.assertEqual(result["data"]["bevel_radius_mm"], 0.23)
        self.assertIn("specular_strength: 0.66", result["content"])
        self.assertIn("haze: 0.25", result["content"])
        self.assertIn("layer_height_mm: 0.2", result["content"])
        self.assertEqual(
            result["data"]["print_layers"], detail["representation"]["print_layers"]
        )
        self.assertEqual(result["data"]["specks"], specks)
        self.assertEqual(result["data"]["surface_texture"]["scale_mm"], 0.32)
        self.assertEqual(result["data"]["surface_texture"]["normal_strength"], 0)
        content = result["content"]
        for source, diagnostic in [
            (content, None),
            (content.replace("coverage: 0.08", "coverage: 1.0"), "coverage"),
            (content.replace("strength: 3.25", "strength: 5.01"), "strength"),
            (content.replace("direction: x", "direction: w"), "direction"),
            (
                content.replace("bevel_radius_mm: 0.23", "bevel_radius_mm: -0.5"),
                "bevel_radius_mm",
            ),
        ]:
            check = _post_json(
                router,
                "/api/assets/check-updates",
                {
                    "asset_ref": ref,
                    "updates": {"source": {"content": source}},
                },
            )
            self.assertEqual(check["can_save"], diagnostic is None)
            if diagnostic:
                self.assertIn(diagnostic, str(check["diagnostics"]))

    def test_asset_details_endpoint_returns_variable_editor_data(self) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/assets/details?"
                "owner_type=library&owner_id=example&kind=variable&"
                "id=block_size"
            )
            .json()
        )

        self.assertEqual(payload["asset_type"], "variable")
        self.assertEqual(payload["data"]["formula"], "20 mm")
        self.assertEqual(payload["data"]["preview"]["formula"], "20 mm")
        self.assertEqual(payload["data"]["preview"]["formatted_value"], "20 mm")

    def test_asset_details_endpoint_returns_connection_port_data(self) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/assets/details?"
                "owner_type=library&owner_id=example&kind=connection-port&"
                "id=connector-half"
            )
            .json()
        )

        self.assertEqual(payload["asset_type"], "connection-port")
        self.assertEqual(payload["data"]["accepted_primitives"], [])
        provided = payload["data"]["provided_primitives"]
        self.assertEqual(len(provided), 1)
        self.assertEqual(provided[0]["primitive_id"], "keyed-star-8")
        self.assertEqual(provided[0]["primitive"]["asset_id"], "keyed-star-8")
        self.assertTrue(provided[0]["primitive"]["resolved"])
        self.assertEqual(provided[0]["frame"]["origin"]["x"], "0")
        self.assertEqual(provided[0]["frame"]["direction"]["dz"], "1")
        self.assertEqual(provided[0]["frame"]["reference_direction"]["dx"], "1")
        self.assertEqual(provided[0]["rotation_offset"], "0 deg")
        enactment = payload["data"]["enactments"][0]
        self.assertEqual(enactment["name"], "")
        self.assertNotIn("counterpart_port_id", enactment)
        self.assertNotIn("counterpart_port", enactment)
        self.assertEqual(enactment["subject_role"], "provider")
        self.assertEqual(enactment["steps"][0]["type"], "translation")

    def test_set_usage_resolves_drafts_and_limits_manuals(self) -> None:
        router = _router(self.app)
        ref = _project_asset_ref("example-project", "set", "set-001")
        brick = dict(
            alias="base",
            materialized_brick_id="brick-01-default",
            count=0,
            extra_count=8,
        )
        endpoint = "/api/sets/usage"
        data = {"asset_ref": ref, "bricks": [brick]}
        manual = "set-001-three-block-line"
        result = _post_json(router, endpoint, data)
        self.assertEqual(result["manual_ids"], [manual])
        self.assertEqual(result["keys"], ["example.brick-01-default"])
        source = f"id = $${manual}\nstep {{ piece = allocate($base) }}\n"
        data["manuals"] = {manual: source}
        result = _post_json(router, endpoint, data)
        self.assertEqual(result["usage"], {manual: {result["keys"][0]: 1}})
        data["manuals"] = {manual: None}
        self.assertIn(manual, _post_json(router, endpoint, data)["errors"])
        data["manuals"] = {"three-block-line": None}
        response = router.handle_post(endpoint, json.dumps(data).encode())
        self.assertEqual(response.status, HTTPStatus.BAD_REQUEST)

    def test_set_draft_details_follow_addition_and_raw_edits(self) -> None:
        router = _router(self.app)
        endpoint = "/api/assets/render-structured-source"
        ref = _project_asset_ref("example-project", "set", "set-001")
        brick = {
            "alias": "block",
            "materialized_brick_id": "brick-01-default",
            "count": 1,
        }
        draft = _post_json(
            router, endpoint, {"asset_ref": ref, "detail_data": {"bricks": [brick]}}
        )
        self.assertEqual(draft["data"]["bricks"], [{**brick, "extra_count": 0}])
        self.assertEqual(yaml.safe_load(draft["content"])["bricks"], [brick])
        content = "# keep this comment\n" + draft["content"].replace(
            "count: 1", "count: 2"
        )
        parsed = _post_json(router, endpoint, {"asset_ref": ref, "content": content})
        self.assertEqual(parsed["content"], content)
        self.assertEqual(
            parsed["data"]["bricks"], [{**brick, "count": 2, "extra_count": 0}]
        )
        for invalid in ("id: other\nbricks: []", "id: set-001\nbricks: ["):
            response = router.handle_post(
                endpoint, json.dumps({"asset_ref": ref, "content": invalid}).encode()
            )
            self.assertEqual(response.status, HTTPStatus.BAD_REQUEST)

    def test_page_margins_round_trip_in_formats_and_inline_documents(self) -> None:
        router = _router(self.app)
        endpoint = "/api/assets/render-structured-source"
        page = yaml.safe_load(
            (self.project_path / "page-formats/a5-landscape-booklet.yaml").read_text()
        )
        page["margins"]["odd"] = page["bleed"]
        document = yaml.safe_load(
            (
                self.project_path
                / "sets/set-001-basic-bricks/documents/instruction-book.yaml"
            ).read_text()
        )
        del document["spec"]["page_format"]
        document["spec"]["page_setup"] = {
            "trim_size": page["page_size"],
            "resolution": page["resolution"],
            "margins": page["margins"],
        }
        for kind, data in (("page-format", page), ("document", document)):
            with self.subTest(kind=kind):
                ref = _project_asset_ref("example-project", kind, data["id"])
                result = _post_json(
                    router, endpoint, {"asset_ref": ref, "detail_data": data}
                )
                for value in (result["data"], yaml.safe_load(result["content"])):
                    setup = (
                        value if kind == "page-format" else value["spec"]["page_setup"]
                    )
                    self.assertEqual(
                        setup["margins"]["default"], page["margins"]["default"]
                    )
                    self.assertEqual(setup["margins"]["odd"], page["bleed"])

    def test_asset_structured_source_endpoint_renders_schema_valid_yaml(self) -> None:
        payload = _post_json(
            _router(self.app),
            "/api/assets/render-structured-source",
            {
                "asset_ref": _asset_ref(
                    "example",
                    "connection-port",
                    "connector-half",
                ),
                "detail_data": {
                    "provided_primitives": [],
                    "accepted_primitives": [],
                    "enactments": [
                        {
                            "name": "slide-in",
                            "subject_role": "provider",
                            "steps": [
                                {
                                    "type": "translation",
                                    "vector": {
                                        "dx": "0 mm",
                                        "dy": "0 mm",
                                        "dz": "[block_size]",
                                    },
                                },
                            ],
                        }
                    ],
                },
            },
        )

        self.assertIn("id: connector-half", payload["content"])
        self.assertIn("enactments:", payload["content"])
        self.assertIn("name: slide-in", payload["content"])
        self.assertEqual(payload["data"]["enactments"][0]["subject_role"], "provider")

    def test_asset_details_endpoint_returns_brick_geometry_editor_data(self) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/assets/details?"
                "owner_type=library&owner_id=example&kind=brick-geometry&"
                "id=brick-01"
            )
            .json()
        )

        self.assertEqual(payload["asset_type"], "brick-geometry")
        self.assertEqual(
            payload["data"]["filename"],
            "../asset-library/bricks/block.3mf",
        )
        self.assertEqual(
            payload["data"]["model_file"],
            "../asset-library/bricks/block.3mf",
        )
        self.assertEqual(payload["data"]["offset_steps"], [{"type": "identity"}])
        first_connection = payload["data"]["connections"][0]
        self.assertEqual(first_connection["name"], "top")
        self.assertEqual(first_connection["connection_port_id"], "block-socket")
        self.assertEqual(first_connection["port"]["asset_id"], "block-socket")
        self.assertTrue(first_connection["port"]["resolved"])
        self.assertEqual(
            first_connection["offset_steps"],
            [
                {
                    "type": "translation",
                    "vector": {
                        "dx": "0",
                        "dy": "0",
                        "dz": "[block_size] / 2",
                    },
                }
            ],
        )

    def test_asset_details_endpoint_returns_transform_template_data(self) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/assets/details?"
                "owner_type=library&owner_id=example&kind=transform-template&"
                "id=block-half-up"
            )
            .json()
        )

        self.assertEqual(payload["asset_type"], "transform-template")
        self.assertEqual(payload["data"]["preview"]["type"], "transformation")
        self.assertEqual(
            payload["data"]["transformation_steps"][0],
            {
                "type": "translation",
                "vector": {
                    "dx": "0 mm",
                    "dy": "0 mm",
                    "dz": "[block_size] / 2",
                },
            },
        )
        self.assertEqual(
            payload["data"]["preview"]["steps"][0]["parameters"],
            ["dx: 0 mm", "dy: 0 mm", "dz: [block_size] / 2"],
        )

    def test_asset_details_endpoint_returns_camera_preset_editor_data(self) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/assets/details?"
                "owner_type=library&owner_id=example&kind=camera-preset&"
                "id=default-isometric"
            )
            .json()
        )

        self.assertEqual(payload["asset_type"], "camera-preset")
        self.assertEqual(payload["data"]["camera_type"], "directional")
        self.assertEqual(payload["data"]["camera"]["type"], "directional")
        self.assertEqual(payload["data"]["camera_definition"]["direction"]["dx"], "1")
        self.assertEqual(payload["data"]["camera_definition"]["up"]["dz"], "1")

    def test_lighting_reflection_environment_structured_roundtrip(self):
        ref = {
            "owner": {"type": "library", "id": "example"},
            "kind": "lighting-preset",
            "id": "default-studio",
        }
        rig = {
            "mode": "high-contrast",
            "exposure_ev": -0.5,
            "rotation_degrees": 30,
            "contrast": 0.8,
            "strip_intensity": 0,
            "orientation": "camera",
        }
        result = _post_json(
            _router(self.app),
            "/api/assets/render-structured-source",
            {
                "asset_ref": ref,
                "detail_data": {"lights": [], "reflection_environment": rig},
            },
        )
        self.assertEqual(result["data"]["reflection_environment"], rig)
        self.assertIn("mode: high-contrast", result["content"])
        router = _router(self.app)
        for value, valid in [("0.8", True), ("1.2", False)]:
            content = result["content"].replace("contrast: 0.8", f"contrast: {value}")
            check = _post_json(
                router,
                "/api/assets/check-updates",
                {
                    "asset_ref": ref,
                    "updates": {"source": {"content": content}},
                },
            )
            self.assertEqual(check["can_save"], valid)
            if not valid:
                self.assertIn("contrast", str(check["diagnostics"]))

    def test_asset_details_endpoint_returns_lighting_preset_editor_data(self) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/assets/details?"
                "owner_type=library&owner_id=example&kind=lighting-preset&"
                "id=default-studio"
            )
            .json()
        )

        self.assertEqual(payload["asset_type"], "lighting-preset")
        lights = payload["data"]["lights"]
        self.assertEqual([item["index"] for item in lights], [0, 1, 2])
        self.assertEqual(lights[0]["light_type"], "ambient")
        self.assertEqual(lights[0]["definition"]["hemisphere_strength"], 0.65)
        self.assertEqual(lights[0]["definition"]["occlusion_strength"], 0.85)
        self.assertEqual(lights[0]["definition"]["reflection_strength"], 0.65)
        self.assertEqual(lights[0]["definition"]["color"], "#FFFFFF")
        self.assertEqual(lights[1]["light_type"], "directional")
        self.assertEqual(lights[1]["definition"]["direction"]["dz"], "-2")
        self.assertTrue(lights[1]["definition"]["casts_shadows"])
        self.assertEqual(lights[1]["definition"]["angular_size_degrees"], 6)
        self.assertFalse(lights[2]["definition"]["casts_shadows"])

    def test_model_parts_endpoint_returns_inspected_brick_geometry_parts(self) -> None:
        app = FakePreviewApplication(self.app)
        payload = (
            _router(app)
            .handle_get(
                "/api/assets/model-parts?"
                "owner_type=library&owner_id=example&kind=brick-geometry&"
                "id=brick-03"
            )
            .json()
        )

        self.assertEqual(payload["status"], "ready")
        self.assertEqual(payload["model"], "../asset-library/bricks/block-sliced.3mf")
        self.assertEqual(
            payload["parts"],
            [
                {"id": "2", "source": "mesh[1]"},
                {"id": "3", "source": "mesh[2]"},
            ],
        )
        self.assertEqual(app.inspected_geometries, [("example", "brick-03")])

    def test_asset_details_endpoint_returns_scene_companion_data(self) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/assets/details?"
                "owner_type=library&owner_id=example&kind=scene-preset&"
                "id=default-trimetric"
            )
            .json()
        )

        self.assertEqual(payload["data"]["camera"]["asset_id"], "default-trimetric")
        self.assertEqual(payload["data"]["lighting"]["asset_id"], "default-studio")
        self.assertIn("shading", payload["data"]["edge_style"])
        self.assertNotIn("edge-style", payload["data"]["edge_style"].values())
        self.assertTrue(payload["data"]["environment"]["floor"]["enabled"])
        self.assertTrue(payload["data"]["environment"]["shadows"]["enabled"])

    def test_asset_details_endpoint_returns_project_set_asset_data(self) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/assets/details?"
                "owner_type=project&owner_id=example-project&"
                "kind=set&id=set-001"
            )
            .json()
        )

        self.assertEqual(payload["asset_type"], "set")
        self.assertEqual(payload["data"]["id"], "set-001")
        self.assertNotIn("slug", payload["data"])
        bricks = payload["data"]["bricks"]
        self.assertEqual(len(bricks), 3)
        self.assertEqual(bricks[0]["alias"], "block")
        self.assertEqual(bricks[0]["materialized_brick_id"], "brick-01-default")
        self.assertEqual(bricks[0]["count"], 4)

    def test_asset_details_endpoint_returns_project_video_asset_data(self) -> None:
        profile = (
            _router(self.app)
            .handle_get(
                "/api/assets/details?"
                "owner_type=project&owner_id=example-project&"
                "kind=video-export-profile&id=screen-1080p"
            )
            .json()
        )
        style = (
            _router(self.app)
            .handle_get(
                "/api/assets/details?"
                "owner_type=project&owner_id=example-project&"
                "kind=manual-animation-style&id=default-motion"
            )
            .json()
        )
        video = (
            _router(self.app)
            .handle_get(
                "/api/assets/details?"
                "owner_type=project&owner_id=example-project&"
                "kind=video&id=three-block-line-guide"
            )
            .json()
        )

        self.assertEqual(
            profile["data"]["frame_size"]["type"],
            "height",
        )
        self.assertEqual(profile["data"]["frame_size"]["height_px"], 1080)
        self.assertEqual(profile["data"]["codec"], "h264")
        self.assertEqual(style["data"]["manual_style"]["asset_id"], "default-manual")
        self.assertEqual(
            style["data"]["connections"]["direct"]["timing"]["easing"],
            "ease-out",
        )
        self.assertEqual(
            style["data"]["subassembly_rotation"]["motion"],
            "animated",
        )
        self.assertEqual(style["data"]["subassembly_rotation"]["pause_seconds"], 0.0)
        self.assertEqual(style["data"]["buffer_popup"]["max_frame_ratio"], 0.35)
        self.assertAlmostEqual(
            style["data"]["buffer_popup"]["placement"]["offset_x_ratio"],
            -32 / 1080,
        )
        self.assertAlmostEqual(
            style["data"]["buffer_popup"]["animation"]["slide_distance_ratio"],
            40 / 1080,
        )
        self.assertAlmostEqual(
            style["data"]["overlay_text"]["style"]["font_size_ratio"],
            0.088889,
        )
        self.assertEqual(style["data"]["overlay_text"]["duration_seconds"], 0.0)
        self.assertNotIn(
            "font_size_px",
            style["data"]["overlay_text"]["style"],
        )
        self.assertNotIn("export_profile", video["data"])
        self.assertEqual(video["data"]["canvas"]["aspect_ratio"], "16:9")
        self.assertEqual(video["data"]["clips"][0]["type"], "composition")

        with tempfile.TemporaryDirectory() as temporary_directory:
            project_root = Path(temporary_directory) / "example"
            shutil.copytree(self.project_path.parent, project_root)
            project_path = project_root / "project"
            video_source = project_path / "videos" / "three-block-line-guide.yaml"
            video_source.write_text(
                video_source.read_text(encoding="utf-8").replace(
                    "    animation_style: default-motion\n",
                    "    animation_style: default-motion\n"
                    "    step_range:\n"
                    "      from: 2\n"
                    "      to: 4\n",
                ),
                encoding="utf-8",
            )
            ranged_app = BricklibApplication(
                project_path,
                ProjectLoader().load_project(project_path),
            )

            ranged_video = (
                _router(ranged_app)
                .handle_get(
                    "/api/assets/details?"
                    "owner_type=project&owner_id=example-project&"
                    "kind=video&id=three-block-line-guide"
                )
                .json()
            )

        self.assertEqual(
            ranged_video["data"]["clips"][1]["step_range"],
            {"from": 2, "to": 4},
        )

    def test_asset_check_source_update_reports_diagnostics(self) -> None:
        payload = _post_json(
            _router(self.app),
            "/api/assets/check-source-update",
            {
                "asset_ref": {
                    "owner": {"type": "library", "id": "example"},
                    "kind": "materialized-brick",
                    "id": "brick-01-default",
                },
                "updated_content": "id: brick-01-default\n",
            },
        )

        self.assertFalse(payload["can_save"])
        self.assertEqual(payload["diagnostics"][0]["severity"], "error")

    def test_set_source_update_rejects_duplicate_aliases(self) -> None:
        payload = _post_json(
            _router(self.app),
            "/api/assets/check-source-update",
            {
                "asset_ref": {
                    "owner": {"type": "project", "id": "example-project"},
                    "kind": "set",
                    "id": "set-001",
                },
                "updated_content": textwrap.dedent(
                    """
                    id: set-001
                    bricks:
                      - alias: block
                        materialized_brick_id: brick-01-default
                        count: 4
                      - alias: block
                        materialized_brick_id: brick-02-default
                        count: 4
                    """
                ),
            },
        )

        self.assertFalse(payload["can_save"])
        self.assertTrue(
            any(
                diagnostic["severity"] == "error"
                and "brick set alias" in diagnostic["message"]
                for diagnostic in payload["diagnostics"]
            )
        )

    def test_asset_save_source_update_writes_source_and_reloads_project(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            root = Path(temporary_dir)
            shutil.copytree(
                self.project_path,
                root / "project",
            )
            shutil.copytree(
                self.project_path.parent / "asset-library",
                root / "asset-library",
            )
            registry = ProjectLoader().load_project(str(root / "project"))
            app = BricklibApplication(root / "project", registry)
            router = _router(app)
            content = router.handle_get(
                "/api/assets/content?"
                "owner_type=library&owner_id=example&kind=materialized-brick&"
                "id=brick-01-default"
            ).json()["content"]

            payload = _post_json(
                router,
                "/api/assets/save-source-update",
                {
                    "asset_ref": {
                        "owner": {"type": "library", "id": "example"},
                        "kind": "materialized-brick",
                        "id": "brick-01-default",
                    },
                    "updated_content": content.replace(
                        "  - starter\n",
                        "  - starter\n  - edited\n",
                    ),
                },
            )

            self.assertTrue(payload["can_save"])
            self.assertEqual(
                sorted(payload["changes"]),
                ["id", "path", "source"],
            )
            self.assertTrue(payload["changes"]["source"]["requested"])
            self.assertFalse(payload["changes"]["path"]["requested"])
            self.assertFalse(payload["changes"]["id"]["requested"])
            self.assertIn("edited", payload["updated_asset"]["tags"])
            saved_content = (
                root / "asset-library" / "materialized-bricks" / "brick-01-block.yaml"
            ).read_text(encoding="utf-8")
            self.assertIn("edited", saved_content)
            assets = router.handle_get(
                "/api/libraries/assets?"
                "asset_type=materialized-brick&library_id=example&tag=edited"
            ).json()
            self.assertEqual(assets["items"][0]["asset_id"], "brick-01-default")

    def test_asset_copy_settings_endpoint_preserves_target_id_without_saving(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            root = Path(temporary_dir)
            shutil.copytree(self.project_path, root / "project")
            shutil.copytree(
                self.project_path.parent / "asset-library",
                root / "asset-library",
            )
            registry = ProjectLoader().load_project(str(root / "project"))
            app = BricklibApplication(root / "project", registry)
            router = _router(app)
            target_file = root / "asset-library" / "materials" / "example-material.yaml"

            payload = _post_json(
                router,
                "/api/assets/copy-settings",
                {
                    "target_asset_ref": _asset_ref(
                        "example",
                        "material",
                        "example-material",
                    ),
                    "source_asset_ref": _asset_ref(
                        "example",
                        "material",
                        "example-accent-material",
                    ),
                },
            )
            saved_content = target_file.read_text(encoding="utf-8")

        self.assertTrue(payload["can_save"])
        self.assertEqual(payload["source_asset_ref"]["id"], "example-accent-material")
        self.assertEqual(payload["updated_id"], "example-material")
        self.assertTrue(payload["changes"]["source"]["requested"])
        self.assertTrue(payload["changes"]["source"]["changed"])
        self.assertIn("id: example-material", payload["updated_content"])
        self.assertNotIn("id: example-accent-material", payload["updated_content"])
        self.assertIn("color: '#ff8b32'", payload["updated_content"])
        self.assertEqual(payload["data"]["color"], "#FF8B32")
        self.assertEqual(payload["data"]["type"], "generic")
        self.assertIn('color: "#3094ff"', saved_content)

    def test_asset_copy_settings_plan_endpoint_returns_sections(self) -> None:
        payload = _post_json(
            _router(self.app),
            "/api/assets/copy-settings-plan",
            {
                "target_asset_ref": _asset_ref(
                    "example",
                    "material",
                    "example-material",
                ),
                "source_asset_ref": _asset_ref(
                    "example",
                    "material",
                    "example-accent-material",
                ),
            },
        )

        self.assertEqual(payload["target_asset_ref"]["id"], "example-material")
        self.assertEqual(payload["source_asset_ref"]["id"], "example-accent-material")
        self.assertEqual(
            [section["key"] for section in payload["sections"]],
            ["type", "vendor_info", "representation"],
        )
        self.assertNotIn("id", [section["key"] for section in payload["sections"]])
        self.assertTrue(all(section["selected"] for section in payload["sections"]))

    def test_asset_copy_settings_endpoint_copies_selected_sections_only(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            root = Path(temporary_dir)
            shutil.copytree(self.project_path, root / "project")
            shutil.copytree(
                self.project_path.parent / "asset-library",
                root / "asset-library",
            )
            source_file = (
                root / "asset-library" / "materials" / "example-accent-material.yaml"
            )
            source_file.write_text(
                source_file.read_text(encoding="utf-8")
                .replace("type: generic", "type: pla")
                .replace("vendor_name: null", "vendor_name: Source Vendor"),
                encoding="utf-8",
            )
            target_file = root / "asset-library" / "materials" / "example-material.yaml"
            registry = ProjectLoader().load_project(str(root / "project"))
            app = BricklibApplication(root / "project", registry)
            router = _router(app)

            payload = _post_json(
                router,
                "/api/assets/copy-settings",
                {
                    "target_asset_ref": _asset_ref(
                        "example",
                        "material",
                        "example-material",
                    ),
                    "source_asset_ref": _asset_ref(
                        "example",
                        "material",
                        "example-accent-material",
                    ),
                    "sections": ["representation"],
                },
            )
            saved_content = target_file.read_text(encoding="utf-8")

        self.assertTrue(payload["can_save"])
        self.assertIn("id: example-material", payload["updated_content"])
        self.assertIn("type: generic", payload["updated_content"])
        self.assertIn("vendor_name: null", payload["updated_content"])
        self.assertNotIn("type: pla", payload["updated_content"])
        self.assertNotIn("Source Vendor", payload["updated_content"])
        self.assertIn("color: '#ff8b32'", payload["updated_content"])
        self.assertIn('color: "#3094ff"', saved_content)

    def test_asset_copy_settings_endpoint_returns_updated_brick_geometry_details(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            root = Path(temporary_dir)
            shutil.copytree(self.project_path, root / "project")
            shutil.copytree(
                self.project_path.parent / "asset-library",
                root / "asset-library",
            )
            target_file = (
                root / "asset-library" / "brick-geometries" / "brick-02-connector.yaml"
            )
            registry = ProjectLoader().load_project(str(root / "project"))
            app = BricklibApplication(root / "project", registry)
            router = _router(app)

            payload = _post_json(
                router,
                "/api/assets/copy-settings",
                {
                    "target_asset_ref": _asset_ref(
                        "example",
                        "brick-geometry",
                        "brick-02",
                    ),
                    "source_asset_ref": _asset_ref(
                        "example",
                        "brick-geometry",
                        "brick-01",
                    ),
                    "sections": ["connections"],
                },
            )
            saved_content = target_file.read_text(encoding="utf-8")

        self.assertTrue(payload["can_save"])
        self.assertIn("id: brick-02", payload["updated_content"])
        self.assertNotIn("id: brick-01", payload["updated_content"])
        self.assertIn("filename: bricks/connector.3mf", payload["updated_content"])
        self.assertIn("connection_port_id: block-socket", payload["updated_content"])
        self.assertIn("connection_port_id: connector-half", saved_content)
        self.assertEqual(
            [connection["name"] for connection in payload["data"]["connections"]],
            ["top", "bottom", "right", "left", "back", "front"],
        )
        self.assertEqual(
            payload["data"]["connections"][0]["connection_port_id"],
            "block-socket",
        )

    def test_asset_change_id_returns_affected_assets(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            root = Path(temporary_dir)
            shutil.copytree(self.project_path, root / "project")
            shutil.copytree(
                self.project_path.parent / "asset-library",
                root / "asset-library",
            )
            registry = ProjectLoader().load_project(str(root / "project"))
            app = BricklibApplication(root / "project", registry)
            router = _router(app)

            payload = _post_json(
                router,
                "/api/assets/change-id",
                {
                    "asset_ref": {
                        "owner": {"type": "library", "id": "example"},
                        "kind": "variable",
                        "id": "block_size",
                    },
                    "new_id": "block_depth",
                },
            )

            self.assertTrue(payload["can_save"])
            self.assertEqual(
                payload["updated_asset_ref"],
                {
                    "owner": {"type": "library", "id": "example"},
                    "kind": "variable",
                    "id": "block_depth",
                },
            )
            self.assertTrue(
                any(
                    item["asset_ref"]
                    == {
                        "owner": {"type": "library", "id": "example"},
                        "kind": "brick-geometry",
                        "id": "brick-01",
                    }
                    and item["reason"] == "reference-update"
                    for item in payload["affected_assets"]
                )
            )

    def test_asset_source_path_rename_endpoint_renames_storage_name(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            root = Path(temporary_dir)
            shutil.copytree(self.project_path, root / "project")
            shutil.copytree(
                self.project_path.parent / "asset-library",
                root / "asset-library",
            )
            registry = ProjectLoader().load_project(str(root / "project"))
            app = BricklibApplication(root / "project", registry)
            router = _router(app)

            payload = _post_json(
                router,
                "/api/assets/rename-source-path",
                {
                    "asset_ref": {
                        "owner": {"type": "library", "id": "example"},
                        "kind": "variable",
                        "id": "block_size",
                    },
                    "new_name": "shared-block-size.yaml",
                },
            )

            self.assertTrue(payload["can_save"])
            self.assertEqual(payload["path_kind"], "file")
            self.assertEqual(payload["source_name"], "block_size.yaml")
            self.assertEqual(payload["target_name"], "shared-block-size.yaml")
            self.assertTrue(
                (
                    root / "asset-library" / "variables" / "shared-block-size.yaml"
                ).exists()
            )

    def test_asset_updates_endpoint_updates_project_asset_tags_in_source(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            root = Path(temporary_dir)
            shutil.copytree(self.project_path, root / "project")
            shutil.copytree(
                self.project_path.parent / "asset-library",
                root / "asset-library",
            )
            registry = ProjectLoader().load_project(str(root / "project"))
            app = BricklibApplication(root / "project", registry)
            router = _router(app)
            asset_ref = {
                "owner": {"type": "project", "id": "example-project"},
                "kind": "document-export-profile",
                "id": "screen-pdf",
            }
            content = router.handle_get(
                "/api/assets/content?"
                "owner_type=project&owner_id=example-project&"
                "kind=document-export-profile&id=screen-pdf"
            ).json()["content"]

            payload = _post_json(
                router,
                "/api/assets/save-updates",
                {
                    "asset_ref": asset_ref,
                    "updates": {
                        "source": {
                            "content": content.replace(
                                "format: pdf\n",
                                "tags:\n  - export_pdf\n  - default2\nformat: pdf\n",
                            ),
                        },
                    },
                },
            )
            metadata = router.handle_get(
                "/api/assets/metadata?"
                "owner_type=project&owner_id=example-project&"
                "kind=document-export-profile&id=screen-pdf"
            ).json()

        self.assertTrue(payload["can_save"])
        self.assertTrue(payload["changes"]["source"]["requested"])
        self.assertEqual(payload["updated_asset"]["tags"], ["export_pdf", "default2"])
        self.assertEqual(metadata["tags"], ["export_pdf", "default2"])

    def test_asset_updates_endpoint_rejects_invalid_tags_in_source(self) -> None:
        payload = _post_json(
            _router(self.app),
            "/api/assets/check-updates",
            {
                "asset_ref": {
                    "owner": {"type": "project", "id": "example-project"},
                    "kind": "document-export-profile",
                    "id": "screen-pdf",
                },
                "updates": {
                    "source": {
                        "content": (
                            "id: screen-pdf\n"
                            "tags:\n"
                            "  - Bad\n"
                            "format: pdf\n"
                            "description: Color-managed PDF for screens and "
                            "ordinary sharing.\n"
                        ),
                    },
                },
            },
        )

        self.assertFalse(payload["can_save"])
        self.assertIn("lowercase", payload["diagnostics"][0]["message"])

    def test_asset_tags_update_endpoint_replaces_indentless_tags(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            root = Path(temporary_dir)
            shutil.copytree(self.project_path, root / "project")
            shutil.copytree(
                self.project_path.parent / "asset-library",
                root / "asset-library",
            )
            source_file = (
                root / "asset-library" / "materialized-bricks" / "brick-01-block.yaml"
            )
            source_file.write_text(
                source_file.read_text(encoding="utf-8").replace(
                    "tags:\n  - block\n  - starter\n",
                    "tags:\n- block\n- starter\n",
                ),
                encoding="utf-8",
            )
            registry = ProjectLoader().load_project(str(root / "project"))
            app = BricklibApplication(root / "project", registry)
            router = _router(app)
            asset_ref = {
                "owner": {"type": "library", "id": "example"},
                "kind": "materialized-brick",
                "id": "brick-01-default",
            }

            payload = _post_json(
                router,
                "/api/assets/save-tags-update",
                {
                    "asset_ref": asset_ref,
                    "tags": ["block", "starter", "edited"],
                },
            )
            metadata = router.handle_get(
                "/api/assets/metadata?"
                "owner_type=library&owner_id=example&"
                "kind=materialized-brick&id=brick-01-default"
            ).json()

        self.assertTrue(payload["can_save"])
        self.assertEqual(
            payload["updated_asset"]["tags"],
            ["block", "starter", "edited"],
        )
        self.assertIn(
            "tags:\n  - block\n  - starter\n  - edited\n",
            payload["updated_content"],
        )
        self.assertNotIn("tags:\n- block", payload["updated_content"])
        self.assertEqual(metadata["tags"], ["block", "starter", "edited"])

    def test_asset_tags_update_endpoint_replaces_indented_tags(self) -> None:
        payload = _post_json(
            _router(self.app),
            "/api/assets/check-tags-update",
            {
                "asset_ref": {
                    "owner": {"type": "library", "id": "example"},
                    "kind": "materialized-brick",
                    "id": "brick-01-default",
                },
                "tags": ["block", "starter", "checked"],
            },
        )

        self.assertTrue(payload["can_save"])
        self.assertEqual(
            payload["updated_asset"]["tags"],
            ["block", "starter", "checked"],
        )
        self.assertIn(
            "tags:\n  - block\n  - starter\n  - checked\n",
            payload["updated_content"],
        )

    def test_asset_tags_update_endpoint_inserts_missing_tags_after_id(self) -> None:
        payload = _post_json(
            _router(self.app),
            "/api/assets/check-tags-update",
            {
                "asset_ref": {
                    "owner": {"type": "library", "id": "example"},
                    "kind": "brick-geometry",
                    "id": "brick-01",
                },
                "tags": ["block"],
            },
        )

        self.assertTrue(payload["can_save"])
        self.assertEqual(payload["updated_asset"]["tags"], ["block"])
        self.assertIn(
            "id: brick-01\ntags:\n  - block\nfilename: bricks/block.3mf",
            payload["updated_content"],
        )

    def test_asset_tags_update_endpoint_uses_updated_content_base(self) -> None:
        content = self._library_asset_source("brick-geometries/brick-01-block.yaml")
        draft_content = content.replace(
            "connections:\n",
            (
                "connections:\n"
                "- name: side_extra\n"
                "  offset:\n"
                "    steps: []\n"
                "  connection_port_id: block-socket\n"
            ),
            1,
        )

        payload = _post_json(
            _router(self.app),
            "/api/assets/check-tags-update",
            {
                "asset_ref": {
                    "owner": {"type": "library", "id": "example"},
                    "kind": "brick-geometry",
                    "id": "brick-01",
                },
                "updated_content": draft_content,
                "tags": ["block", "edited"],
            },
        )

        self.assertTrue(payload["can_save"])
        self.assertEqual(payload["updated_asset"]["tags"], ["block", "edited"])
        self.assertIn("tags:\n  - block\n  - edited\n", payload["updated_content"])
        self.assertIn("- name: side_extra\n", payload["updated_content"])
        self.assertIn(
            "connection_port_id: block-socket\n",
            payload["updated_content"],
        )

    def test_asset_tags_update_endpoint_writes_empty_tags(self) -> None:
        payload = _post_json(
            _router(self.app),
            "/api/assets/check-tags-update",
            {
                "asset_ref": {
                    "owner": {"type": "library", "id": "example"},
                    "kind": "materialized-brick",
                    "id": "brick-01-default",
                },
                "tags": [],
            },
        )

        self.assertTrue(payload["can_save"])
        self.assertEqual(payload["updated_asset"]["tags"], [])
        self.assertIn("tags: []\ngeometry_id:", payload["updated_content"])

    def test_asset_tags_update_endpoint_rejects_invalid_tags(self) -> None:
        payload = _post_json(
            _router(self.app),
            "/api/assets/check-tags-update",
            {
                "asset_ref": {
                    "owner": {"type": "library", "id": "example"},
                    "kind": "materialized-brick",
                    "id": "brick-01-default",
                },
                "tags": ["Bad"],
            },
        )

        self.assertFalse(payload["can_save"])
        self.assertIn("lowercase", payload["diagnostics"][0]["message"])

    def test_config_file_endpoints_reject_startup_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "project"
            shutil.copytree(self.project_path, project)
            shutil.copytree(
                self.project_path.parent / "asset-library", root / "asset-library"
            )
            registry = ProjectLoader().load_project(project)
            app = BricklibApplication(project, registry)
            router = _router(app)
            for kind, item_id, filename in (
                ("project-config", "project", "project.yaml"),
                ("orchestration-config", "orchestration", "orchestration.yaml"),
            ):
                with self.subTest(kind=kind):
                    path = project / filename
                    original = path.read_text()
                    response = router.handle_get(
                        f"/api/config-files/content?kind={kind}&id={item_id}"
                    )
                    self.assertEqual(response.status, HTTPStatus.BAD_REQUEST)
                    self.assertNotIn("content", response.json())
                    body = json.dumps(
                        {
                            "config_ref": {"kind": kind, "id": item_id},
                            "updated_content": original + "\n# change\n",
                        }
                    ).encode()
                    for operation in ("check-update", "save-update"):
                        response = router.handle_post(
                            f"/api/config-files/{operation}", body
                        )
                        self.assertEqual(response.status, HTTPStatus.BAD_REQUEST)
                        self.assertIn("error", response.json())
                    self.assertEqual(path.read_text(), original)
                    self.assertIs(app.registry, registry)

    def test_config_file_editor_rejects_symlink_to_startup_file(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            path = project / "project.yaml"
            path.write_text("id: sample\nlibraries: []\n")
            app = BricklibApplication(project, ProjectLoader().load_project(project))
            (project / "cli.yaml").symlink_to(path)
            router = _router(app)
            response = router.handle_get(
                "/api/config-files/content?kind=cli-config&id=cli"
            )
            self.assertEqual(response.status, HTTPStatus.BAD_REQUEST)
            original = path.read_bytes()
            response = router.handle_post(
                "/api/config-files/save-update",
                json.dumps(
                    {
                        "config_ref": {"kind": "cli-config", "id": "cli"},
                        "updated_content": "version: 1\n",
                    }
                ).encode(),
            )
            self.assertEqual(response.status, HTTPStatus.BAD_REQUEST)
            self.assertEqual(path.read_bytes(), original)

    def test_project_asset_metadata_endpoint_returns_precomputed_references(
        self,
    ) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/assets/metadata?"
                "owner_type=project&owner_id=example-project&kind=set&id=set-001"
            )
            .json()
        )

        direct_dependencies = {
            (item["scope"], item.get("asset_type"), item.get("asset_id"))
            for item in payload["dependencies"]["direct"]
        }

        self.assertEqual(
            payload["asset_ref"],
            {
                "owner": {"type": "project", "id": "example-project"},
                "kind": "set",
                "id": "set-001",
            },
        )
        self.assertEqual(payload["source_filename"], "set.yaml")
        self.assertEqual(payload["source_location"]["path_kind"], "directory")
        self.assertEqual(
            payload["source_location"]["source_name"],
            "set-001-basic-bricks",
        )
        self.assertEqual(
            payload["capabilities"],
            {
                "source_path_rename": True,
                "asset_id_rename": True,
                "tags": True,
            },
        )
        self.assertIn(
            ("library-asset", "materialized-brick", "brick-01-default"),
            direct_dependencies,
        )
        self.assertEqual(
            [
                (item["scope"], item["kind"], item["id"])
                for item in payload["used_by"]["direct"]
            ],
            [
                ("project-asset", "manual", "set-001-three-block-line"),
                ("project-asset", "video", "arrangement-tour"),
            ],
        )

    def test_project_asset_metadata_endpoint_links_documents_and_page_formats(
        self,
    ) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/assets/metadata?"
                "owner_type=project&owner_id=example-project&"
                "kind=document&id=instruction-book"
            )
            .json()
        )

        direct_dependencies = {
            (item["scope"], item["kind"], item["id"])
            for item in payload["dependencies"]["direct"]
        }

        self.assertIn(
            ("project-asset", "manual", "set-001-three-block-line"),
            direct_dependencies,
        )
        self.assertIn(
            ("project-asset", "page-format", "a5-landscape-booklet"),
            direct_dependencies,
        )

    def test_manual_style_project_asset_content_endpoint_returns_source(self) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/assets/content?"
                "owner_type=project&owner_id=example-project&"
                "kind=manual-style&id=default-manual"
            )
            .json()
        )

        self.assertEqual(payload["source_filename"], "default-manual.yaml")
        self.assertIn("id: default-manual", payload["content"])
        self.assertTrue(payload["capabilities"]["tags"])
        self.assertEqual(payload["data"]["buffer"]["presentation"]["type"], "collage")

    def test_manual_style_structured_source_uses_schema_detail_types(self) -> None:
        router = _router(self.app)
        content_payload = router.handle_get(
            "/api/assets/content?"
            "owner_type=project&owner_id=example-project&"
            "kind=manual-style&id=default-manual"
        ).json()
        detail_data = content_payload["data"]
        self.assertFalse(detail_data["complex"]["repetition_with_subassembly"])
        detail_data["complex"]["repetition_with_subassembly"] = True
        detail_data["buffer"]["presentation"] = {
            **detail_data["buffer"]["presentation"],
            "type": "framed-tiles",
            "tile": {"frame": None},
        }
        detail_data["buffer"]["presentation"]["count_label"]["placement"] = {
            "anchor": "bottom-right",
            "offset_x_px": -8,
            "offset_y_px": -8,
        }
        detail_data["subassembly"]["output"] = {
            **detail_data["subassembly"]["output"],
            "size": {
                "width_px": 1200,
                "height_px": 800,
            },
        }

        payload = _post_json(
            router,
            "/api/assets/render-structured-source",
            {
                "asset_ref": _project_asset_ref(
                    "example-project",
                    "manual-style",
                    "default-manual",
                ),
                "detail_data": detail_data,
            },
        )

        self.assertTrue(payload["data"]["complex"]["repetition_with_subassembly"])
        self.assertIn("repetition_with_subassembly: true", payload["content"])
        presentation = payload["data"]["buffer"]["presentation"]
        self.assertEqual(presentation["type"], "framed-tiles")
        self.assertNotIn("manual-buffer-presentation", presentation["type"])
        self.assertEqual(
            presentation["count_label"]["placement"]["offset_x_px"],
            -8,
        )
        self.assertEqual(
            presentation["count_label"]["placement"]["offset_y_px"],
            -8,
        )
        self.assertEqual(
            payload["data"]["subassembly"]["output"]["size"]["width_px"],
            1200,
        )
        self.assertEqual(
            payload["data"]["subassembly"]["output"]["size"]["height_px"],
            800,
        )
        self.assertIn("type: framed-tiles", payload["content"])
        self.assertIn("offset_x_px: -8", payload["content"])
        self.assertIn("offset_y_px: -8", payload["content"])
        self.assertIn("width_px: 1200", payload["content"])
        self.assertIn("height_px: 800", payload["content"])

    def test_manual_project_asset_content_endpoint_disables_tags(self) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/assets/content?"
                "owner_type=project&owner_id=example-project&"
                "kind=manual&id=set-001-three-block-line"
            )
            .json()
        )

        self.assertEqual(payload["source_filename"], "three-block-line.bams")
        self.assertFalse(payload["capabilities"]["tags"])

    def test_project_file_content_accepts_loaded_project_root_paths(self) -> None:
        project_path = Path("projects/at-sets/project")
        registry = ProjectLoader().load_project(str(project_path))
        app = BricklibApplication(project_path, registry)

        payload = (
            _router(app)
            .handle_get(
                "/api/assets/content?"
                "owner_type=project&owner_id=at-sets&"
                "kind=document-export-profile&id=print-pdf-x1a"
            )
            .json()
        )

        self.assertEqual(payload["source_filename"], "print-pdf-x1a.yaml")
        self.assertIn("id: print-pdf-x1a", payload["content"])

    def test_config_file_check_update_reports_yaml_errors(self) -> None:
        payload = _post_json(
            _router(self.app),
            "/api/config-files/check-update",
            {
                "config_ref": {
                    "kind": "cli-config",
                    "id": "cli",
                },
                "updated_content": "id: [broken\n",
            },
        )

        self.assertFalse(payload["can_save"])
        self.assertEqual(payload["diagnostics"][0]["severity"], "error")

    def test_config_file_save_update_writes_and_reloads_project(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            root = Path(temporary_dir)
            shutil.copytree(self.project_path, root / "project")
            shutil.copytree(
                self.project_path.parent / "asset-library",
                root / "asset-library",
            )
            registry = ProjectLoader().load_project(str(root / "project"))
            app = BricklibApplication(root / "project", registry)
            router = _router(app)
            content = router.handle_get(
                "/api/config-files/content?kind=cli-config&id=cli"
            ).json()["content"]

            payload = _post_json(
                router,
                "/api/config-files/save-update",
                {
                    "config_ref": {
                        "kind": "cli-config",
                        "id": "cli",
                    },
                    "updated_content": content.replace(
                        "reports/documents",
                        "reports/updated",
                    ),
                },
            )

            self.assertTrue(payload["can_save"])
            self.assertIn(
                "reports/updated",
                (root / "project" / "cli.yaml").read_text(encoding="utf-8"),
            )
            self.assertIsNot(app.registry, registry)

    def test_manual_inspection_endpoint_returns_backend_step_metadata(self) -> None:
        content = (self.project_path / "manuals" / "three-block-line.bams").read_text(
            encoding="utf-8"
        )

        payload = _post_json(
            _router(self.app),
            "/api/manuals/inspect",
            {
                "updated_content": content,
            },
        )

        self.assertEqual(payload["source"], "backend")
        self.assertEqual(payload["status"], "ready")
        self.assertEqual(len(payload["steps"]), 11)
        first_step = payload["steps"][0]
        self.assertEqual(first_step["key"], "named:first_connection_parts")
        self.assertEqual(first_step["label"], "first_connection_parts")
        self.assertEqual(first_step["line"], 5)
        self.assertEqual(first_step["source_range"]["start_line"], 5)
        metadata = first_step["metadata"]
        self.assertEqual(metadata["statement_count"], 2)
        self.assertEqual(metadata["assignments"], ["left_block", "first_connector"])
        self.assertEqual(metadata["functions"], ["allocate"])
        brick_references = metadata["brick_references"]
        self.assertEqual(brick_references[0]["scope"], "library-asset")
        self.assertEqual(brick_references[0]["library_id"], "example")
        self.assertEqual(brick_references[0]["asset_type"], "materialized-brick")
        self.assertEqual(brick_references[0]["asset_id"], "brick-01-default")
        self.assertEqual(first_step["preview"]["status"], "not-implemented")

    def test_manual_inspection_endpoint_infers_set_context_from_asset_ref(
        self,
    ) -> None:
        project_path = Path("projects/at-sets/project")
        registry = ProjectLoader().load_project(str(project_path))
        app = BricklibApplication(project_path, registry)
        content = (
            project_path / "sets" / "set-001-house" / "manuals" / "simple-house.bams"
        ).read_text(encoding="utf-8")

        payload = _post_json(
            _router(app),
            "/api/manuals/inspect",
            {
                "asset_ref": _project_asset_ref(
                    "at-sets",
                    "manual",
                    "set-001-simple-house",
                ),
                "updated_content": content,
            },
        )

        references = [
            reference
            for step in payload["steps"]
            for reference in step["metadata"]["brick_references"]
            if reference["raw_value"] == "$main-block"
        ]
        self.assertEqual(payload["status"], "ready")
        self.assertTrue(references)
        self.assertTrue(references[0]["resolved"])
        self.assertEqual(references[0]["set_id"], "set-001")
        self.assertEqual(references[0]["library_id"], "at")
        self.assertEqual(references[0]["asset_id"], "AT10010-f001")

    def test_preview_batches_keep_completed_outputs_after_worker_failure(self):
        batches = []

        def handler(task):
            if task.required_capabilities == ASSEMBLY_CAPABILITIES:
                path = Path(task.payload["prepared"])
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
                return {}
            self.assertNotIn("content", task.payload)
            outputs = task.payload["outputs"]
            batches.append([output["step_index"] for output in outputs])
            for output in outputs:
                if output["step_index"] == 9 and len(batches) == 2:
                    raise TaskExecutionError("worker died")
                Path(output["output_file"]).write_bytes(b"png")
            return {}

        with tempfile.TemporaryDirectory() as directory:
            worker = RecordingWorkerOrchestrator(handler)
            router = _router(
                self.app, render_cache_dir=Path(directory), worker_orchestrator=worker
            )
            endpoint = "/api/previews/manual-steps"
            data = {
                "updated_content": (
                    self.project_path / "manuals/three-block-line.bams"
                ).read_text(),
                "steps": [{"step_index": i} for i in range(10)],
            }
            first = _post_json(router, endpoint, data)
            self.assertEqual(first["status"], "partial")
            self.assertEqual(first["previews"][8]["status"], "ready")
            self.assertEqual(first["previews"][9]["message"], "worker died")
            second = _post_json(router, endpoint, data)
            self.assertEqual(second["status"], "ready")
            self.assertEqual(batches, [list(range(8)), [8, 9], [9]])
            _post_json(
                router,
                endpoint,
                {**data, "steps": [{"step_index": 9}], "preview_width": 123},
            )
            self.assertEqual(len(worker.tasks), 5)

    def test_manual_step_preview_endpoint_renders_batch_and_reuses_cache(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            render_cache_dir = Path(temporary_dir) / "render-cache"
            app = FakePreviewApplication(self.app)
            router = _router(app, render_cache_dir=render_cache_dir)
            content = (
                self.project_path / "manuals" / "three-block-line.bams"
            ).read_text(encoding="utf-8")

            first = _post_json(
                router,
                "/api/previews/manual-steps",
                {
                    "updated_content": content,
                    "steps": [
                        {
                            "step_index": 0,
                            "step_key": "named:first_connection_parts",
                        },
                        {
                            "step_index": 1,
                            "step_key": "named:first_connection",
                        },
                    ],
                    "preview_width": 320,
                    "preview_height": 180,
                    "preview_scale": 2,
                },
            )
            second = _post_json(
                router,
                "/api/previews/manual-steps",
                {
                    "updated_content": content,
                    "steps": [
                        {
                            "step_index": 0,
                            "step_key": "named:first_connection_parts",
                        },
                        {
                            "step_index": 1,
                            "step_key": "named:first_connection",
                        },
                    ],
                    "preview_width": 320,
                    "preview_height": 180,
                    "preview_scale": 2,
                },
            )

            self.assertEqual(first["status"], "ready")
            self.assertEqual(len(first["previews"]), 2)
            self.assertFalse(first["previews"][0]["cache_hit"])
            self.assertFalse(first["previews"][1]["cache_hit"])
            self.assertEqual(first["preview_width"], 320)
            self.assertEqual(first["preview_height"], 180)
            self.assertEqual(first["preview_scale"], 2)
            self.assertEqual(first["render_width"], 640)
            self.assertEqual(first["render_height"], 360)
            self.assertEqual(second["status"], "ready")
            self.assertEqual(len(second["previews"]), 2)
            self.assertTrue(second["previews"][0]["cache_hit"])
            self.assertTrue(second["previews"][1]["cache_hit"])
            self.assertEqual(app.rendered_manual_step_batches, [(0, 1)])
            self.assertEqual(app.rendered_manual_step_set_ids, [None])

            image = router.handle_get(first["previews"][0]["preview_url"])
            self.assertEqual(image.status, HTTPStatus.OK)
            self.assertEqual(image.content_type, "image/png")
            self.assertEqual(image.body, b"manual-step-preview-0")

    def test_manual_step_preview_endpoint_uses_manual_style_for_cache(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            temporary_path = Path(temporary_dir)
            example_copy = temporary_path / "example"
            shutil.copytree(self.project_path.parent, example_copy)
            project_path = example_copy / "project"
            default_style_file = project_path / "manual-styles" / "default-manual.yaml"
            alternate_style_file = (
                project_path / "manual-styles" / "alternate-manual.yaml"
            )
            alternate_style_file.write_text(
                default_style_file.read_text(encoding="utf-8").replace(
                    "id: default-manual",
                    "id: alternate-manual",
                    1,
                ),
                encoding="utf-8",
            )
            registry = ProjectLoader().load_project(str(project_path))
            selected_manual_style_id = next(
                manual_style.id.value
                for manual_style in registry.manual_styles
                if manual_style.id != registry.manual_styles[0].id
            )
            wrapped = BricklibApplication(project_path, registry)
            render_cache_dir = temporary_path / "render-cache"
            app = FakePreviewApplication(wrapped)
            router = _router(app, render_cache_dir=render_cache_dir)
            content = (project_path / "manuals" / "three-block-line.bams").read_text(
                encoding="utf-8"
            )
            base_payload = {
                "updated_content": content,
                "steps": [
                    {
                        "step_index": 0,
                        "step_key": "named:first_connection_parts",
                    },
                ],
                "preview_width": 320,
                "preview_height": 180,
                "preview_scale": 2,
            }

            default_style = _post_json(
                router,
                "/api/previews/manual-steps",
                base_payload,
            )
            selected_style = _post_json(
                router,
                "/api/previews/manual-steps",
                {**base_payload, "manual_style_id": selected_manual_style_id},
            )
            selected_style_again = _post_json(
                router,
                "/api/previews/manual-steps",
                {**base_payload, "manual_style_id": selected_manual_style_id},
            )

            self.assertNotEqual(
                default_style["previews"][0]["preview_url"],
                selected_style["previews"][0]["preview_url"],
            )
            self.assertFalse(selected_style["previews"][0]["cache_hit"])
            self.assertTrue(selected_style_again["previews"][0]["cache_hit"])
            self.assertEqual(app.rendered_manual_step_batches, [(0,), (0,)])
            self.assertEqual(
                app.rendered_manual_step_style_ids,
                [None, selected_manual_style_id],
            )

    def test_manual_step_preview_endpoint_infers_set_context_from_asset_ref(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_path = Path("projects/at-sets/project")
            registry = ProjectLoader().load_project(str(project_path))
            app = FakePreviewApplication(BricklibApplication(project_path, registry))
            router = _router(app, render_cache_dir=Path(temporary_dir) / "render-cache")
            content = (
                project_path
                / "sets"
                / "set-001-house"
                / "manuals"
                / "simple-house.bams"
            ).read_text(encoding="utf-8")

            payload = _post_json(
                router,
                "/api/previews/manual-steps",
                {
                    "asset_ref": _project_asset_ref(
                        "at-sets",
                        "manual",
                        "set-001-simple-house",
                    ),
                    "updated_content": content,
                    "steps": [
                        {
                            "step_index": 0,
                            "step_key": "named:ground_floor_parts",
                        },
                    ],
                    "preview_width": 320,
                    "preview_height": 180,
                    "preview_scale": 1,
                },
            )

            self.assertEqual(payload["status"], "ready")
            self.assertEqual(app.rendered_manual_step_batches, [(0,)])
            self.assertEqual(app.rendered_manual_step_set_ids, ["set-001"])

    def test_document_draft_preview_endpoint_renders_pages_and_reuses_cache(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            render_cache_dir = Path(temporary_dir) / "render-cache"
            app = FakePreviewApplication(self.app)
            router = _router(app, render_cache_dir=render_cache_dir)
            content = (
                self.project_path
                / "sets"
                / "set-001-basic-bricks"
                / "documents"
                / "instruction-book.yaml"
            ).read_text(encoding="utf-8")
            payload = {
                "asset_ref": _project_asset_ref(
                    "example-project",
                    "document",
                    "instruction-book",
                ),
                "updated_content": content,
            }

            first = _post_json(router, "/api/previews/document/draft", payload)
            second = _post_json(router, "/api/previews/document/draft", payload)

            self.assertEqual(first["status"], "ready")
            self.assertEqual(first["page_count"], 2)
            self.assertEqual(first["pages"][0]["mime_type"], "image/png")
            self.assertEqual(first["pages"][0]["width_px"], 320)
            self.assertEqual(first["pages"][0]["height_px"], 180)
            self.assertEqual(second, first)
            self.assertEqual(app.rendered_document_drafts, ["instruction-book"])
            self.assertEqual(app.rendered_document_draft_set_ids, ["set-001"])

            image = router.handle_get(first["pages"][0]["preview_url"])
            self.assertEqual(image.status, HTTPStatus.OK)
            self.assertEqual(image.content_type, "image/png")
            self.assertEqual(image.body, b"document-preview-1")

    def test_file_export_operation_exports_document_draft_pdf_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            app = FakePreviewApplication(self.app)
            router = _router(app, cache_root_dir=Path(temporary_dir) / "cache")
            content = (
                self.project_path
                / "sets"
                / "set-001-basic-bricks"
                / "documents"
                / "instruction-book.yaml"
            ).read_text(encoding="utf-8")

            operation = _post_json(
                router,
                "/api/operations",
                {
                    "type": "file-export",
                    "export": {
                        "kind": "document-draft",
                        "asset_ref": _project_asset_ref(
                            "example-project",
                            "document",
                            "instruction-book",
                        ),
                        "updated_content": content,
                        "format": "pdf",
                    },
                },
            )
            status = _wait_for_operation(router, operation["operation_id"])

            self.assertEqual(status["status"], "succeeded")
            self.assertEqual(status["type"], "file-export")
            self.assertEqual(status["tasks"], [])
            self.assertEqual(status["artifact"]["filename"], "instruction-book.pdf")
            self.assertEqual(
                status["artifact"]["artifact_url"],
                f"/api/operations/{operation['operation_id']}/artifact",
            )
            artifact = router.handle_get(status["artifact"]["artifact_url"])
            self.assertEqual(artifact.status, HTTPStatus.OK)
            self.assertEqual(artifact.content_type, "application/pdf")
            self.assertEqual(
                artifact.headers["Content-Disposition"],
                'attachment; filename="instruction-book.pdf"',
            )
            self.assertEqual(artifact.body, b"document-draft-pdf")
            self.assertEqual(app.exported_document_drafts, ["instruction-book"])
            self.assertEqual(app.exported_document_draft_formats, ["pdf"])

    def test_operations_endpoint_lists_remembered_operations(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            app = FakePreviewApplication(self.app)
            router = _router(app, cache_root_dir=Path(temporary_dir) / "cache")
            content = (
                self.project_path
                / "sets"
                / "set-001-basic-bricks"
                / "documents"
                / "instruction-book.yaml"
            ).read_text(encoding="utf-8")

            operation = _post_json(
                router,
                "/api/operations",
                {
                    "type": "file-export",
                    "export": {
                        "kind": "document-draft",
                        "asset_ref": _project_asset_ref(
                            "example-project",
                            "document",
                            "instruction-book",
                        ),
                        "updated_content": content,
                        "format": "pdf",
                    },
                },
            )
            status = _wait_for_operation(router, operation["operation_id"])

            payload = router.handle_get("/api/operations").json()

            self.assertEqual(len(payload["operations"]), 1)
            listed = payload["operations"][0]
            self.assertEqual(listed["operation_id"], operation["operation_id"])
            self.assertEqual(listed["type"], "file-export")
            self.assertEqual(listed["status"], "succeeded")
            self.assertEqual(listed["label"], status["label"])
            self.assertEqual(listed["artifact"], status["artifact"])
            self.assertEqual(listed["tasks"], [])

    def test_operation_cancel_endpoint_cancels_running_operation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            manager = OperationManager(Path(temporary_dir) / "operations")
            router = BricklibApiRouter(
                self.app,
                BricklibServerConfig(
                    "127.0.0.1",
                    8765,
                    cache_root_dir=Path(temporary_dir) / "cache",
                ),
                operation_manager=manager,
            )
            worker_started = threading.Event()

            def worker(operation_dir, progress_reporter, cancellation_token):
                worker_started.set()
                while True:
                    cancellation_token.raise_if_cancelled()
                    time.sleep(0.01)

            snapshot = manager.start("file-export", "Exporting", worker)
            self.assertTrue(worker_started.wait(timeout=1))

            cancelling = _post_json(
                router,
                f"/api/operations/{snapshot.operation_id}/cancel",
                {},
            )
            status = _wait_for_operation(router, snapshot.operation_id)

            self.assertEqual(cancelling["status"], "cancelling")
            self.assertEqual(status["status"], "cancelled")
            self.assertNotIn("artifact", status)

    def test_file_export_operation_exports_document_draft_docx_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            app = FakePreviewApplication(self.app)
            router = _router(app, cache_root_dir=Path(temporary_dir) / "cache")
            content = (
                self.project_path
                / "sets"
                / "set-001-basic-bricks"
                / "documents"
                / "instruction-book.yaml"
            ).read_text(encoding="utf-8")

            operation = _post_json(
                router,
                "/api/operations",
                {
                    "type": "file-export",
                    "export": {
                        "kind": "document-draft",
                        "asset_ref": _project_asset_ref(
                            "example-project",
                            "document",
                            "instruction-book",
                        ),
                        "updated_content": content,
                        "format": "docx",
                    },
                },
            )
            status = _wait_for_operation(router, operation["operation_id"])

            self.assertEqual(status["status"], "succeeded")
            artifact = router.handle_get(status["artifact"]["artifact_url"])
            self.assertEqual(
                artifact.content_type,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
            self.assertEqual(artifact.body, b"document-draft-docx")
            self.assertEqual(app.exported_document_draft_formats, ["docx"])

    def test_file_export_operation_rejects_multi_file_images_format(self) -> None:
        app = FakePreviewApplication(self.app)
        router = _router(app)
        content = (
            self.project_path
            / "sets"
            / "set-001-basic-bricks"
            / "documents"
            / "instruction-book.yaml"
        ).read_text(encoding="utf-8")

        response = router.handle_post(
            "/api/operations",
            json.dumps(
                {
                    "type": "file-export",
                    "export": {
                        "kind": "document-draft",
                        "asset_ref": _project_asset_ref(
                            "example-project",
                            "document",
                            "instruction-book",
                        ),
                        "updated_content": content,
                        "format": "images",
                    },
                }
            ).encode("utf-8"),
        )

        self.assertEqual(response.status, HTTPStatus.BAD_REQUEST)
        self.assertIn("single-file document formats", response.json()["error"])

    def test_file_export_operation_records_failed_status(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            app = FakePreviewApplication(self.app)
            app.fail_document_export = True
            router = _router(app, cache_root_dir=Path(temporary_dir) / "cache")
            content = (
                self.project_path
                / "sets"
                / "set-001-basic-bricks"
                / "documents"
                / "instruction-book.yaml"
            ).read_text(encoding="utf-8")

            operation = _post_json(
                router,
                "/api/operations",
                {
                    "type": "file-export",
                    "export": {
                        "kind": "document-draft",
                        "asset_ref": _project_asset_ref(
                            "example-project",
                            "document",
                            "instruction-book",
                        ),
                        "updated_content": content,
                        "format": "pdf",
                    },
                },
            )
            status = _wait_for_operation(router, operation["operation_id"])

            self.assertEqual(status["status"], "failed")
            self.assertIn("deterministic export failure", status["error"])
            artifact = router.handle_get(
                f"/api/operations/{operation['operation_id']}/artifact"
            )
            self.assertEqual(artifact.status, HTTPStatus.BAD_REQUEST)

    def test_video_export_operation_uses_worker_task_for_real_app(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            orchestrator = RecordingWorkerOrchestrator(_video_export_worker)
            router = _router(
                self.app,
                cache_root_dir=Path(temporary_dir) / "cache",
                worker_orchestrator=orchestrator,
            )

            operation = _post_json(
                router,
                "/api/operations",
                {
                    "type": "file-export",
                    "export": {
                        "kind": "video",
                        "asset_ref": _project_asset_ref(
                            "example-project",
                            "video",
                            "three-block-line-guide",
                        ),
                        "export_profile_id": "screen-1080p",
                    },
                },
            )
            status = _wait_for_operation(router, operation["operation_id"])

            self.assertEqual(
                orchestrator.tasks[0].task_type,
                TASK_VIDEO_EXPORT,
            )
            self.assertEqual(
                orchestrator.tasks[0].required_capabilities,
                ASSEMBLY_CAPABILITIES,
            )
            self.assertEqual(orchestrator.tasks[0].payload["mode"], "saved")
            self.assertEqual(
                orchestrator.tasks[0].payload["export_profile_id"],
                "screen-1080p",
            )
            self.assertEqual(status["status"], "succeeded")
            self.assertEqual(len(status["tasks"]), 1)
            observed_task = status["tasks"][0]
            self.assertEqual(observed_task["task_id"], orchestrator.tasks[0].task_id)
            self.assertEqual(observed_task["parent_task_id"], None)
            self.assertEqual(observed_task["label"], "Prepare video export")
            self.assertEqual(observed_task["status"], "succeeded")
            self.assertEqual(observed_task["attempt"], 1)
            self.assertEqual(observed_task["max_attempts"], 1)
            self.assertEqual(observed_task["worker"]["pool_id"], "test")
            self.assertNotIn("payload", observed_task)
            artifact = router.handle_get(status["artifact"]["artifact_url"])
            self.assertEqual(artifact.status, HTTPStatus.OK)
            self.assertEqual(artifact.content_type, "video/mp4")
            self.assertEqual(artifact.body, b"worker-saved-video")

    def test_video_draft_export_operation_uses_worker_task_for_real_app(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            orchestrator = RecordingWorkerOrchestrator(_video_export_worker)
            router = _router(
                self.app,
                cache_root_dir=Path(temporary_dir) / "cache",
                worker_orchestrator=orchestrator,
            )
            content = (
                self.project_path / "videos" / "three-block-line-guide.yaml"
            ).read_text(encoding="utf-8")

            operation = _post_json(
                router,
                "/api/operations",
                {
                    "type": "file-export",
                    "export": {
                        "kind": "video-draft",
                        "asset_ref": _project_asset_ref(
                            "example-project",
                            "video",
                            "three-block-line-guide",
                        ),
                        "updated_content": content,
                        "export_profile_id": "screen-1080p",
                    },
                },
            )
            status = _wait_for_operation(router, operation["operation_id"])

            self.assertEqual(
                orchestrator.tasks[0].task_type,
                TASK_VIDEO_EXPORT,
            )
            self.assertEqual(orchestrator.tasks[0].payload["mode"], "draft")
            self.assertEqual(orchestrator.tasks[0].payload["content"], content)
            self.assertEqual(
                orchestrator.tasks[0].payload["export_profile_id"],
                "screen-1080p",
            )
            self.assertEqual(status["status"], "succeeded")
            artifact = router.handle_get(status["artifact"]["artifact_url"])
            self.assertEqual(artifact.status, HTTPStatus.OK)
            self.assertEqual(artifact.content_type, "video/mp4")
            self.assertEqual(artifact.body, b"worker-draft-video")

    def test_file_export_operation_exports_saved_video_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            app = FakePreviewApplication(self.app)
            router = _router(app, cache_root_dir=Path(temporary_dir) / "cache")

            operation = _post_json(
                router,
                "/api/operations",
                {
                    "type": "file-export",
                    "export": {
                        "kind": "video",
                        "asset_ref": _project_asset_ref(
                            "example-project",
                            "video",
                            "three-block-line-guide",
                        ),
                        "export_profile_id": "screen-1080p",
                    },
                },
            )
            status = _wait_for_operation(router, operation["operation_id"])

            self.assertEqual(status["status"], "succeeded")
            self.assertEqual(status["type"], "file-export")
            self.assertEqual(
                status["artifact"]["filename"],
                "three-block-line-guide.mp4",
            )
            artifact = router.handle_get(status["artifact"]["artifact_url"])
            self.assertEqual(artifact.status, HTTPStatus.OK)
            self.assertEqual(artifact.content_type, "video/mp4")
            self.assertEqual(
                artifact.headers["Content-Disposition"],
                'attachment; filename="three-block-line-guide.mp4"',
            )
            self.assertEqual(artifact.body, b"video-mp4")
            self.assertEqual(app.exported_videos, ["three-block-line-guide"])
            self.assertEqual(app.exported_video_drafts, [])

    def test_file_export_operation_records_failed_saved_video_status(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            app = FakePreviewApplication(self.app)
            app.fail_video_export = True
            router = _router(app, cache_root_dir=Path(temporary_dir) / "cache")

            operation = _post_json(
                router,
                "/api/operations",
                {
                    "type": "file-export",
                    "export": {
                        "kind": "video",
                        "asset_ref": _project_asset_ref(
                            "example-project",
                            "video",
                            "three-block-line-guide",
                        ),
                        "export_profile_id": "screen-1080p",
                    },
                },
            )
            status = _wait_for_operation(router, operation["operation_id"])

            self.assertEqual(status["status"], "failed")
            self.assertIn("deterministic video export failure", status["error"])

    def test_file_export_operation_exports_video_draft_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            app = FakePreviewApplication(self.app)
            router = _router(app, cache_root_dir=Path(temporary_dir) / "cache")
            content = (
                self.project_path / "videos" / "three-block-line-guide.yaml"
            ).read_text(encoding="utf-8")

            operation = _post_json(
                router,
                "/api/operations",
                {
                    "type": "file-export",
                    "export": {
                        "kind": "video-draft",
                        "asset_ref": _project_asset_ref(
                            "example-project",
                            "video",
                            "three-block-line-guide",
                        ),
                        "updated_content": content,
                        "export_profile_id": "screen-1080p",
                    },
                },
            )
            status = _wait_for_operation(router, operation["operation_id"])

            self.assertEqual(status["status"], "succeeded")
            self.assertEqual(status["type"], "file-export")
            self.assertEqual(
                status["artifact"]["filename"],
                "three-block-line-guide.mp4",
            )
            artifact = router.handle_get(status["artifact"]["artifact_url"])
            self.assertEqual(artifact.status, HTTPStatus.OK)
            self.assertEqual(artifact.content_type, "video/mp4")
            self.assertEqual(
                artifact.headers["Content-Disposition"],
                'attachment; filename="three-block-line-guide.mp4"',
            )
            self.assertEqual(artifact.body, b"video-draft-mp4")
            self.assertEqual(app.exported_video_drafts, ["three-block-line-guide"])

    def test_file_export_operation_records_failed_video_export_status(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            app = FakePreviewApplication(self.app)
            app.fail_video_export = True
            router = _router(app, cache_root_dir=Path(temporary_dir) / "cache")

            operation = _post_json(
                router,
                "/api/operations",
                {
                    "type": "file-export",
                    "export": {
                        "kind": "video-draft",
                        "asset_ref": _project_asset_ref(
                            "example-project",
                            "video",
                            "three-block-line-guide",
                        ),
                        "updated_content": "id: three-block-line-guide\n",
                        "export_profile_id": "screen-1080p",
                    },
                },
            )
            status = _wait_for_operation(router, operation["operation_id"])

            self.assertEqual(status["status"], "failed")
            self.assertIn("deterministic video export failure", status["error"])

    def test_document_draft_preview_cache_key_includes_referenced_manual(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            example_copy = Path(temporary_dir) / "example"
            shutil.copytree(self.project_path.parent, example_copy)
            project_copy = example_copy / "project"
            registry = ProjectLoader().load_project(str(project_copy))
            app = BricklibApplication(project_copy, registry)
            content = (
                project_copy
                / "sets"
                / "set-001-basic-bricks"
                / "documents"
                / "instruction-book.yaml"
            ).read_text(encoding="utf-8")
            asset_ref = _asset_ref_from_payload(
                _project_asset_ref(
                    "example-project",
                    "document",
                    "instruction-book",
                )
            )

            before = _document_draft_preview_cache_key(
                app,
                asset_ref=asset_ref,
                content=content,
                current_set_id="set-001",
            )
            manual_file = (
                project_copy
                / "sets"
                / "set-001-basic-bricks"
                / "manuals"
                / "three-block-line.bams"
            )
            manual_file.write_text(
                f"{manual_file.read_text(encoding='utf-8')}\n# cache bust\n",
                encoding="utf-8",
            )
            after = _document_draft_preview_cache_key(
                app,
                asset_ref=asset_ref,
                content=content,
                current_set_id="set-001",
            )

            self.assertNotEqual(after, before)

    def test_document_draft_preview_cache_key_uses_renderer_version(self) -> None:
        self.assertGreaterEqual(_DOCUMENT_DRAFT_PREVIEW_CACHE_VERSION, 2)

    def test_document_draft_preview_cache_key_includes_manual_style(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            example_copy = Path(temporary_dir) / "example"
            shutil.copytree(self.project_path.parent, example_copy)
            project_copy = example_copy / "project"
            registry = ProjectLoader().load_project(str(project_copy))
            app = BricklibApplication(project_copy, registry)
            content = (
                project_copy
                / "sets"
                / "set-001-basic-bricks"
                / "documents"
                / "instruction-book.yaml"
            ).read_text(encoding="utf-8")
            asset_ref = _asset_ref_from_payload(
                _project_asset_ref(
                    "example-project",
                    "document",
                    "instruction-book",
                )
            )

            before = _document_draft_preview_cache_key(
                app,
                asset_ref=asset_ref,
                content=content,
                current_set_id="set-001",
            )
            manual_style_file = project_copy / "manual-styles" / "default-manual.yaml"
            manual_style_file.write_text(
                f"{manual_style_file.read_text(encoding='utf-8')}\n# cache bust\n",
                encoding="utf-8",
            )
            after = _document_draft_preview_cache_key(
                app,
                asset_ref=asset_ref,
                content=content,
                current_set_id="set-001",
            )

            self.assertNotEqual(after, before)

    def test_clear_document_cache_deletes_matching_preview_and_manual_cache(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            root = Path(temporary_dir)
            cache_root_dir = root / "cache"
            project_cache = cache_root_dir / "projects" / "example-project"
            preview_dir = project_cache / "previews" / "ui"
            preview_dir.mkdir(parents=True)
            compiled_manuals_dir = project_cache / "manuals"
            manual_cache = compiled_manuals_dir / "set-001-three-block-line"
            manual_cache.mkdir(parents=True)
            (manual_cache / "manual-manifest.yaml").write_text(
                "old: true\n",
                encoding="utf-8",
            )
            other_manual_cache = compiled_manuals_dir / "other-manual"
            other_manual_cache.mkdir(parents=True)
            (other_manual_cache / "manual-manifest.yaml").write_text(
                "keep: true\n",
                encoding="utf-8",
            )

            matching_page = preview_dir / "document-matching-0001.png"
            matching_page.write_bytes(b"old-preview")
            matching_manifest = preview_dir / "document-matching.json"
            matching_manifest.write_text(
                json.dumps(
                    {
                        "asset_ref": _project_asset_ref(
                            "example-project",
                            "document",
                            "instruction-book",
                        ),
                        "pages": [
                            {
                                "preview_url": (
                                    "/api/previews/cache/document-matching-0001.png"
                                )
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            other_page = preview_dir / "document-other-0001.png"
            other_page.write_bytes(b"keep-preview")
            other_manifest = preview_dir / "document-other.json"
            other_manifest.write_text(
                json.dumps(
                    {
                        "asset_ref": _project_asset_ref(
                            "example-project",
                            "document",
                            "other-document",
                        ),
                        "pages": [
                            {
                                "preview_url": (
                                    "/api/previews/cache/document-other-0001.png"
                                )
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            app = FakePreviewApplication(self.app)
            app.compiled_manuals_base_dir = compiled_manuals_dir
            router = _router(
                app,
                render_cache_dir=preview_dir,
                cache_root_dir=cache_root_dir,
            )
            content = (
                self.project_path
                / "sets"
                / "set-001-basic-bricks"
                / "documents"
                / "instruction-book.yaml"
            ).read_text(encoding="utf-8")

            payload = _post_json(
                router,
                "/api/previews/document/cache/clear",
                {
                    "asset_ref": _project_asset_ref(
                        "example-project",
                        "document",
                        "instruction-book",
                    ),
                    "updated_content": content,
                },
            )

            self.assertTrue(payload["cleared"])
            self.assertEqual(payload["deleted_preview_files"], 1)
            self.assertEqual(payload["deleted_preview_manifests"], 1)
            self.assertEqual(payload["deleted_compiled_manuals"], 1)
            self.assertEqual(payload["manual_ids"], ["set-001-three-block-line"])
            self.assertFalse(matching_manifest.exists())
            self.assertFalse(matching_page.exists())
            self.assertFalse(manual_cache.exists())
            self.assertTrue(other_manifest.exists())
            self.assertTrue(other_page.exists())
            self.assertTrue(other_manual_cache.exists())

    def test_document_draft_preview_endpoint_uses_worker_task_for_real_app(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            render_cache_dir = Path(temporary_dir) / "render-cache"
            orchestrator = RecordingWorkerOrchestrator(_document_preview_worker)
            router = _router(
                self.app,
                render_cache_dir=render_cache_dir,
                worker_orchestrator=orchestrator,
            )
            content = (
                self.project_path
                / "sets"
                / "set-001-basic-bricks"
                / "documents"
                / "instruction-book.yaml"
            ).read_text(encoding="utf-8")

            payload = _post_json(
                router,
                "/api/previews/document/draft",
                {
                    "asset_ref": _project_asset_ref(
                        "example-project",
                        "document",
                        "instruction-book",
                    ),
                    "updated_content": content,
                },
            )

            self.assertEqual(
                orchestrator.tasks[0].task_type,
                TASK_DOCUMENT_DRAFT_PREVIEW,
            )
            self.assertEqual(
                orchestrator.tasks[0].required_capabilities,
                RENDER_CAPABILITIES,
            )
            self.assertEqual(payload["status"], "ready")
            self.assertEqual(payload["page_count"], 1)
            self.assertEqual(payload["pages"][0]["width_px"], 640)
            self.assertEqual(payload["pages"][0]["height_px"], 360)

            image = router.handle_get(payload["pages"][0]["preview_url"])
            self.assertEqual(image.status, HTTPStatus.OK)
            self.assertEqual(image.content_type, "image/png")
            self.assertEqual(image.body, b"worker-document-preview")

    def test_document_draft_preview_worker_failure_returns_bad_request(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            render_cache_dir = Path(temporary_dir) / "render-cache"
            router = _router(
                self.app,
                render_cache_dir=render_cache_dir,
                worker_orchestrator=RecordingWorkerOrchestrator(
                    _failing_document_preview_worker
                ),
            )
            content = (
                self.project_path
                / "sets"
                / "set-001-basic-bricks"
                / "documents"
                / "instruction-book.yaml"
            ).read_text(encoding="utf-8")

            response = router.handle_post(
                "/api/previews/document/draft",
                json.dumps(
                    {
                        "asset_ref": _project_asset_ref(
                            "example-project",
                            "document",
                            "instruction-book",
                        ),
                        "updated_content": content,
                    }
                ).encode("utf-8"),
            )

            self.assertEqual(response.status, HTTPStatus.BAD_REQUEST)
            self.assertIn("native renderer crashed", response.json()["error"])

    def test_manual_inspection_endpoint_reports_parse_errors(self) -> None:
        payload = _post_json(
            _router(self.app),
            "/api/manuals/inspect",
            {
                "updated_content": "broken = step {\n  allocate(\n",
            },
        )

        self.assertEqual(payload["source"], "backend")
        self.assertEqual(payload["status"], "error")
        self.assertEqual(len(payload["steps"]), 1)
        self.assertEqual(payload["steps"][0]["metadata"], None)
        self.assertEqual(payload["diagnostics"][0]["severity"], "error")
        self.assertIn(
            "Could not parse manual DSL source",
            payload["diagnostics"][0]["message"],
        )

    def test_root_reports_api_without_ui(self) -> None:
        payload = _router(self.app).handle_get("/").json()

        self.assertEqual(payload, {"api": "/api", "service": "bricklib"})

    def test_root_serves_html_with_ui_enabled(self) -> None:
        response = _router(self.app, serve_ui=True).handle_get("/")
        body = response.body.decode("utf-8")

        self.assertIn("text/html", response.content_type)
        self.assertIn('id="assets-tab"', body)
        self.assertIn('id="settings-tab"', body)
        self.assertIn('id="theme-select"', body)
        self.assertIn('id="clear-preview-cache"', body)
        self.assertIn('id="clear-all-caches"', body)

    def test_ui_static_asset_is_served_with_ui_enabled(self) -> None:
        response = _router(self.app, serve_ui=True).handle_get("/app.js")
        body = response.body.decode("utf-8")

        self.assertEqual(response.status, HTTPStatus.OK)
        self.assertEqual(response.content_type, "text/javascript")
        self.assertIn("/api/project", body)
        self.assertIn("/api/cache/previews/clear", body)
        self.assertIn("/api/cache/all/clear", body)
        self.assertIn("/api/previews/document/cache/clear", body)
        self.assertIn("Base margin ratio", body)
        self.assertIn("localStorage", body)


def _router(
    app: BricklibApplication,
    *,
    serve_ui: bool = False,
    render_cache_dir: Path | None = None,
    cache_root_dir: Path | None = None,
    worker_orchestrator=None,
) -> BricklibApiRouter:
    return BricklibApiRouter(
        app,
        BricklibServerConfig(
            "127.0.0.1",
            8765,
            render_cache_dir=render_cache_dir,
            cache_root_dir=cache_root_dir,
            serve_ui=serve_ui,
        ),
        worker_orchestrator=worker_orchestrator,
    )


def _post_json(
    router: BricklibApiRouter,
    path: str,
    payload: dict,
):
    response = router.handle_post(path, json.dumps(payload).encode("utf-8"))
    return response.json()


def _wait_for_operation(
    router: BricklibApiRouter,
    operation_id: str,
):
    for _ in range(100):
        payload = router.handle_get(f"/api/operations/{operation_id}").json()
        if payload["status"] in {"succeeded", "failed", "cancelled"}:
            return payload
        time.sleep(0.01)
    raise AssertionError(f"Operation {operation_id} did not finish")


def _asset_ref(library_id: str, asset_type: str, asset_id: str) -> dict:
    return {
        "owner": {"type": "library", "id": library_id},
        "kind": asset_type,
        "id": asset_id,
    }


def _project_asset_ref(project_id: str, asset_type: str, asset_id: str) -> dict:
    return {
        "owner": {"type": "project", "id": project_id},
        "kind": asset_type,
        "id": asset_id,
    }


class RecordingWorkerOrchestrator(WorkerOrchestrator):
    """
    Worker-orchestrator test double that records submitted task specs.
    """

    def __init__(self, handler) -> None:
        self._handler = handler
        self.tasks: list[TaskSpec] = []

    def run(
        self,
        task: TaskSpec,
        progress_callback=None,
        cancellation_token=None,
        observer=None,
        parent_task_id=None,
    ) -> dict[str, object]:
        """
        Record and execute one deterministic task handler.
        """
        self.tasks.append(task)
        if observer is not None:
            observer.queued(task, parent_task_id)
            observer.started(
                task,
                TaskWorkerAssignment("test", "test-0", None),
                1,
                1,
            )
        try:
            result = self._handler(task)
        except Exception as exc:
            if observer is not None:
                observer.failed(task, str(exc))
            raise
        if observer is not None:
            observer.succeeded(task)
        return result


def _video_export_worker(task: TaskSpec) -> dict[str, object]:
    output_directory = Path(str(task.payload["output_directory"]))
    output_path = output_directory / f"{task.payload['video_id']}.mp4"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(f"worker-{task.payload['mode']}-video".encode())
    return {
        "filename": output_path.name,
        "mime_type": "video/mp4",
        "output_path": str(output_path),
    }


def _document_preview_worker(task: TaskSpec) -> dict[str, object]:
    cache_dir = Path(str(task.payload["cache_dir"]))
    cache_key = str(task.payload["cache_key"])
    cache_dir.mkdir(parents=True, exist_ok=True)
    output_file = cache_dir / f"document-{cache_key}-0001.png"
    output_file.write_bytes(b"worker-document-preview")
    return {
        "pages": [
            {
                "page_number": 1,
                "preview_url": f"/api/previews/cache/{output_file.name}",
                "mime_type": "image/png",
                "width_px": 640,
                "height_px": 360,
            }
        ]
    }


def _failing_document_preview_worker(task: TaskSpec) -> dict[str, object]:
    raise TaskExecutionError("native renderer crashed")


class FakeDocumentPreviewProcessContext:
    """
    Multiprocessing context double for document preview process tests.
    """

    def __init__(self, exitcode: int = 0, error: str | None = None) -> None:
        self.exitcode = exitcode
        self.error = error
        self.process_target = None

    def Queue(self):
        """
        Return an in-memory queue double.
        """
        return FakeProcessQueue()

    def Process(self, *, target, args):
        """
        Return a process double that records and simulates the render target.
        """
        self.process_target = target
        return FakeDocumentPreviewProcess(self, args)


class FakeProcessQueue:
    """
    Minimal queue double used by fake preview processes.
    """

    def __init__(self) -> None:
        self.items = []

    def put(self, item) -> None:
        """
        Store one queued item.
        """
        self.items.append(item)

    def get(self):
        """
        Return the oldest queued item.
        """
        return self.items.pop(0)

    def empty(self) -> bool:
        """
        Return whether the queue has no items.
        """
        return not self.items


class FakeDocumentPreviewProcess:
    """
    Process double that writes deterministic cached document preview bytes.
    """

    def __init__(
        self,
        context: FakeDocumentPreviewProcessContext,
        args: tuple,
    ) -> None:
        self._context = context
        self._args = args
        self.exitcode: int | None = None

    def start(self) -> None:
        """
        Simulate process completion.
        """
        cache_dir = Path(self._args[5])
        cache_key = self._args[6]
        result_queue = self._args[7]
        self.exitcode = self._context.exitcode
        if self._context.error is not None:
            result_queue.put(self._context.error)
            return
        cache_dir.mkdir(parents=True, exist_ok=True)
        output_file = cache_dir / f"document-{cache_key}-0001.png"
        output_file.write_bytes(b"process-document-preview")
        result_queue.put(
            [
                {
                    "page_number": 1,
                    "preview_url": f"/api/previews/cache/{output_file.name}",
                    "mime_type": "image/png",
                    "width_px": 640,
                    "height_px": 360,
                }
            ]
        )

    def join(self) -> None:
        """
        Match the multiprocessing.Process API.
        """


class FakeVideoExportProcessContext:
    """
    Multiprocessing context double for video export process tests.
    """

    def __init__(self, exitcode: int = 0, error: str | None = None) -> None:
        self.exitcode = exitcode
        self.error = error
        self.process_target = None
        self.modes: list[str] = []

    def Queue(self):
        """
        Return an in-memory queue double.
        """
        return FakeProcessQueue()

    def Process(self, *, target, args):
        """
        Return a process double that records and simulates video export.
        """
        self.process_target = target
        return FakeVideoExportProcess(self, args)


class FakeVideoExportProcess:
    """
    Process double that writes deterministic exported video bytes.
    """

    def __init__(
        self,
        context: FakeVideoExportProcessContext,
        args: tuple,
    ) -> None:
        self._context = context
        self._args = args
        self.exitcode: int | None = None

    def start(self) -> None:
        """
        Simulate process completion.
        """
        mode = self._args[1]
        video_id = self._args[2]
        output_directory = Path(self._args[5])
        result_queue = self._args[9]
        self._context.modes.append(mode)
        self.exitcode = self._context.exitcode
        if self._context.error is not None:
            result_queue.put(self._context.error)
            return
        output_path = output_directory / f"{video_id}.mp4"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(f"process-{mode}-video".encode())
        result_queue.put(
            {
                "filename": output_path.name,
                "mime_type": "video/mp4",
                "output_path": str(output_path),
            }
        )

    def join(self) -> None:
        """
        Match the multiprocessing.Process API.
        """


class FakePreviewApplication:
    """
    Application double that writes deterministic preview bytes.
    """

    def __init__(self, wrapped: BricklibApplication) -> None:
        self.project_dir = wrapped.project_dir
        self.registry = wrapped.registry
        self.cache_root_dir = wrapped.cache_root_dir
        self.compiled_manuals_base_dir = wrapped._compiled_manuals_base_dir(None)
        self.rendered_specs: list[str] = []
        self.rendered_geometries: list[str] = []
        self.rendered_generated_previews: list[tuple[str, str, str, float]] = []
        self.rendered_generated_options = []
        self.rendered_brick_options = []
        self.rendered_configs = []
        self.rendered_geometry_options = []
        self.rendered_port_previews = []
        self.rendered_port_preview_options = []
        self.rendered_manual_step_batches: list[tuple[int, ...]] = []
        self.rendered_manual_step_set_ids: list[str | None] = []
        self.rendered_manual_step_style_ids: list[str | None] = []
        self.rendered_document_drafts: list[str] = []
        self.rendered_document_draft_set_ids: list[str | None] = []
        self.exported_document_drafts: list[str] = []
        self.exported_document_draft_formats: list[str] = []
        self.exported_videos: list[str] = []
        self.exported_video_drafts: list[str] = []
        self.fail_document_export = False
        self.fail_video_export = False
        self.inspected_geometries: list[tuple[str, str]] = []

    def _compiled_manuals_base_dir(self, override):
        """
        Return the configured compiled-manual cache root for endpoint tests.
        """
        if override is not None:
            return Path(override)
        return self.compiled_manuals_base_dir

    def project_documents_cache_dir(self):
        """
        Return the configured document cache root for endpoint tests.
        """
        return self.cache_root_dir / "projects" / self.registry.id.value / "documents"

    def get_default_scene_preset_id(self) -> ScenePresetId:
        """
        Return a valid scene preset ID for preview render options.
        """
        return ScenePresetId("default-trimetric")

    def render_brick(self, spec) -> RenderFileResult:
        """
        Write deterministic preview bytes to the requested output path.
        """
        self.rendered_specs.append(str(spec.materialized_brick_id))
        self.rendered_brick_options.append(spec.options)
        self.rendered_configs.append(spec.renderer_config)
        spec.output_file.parent.mkdir(parents=True, exist_ok=True)
        spec.output_file.write_bytes(b"preview-png")
        return RenderFileResult(
            output_file=spec.output_file,
            mime_type="image/png",
            pixel_size=ImageSize(
                spec.options.output.size.width_px,
                spec.options.output.size.height_px,
            ),
        )

    def render_brick_geometry(self, spec) -> RenderFileResult:
        """
        Write deterministic geometry preview bytes to the requested output path.
        """
        self.rendered_geometries.append(
            f"{spec.library_id.value}.{spec.brick_geometry_id}:"
            f"#{round(spec.preview_color.red * 255):02X}"
            f"{round(spec.preview_color.green * 255):02X}"
            f"{round(spec.preview_color.blue * 255):02X}"
        )
        self.rendered_geometry_options.append(spec.options)
        spec.output_file.parent.mkdir(parents=True, exist_ok=True)
        spec.output_file.write_bytes(b"preview-png")
        return RenderFileResult(
            output_file=spec.output_file,
            mime_type="image/png",
            pixel_size=ImageSize(
                spec.options.output.size.width_px,
                spec.options.output.size.height_px,
            ),
        )

    def render_brick_geometry_port_preview(self, spec) -> RenderFileResult:
        """
        Write deterministic geometry port preview bytes.
        """
        self.rendered_port_previews.append(spec)
        self.rendered_port_preview_options.append(spec.options)
        spec.output_file.parent.mkdir(parents=True, exist_ok=True)
        spec.output_file.write_bytes(b"port-preview-png")
        return RenderFileResult(
            output_file=spec.output_file,
            mime_type="image/png",
            pixel_size=ImageSize(
                spec.options.output.size.width_px,
                spec.options.output.size.height_px,
            ),
        )

    def render_generated_object_asset_preview(self, spec) -> RenderFileResult:
        """
        Write deterministic generated-object preview bytes.
        """
        self.rendered_generated_previews.append(
            (
                spec.asset_type,
                spec.asset_id,
                spec.generated_object_shape.value,
                spec.generated_object_size,
            )
        )
        self.rendered_generated_options.append(spec.options)
        spec.output_file.parent.mkdir(parents=True, exist_ok=True)
        spec.output_file.write_bytes(b"preview-png")
        return RenderFileResult(
            output_file=spec.output_file,
            mime_type="image/png",
            pixel_size=ImageSize(
                spec.options.output.size.width_px,
                spec.options.output.size.height_px,
            ),
        )

    def render_manual_step_previews(self, spec):
        """
        Write deterministic manual step preview bytes.
        """
        self.rendered_manual_step_batches.append(
            tuple(output.step_index for output in spec.outputs)
        )
        self.rendered_manual_step_set_ids.append(
            spec.current_set_id.value if spec.current_set_id is not None else None
        )
        self.rendered_manual_step_style_ids.append(
            spec.manual_style_id.value if spec.manual_style_id is not None else None
        )
        for output in spec.outputs:
            output.output_file.parent.mkdir(parents=True, exist_ok=True)
            output.output_file.write_bytes(
                f"manual-step-preview-{output.step_index}".encode()
            )

    def render_document_draft_images(self, spec):
        """
        Return deterministic document page preview images.
        """
        self.rendered_document_drafts.append(spec.document_id.value)
        self.rendered_document_draft_set_ids.append(
            spec.brick_set_id.value if spec.brick_set_id is not None else None
        )
        return DocumentDraftImagesRenderResult(
            document_id=spec.document_id,
            pages=(
                RasterImage(
                    image=b"document-preview-1",
                    mime_type="image/png",
                    pixel_size=ImageSize(320, 180),
                ),
                RasterImage(
                    image=b"document-preview-2",
                    mime_type="image/png",
                    pixel_size=ImageSize(320, 180),
                ),
            ),
        )

    def export_document_draft(self, spec):
        """
        Return deterministic exported document bytes.
        """
        if self.fail_document_export:
            raise ValueError("deterministic export failure")
        self.exported_document_drafts.append(spec.document_id.value)
        self.exported_document_draft_formats.append(spec.document_format.value)
        mime_type = (
            "application/pdf"
            if spec.document_format == DocumentOutputFormat.PDF
            else (
                "application/vnd.openxmlformats-officedocument."
                "wordprocessingml.document"
            )
        )
        return DocumentDraftExportResult(
            document_id=spec.document_id,
            document=f"document-draft-{spec.document_format.value}".encode(),
            document_format=spec.document_format,
            mime_type=mime_type,
            filename=f"{spec.document_id.value}.{spec.document_format.value}",
            page_count=2,
        )

    def export_video(self, spec):
        """
        Return deterministic exported saved video file metadata.
        """
        if self.fail_video_export:
            raise ValueError("deterministic video export failure")
        self.exported_videos.append(spec.video_id.value)
        output_directory = spec.output_directory or (
            self.project_dir / ".test-video-exports"
        )
        output_path = output_directory / f"{spec.video_id.value}.mp4"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"video-mp4")
        return VideoExportResult(
            video_id=spec.video_id,
            output_path=output_path,
            frame_count=2,
            frame_size=ImageSize(96, 54),
            frame_rate=24,
            container="mp4",
            codec="libx264",
            mime_type="video/mp4",
            filename=output_path.name,
        )

    def export_video_draft(self, spec):
        """
        Return deterministic exported video file metadata.
        """
        if self.fail_video_export:
            raise ValueError("deterministic video export failure")
        self.exported_video_drafts.append(spec.video_id.value)
        output_directory = spec.output_directory or (
            self.project_dir / ".test-video-exports"
        )
        output_path = output_directory / f"{spec.video_id.value}.mp4"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"video-draft-mp4")
        return VideoDraftExportResult(
            video_id=spec.video_id,
            output_path=output_path,
            frame_count=2,
            frame_size=ImageSize(96, 54),
            frame_rate=24,
            container="mp4",
            codec="libx264",
            mime_type="video/mp4",
            filename=output_path.name,
        )

    def inspect_brick_geometry_parts(self, library_id, brick_geometry_id):
        """
        Return deterministic model parts for model-part endpoint tests.
        """
        self.inspected_geometries.append((str(library_id), str(brick_geometry_id)))
        return ModelInspection(
            model=FileModelReference("../asset-library/bricks/block-sliced.3mf"),
            parts=(
                ModelPart("2", "mesh[1]"),
                ModelPart("3", "mesh[2]"),
            ),
        )
