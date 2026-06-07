from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from http import HTTPStatus
from pathlib import Path

from bricklib.api.server import BricklibApiRouter, BricklibServerConfig
from bricklib.application.app import BricklibApplication
from bricklib.project.project_loader import ProjectLoader


class BricklibApiServerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.project_path = Path(__file__).resolve().parents[1] / "example" / "project"
        registry = ProjectLoader().load_project(str(self.project_path))
        self.app = BricklibApplication(self.project_path, registry)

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
        self.assertFalse(payload["capabilities"][0]["preview_available"])
        self.assertEqual(payload["capabilities"][0]["status"], "not-implemented")

    def test_project_tree_endpoint_returns_library_assets(self) -> None:
        payload = _router(self.app).handle_get("/api/project/tree").json()

        libraries = payload["children"][0]
        self.assertEqual(libraries["kind"], "group")
        materialized_bricks = libraries["children"][0]["children"][4]
        self.assertEqual(materialized_bricks["kind"], "asset-type")
        self.assertEqual(
            [item["id"] for item in materialized_bricks["children"]],
            ["brick-01-default", "brick-02-default", "brick-03-two-color"],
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
                    "asset_type": "materialized-brick",
                    "library_id": "example",
                    "source_filename": "brick-01-block.yaml",
                    "tags": ["block", "starter"],
                }
            ],
        )

    def test_asset_content_endpoint_returns_source(self) -> None:
        payload = (
            _router(self.app)
            .handle_get(
                "/api/assets/content?"
                "library_id=example&asset_type=materialized-brick&"
                "asset_id=brick-01-default"
            )
            .json()
        )

        self.assertEqual(payload["source_filename"], "brick-01-block.yaml")
        self.assertIn("id: brick-01-default", payload["content"])

    def test_asset_check_update_reports_diagnostics(self) -> None:
        payload = _post_json(
            _router(self.app),
            "/api/assets/check-update",
            {
                "asset_ref": {
                    "library_id": "example",
                    "asset_type": "materialized-brick",
                    "asset_id": "brick-01-default",
                },
                "updated_content": "id: brick-01-default\n",
            },
        )

        self.assertFalse(payload["can_save"])
        self.assertEqual(payload["diagnostics"][0]["severity"], "error")

    def test_asset_save_update_writes_source_and_reloads_project(self) -> None:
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
                "library_id=example&asset_type=materialized-brick&"
                "asset_id=brick-01-default"
            ).json()["content"]

            payload = _post_json(
                router,
                "/api/assets/save-update",
                {
                    "asset_ref": {
                        "library_id": "example",
                        "asset_type": "materialized-brick",
                        "asset_id": "brick-01-default",
                    },
                    "updated_content": content.replace(
                        "  - starter\n",
                        "  - starter\n  - edited\n",
                    ),
                },
            )

            self.assertTrue(payload["can_save"])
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

    def test_project_file_content_endpoint_returns_project_yaml(self) -> None:
        payload = (
            _router(self.app)
            .handle_get("/api/project-files/content?kind=project-config&id=project")
            .json()
        )

        self.assertEqual(payload["source_filename"], "project.yaml")
        self.assertIn("id: example-project", payload["content"])

    def test_project_file_content_accepts_loaded_project_root_paths(self) -> None:
        project_path = Path("projects/at-sets/project")
        registry = ProjectLoader().load_project(str(project_path))
        app = BricklibApplication(project_path, registry)

        payload = (
            _router(app)
            .handle_get(
                "/api/project-files/content?"
                "kind=document-export-profile&id=print-pdf-x1a"
            )
            .json()
        )

        self.assertEqual(payload["source_filename"], "print-pdf-x1a.yaml")
        self.assertIn("id: print-pdf-x1a", payload["content"])

    def test_project_file_check_update_reports_yaml_errors(self) -> None:
        payload = _post_json(
            _router(self.app),
            "/api/project-files/check-update",
            {
                "file_ref": {
                    "kind": "project-config",
                    "id": "project",
                },
                "updated_content": "id: [broken\n",
            },
        )

        self.assertFalse(payload["can_save"])
        self.assertEqual(payload["diagnostics"][0]["severity"], "error")

    def test_project_file_save_update_writes_and_reloads_project(self) -> None:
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
                "/api/project-files/content?kind=project-config&id=project"
            ).json()["content"]

            payload = _post_json(
                router,
                "/api/project-files/save-update",
                {
                    "file_ref": {
                        "kind": "project-config",
                        "id": "project",
                    },
                    "updated_content": content.replace(
                        "description: Example project",
                        "description: Edited example project",
                    ),
                },
            )

            self.assertTrue(payload["can_save"])
            self.assertIn(
                "Edited example project",
                (root / "project" / "project.yaml").read_text(encoding="utf-8"),
            )
            self.assertIn("Edited example project", app.registry.description)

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

    def test_ui_static_asset_is_served_with_ui_enabled(self) -> None:
        response = _router(self.app, serve_ui=True).handle_get("/app.js")
        body = response.body.decode("utf-8")

        self.assertEqual(response.status, HTTPStatus.OK)
        self.assertEqual(response.content_type, "text/javascript")
        self.assertIn("/api/project", body)
        self.assertIn("localStorage", body)


def _router(
    app: BricklibApplication,
    *,
    serve_ui: bool = False,
    render_cache_dir: Path | None = None,
) -> BricklibApiRouter:
    return BricklibApiRouter(
        app,
        BricklibServerConfig(
            "127.0.0.1",
            8765,
            render_cache_dir=render_cache_dir,
            serve_ui=serve_ui,
        ),
    )


def _post_json(
    router: BricklibApiRouter,
    path: str,
    payload: dict,
):
    response = router.handle_post(path, json.dumps(payload).encode("utf-8"))
    return response.json()
